#!/usr/bin/env python3
"""agent-subscription-bridge: a small, OpenAI-compatible endpoint in front of the unmodified Claude Code CLI.

An agent sends a question in the common "chat completions" format. The bridge runs `claude -p` once, with every
built-in tool switched off, in an empty folder that is deleted afterwards, and returns the answer.

  GET  /healthz               no key needed; never calls Claude
  GET  /v1/models             needs the key
  POST /v1/chat/completions   needs the key; streaming clients get the whole answer as one chunk

Error codes an agent framework can act on:
  429  out of usage, over the daily cap, or busy   -> try another model
  503  not signed in                               -> a person has to sign in
  504  Claude took too long
  502  anything else that went wrong upstream

Python standard library only.
"""
import datetime
import hmac
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "7731"))
CLAUDE_BIN = os.environ.get("CLAUDE_BIN", "claude")
KEY_FILE = os.environ.get("BRIDGE_KEY_FILE", "secrets/bridge.key")
DEFAULT_MODEL = os.environ.get("DEFAULT_MODEL", "claude-plan")
TIMEOUT = float(os.environ.get("CLAUDE_TIMEOUT", "300"))
MAX_CONCURRENCY = int(os.environ.get("MAX_CONCURRENCY", "2"))
QUEUE_TIMEOUT = float(os.environ.get("QUEUE_TIMEOUT", "60"))
DAILY_LIMIT = int(os.environ.get("DAILY_LIMIT", "10"))  # 0 = no limit
MAX_PROMPT_BYTES = int(os.environ.get("MAX_PROMPT_BYTES", "400000"))
MAX_BODY_BYTES = int(os.environ.get("MAX_BODY_BYTES", str(8 * 1024 * 1024)))

# One turn, no tools, no MCP servers, no hooks or skills, nothing saved to disk.
FLAGS = ["--output-format", "json", "--max-turns", "1", "--tools", "", "--strict-mcp-config", "--safe-mode",
         "--no-session-persistence"]
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\[\]-]{0,99}")

QUOTA_MARKERS = ("usage limit", "session limit", "weekly limit", "hit your limit", "reached your limit",
                 "limit reached", "rate limit", "rate_limit", "quota", "too many requests", "429")
AUTH_MARKERS = ("not logged in", "/login", "log in", "sign in", "authentication", "unauthenticated", "oauth",
                "invalid api key", "invalid_grant", "401")

log = logging.getLogger("bridge")


class BridgeError(Exception):
    def __init__(self, status, kind, message):
        super().__init__(message)
        self.status, self.kind, self.message = status, kind, message


def load_key(path):
    with open(path) as f:
        key = f.read().strip()
    if len(key) < 32:
        raise SystemExit(f"{path}: the key must be at least 32 characters. Try: openssl rand -hex 32")
    return key


class DailyLimit:
    """Counts requests per UTC day, in memory. A restart resets it."""

    def __init__(self, limit):
        self.limit, self.day, self.used, self.lock = limit, None, 0, threading.Lock()

    def take(self):
        if self.limit <= 0:
            return True
        today = datetime.datetime.now(datetime.timezone.utc).date()
        with self.lock:
            if today != self.day:
                self.day, self.used = today, 0
            if self.used >= self.limit:
                return False
            self.used += 1
            return True

    def give_back(self):
        with self.lock:
            self.used = max(0, self.used - 1)


def content_text(content):
    """Text from an OpenAI message body, which is a string or a list of parts. Images are ignored."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [p if isinstance(p, str) else p.get("text") for p in content if isinstance(p, (str, dict))]
        return "\n".join(p for p in parts if isinstance(p, str) and p).strip()
    return ""


def build_prompt(messages, max_bytes=MAX_PROMPT_BYTES):
    """Flatten a chat into one prompt. If it's too long, the oldest turns go first."""
    system, turns = [], []
    for m in messages if isinstance(messages, list) else []:
        if not isinstance(m, dict):
            continue
        role, text = str(m.get("role") or "user").lower(), content_text(m.get("content"))
        if not text:
            continue
        if role in ("system", "developer"):
            system.append(text)
        else:
            turns.append({"assistant": "Assistant", "tool": "Tool result"}.get(role, "User") + ":\n" + text)
    if not turns:
        return ""
    head = "Instructions for this conversation:\n" + "\n\n".join(system) + "\n\n" if system else ""
    tail = "\n\nReply to the latest User message. Answer directly."
    while True:
        prompt = head + "Conversation so far:\n\n" + "\n\n".join(turns) + tail
        if len(prompt.encode()) <= max_bytes:
            return prompt
        if len(turns) == 1:
            raise BridgeError(413, "invalid_request_error", f"the question is over {max_bytes} bytes")
        turns.pop(0)


def classify(text):
    low = (text or "").lower()
    if any(k in low for k in QUOTA_MARKERS):
        return 429, "rate_limit_exceeded"
    if any(k in low for k in AUTH_MARKERS):
        return 503, "upstream_auth"
    return 502, "upstream_error"


def parse_result(stdout, stderr, returncode):
    """Turn Claude Code's JSON output into (text, usage), or raise a BridgeError."""
    data = None
    for line in reversed(stdout.strip().splitlines()):
        try:
            candidate = json.loads(line)
        except ValueError:
            continue
        if isinstance(candidate, dict):
            data = candidate
            break
    if data is None:
        detail = (stderr or stdout or f"claude exited with code {returncode}").strip()
        raise BridgeError(*classify(detail), detail[-500:])
    text = str(data.get("result") or "").strip()
    # A failed sign-in or usage limit still has subtype "success", so is_error is the field that matters.
    if data.get("is_error") or data.get("subtype", "success") != "success":
        detail = text or str(data.get("subtype"))
        raise BridgeError(*classify(detail + "\n" + stderr), detail[-500:])
    if not text:
        raise BridgeError(502, "empty_response", "Claude returned an empty answer")
    u = data.get("usage") or {}
    prompt = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
    done = int(u.get("output_tokens") or 0)
    return text, {"prompt_tokens": prompt, "completion_tokens": done, "total_tokens": prompt + done}


def ask_claude(prompt, model):
    argv = [CLAUDE_BIN, "-p", *FLAGS]
    if model != DEFAULT_MODEL:
        argv += ["--model", model]
    workdir = tempfile.mkdtemp(prefix="bridge-")
    try:
        # The question goes in on stdin, so it never shows up in the process list.
        proc = subprocess.Popen(argv, cwd=workdir, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            out, err = proc.communicate(prompt, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise BridgeError(504, "timeout", f"Claude took longer than {TIMEOUT:.0f} seconds")
        return parse_result(out or "", err or "", proc.returncode)
    except OSError as e:
        raise BridgeError(502, "upstream_error", f"could not run {CLAUDE_BIN}: {e.strerror}")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "agent-subscription-bridge/1"
    protocol_version = "HTTP/1.1"
    timeout = 60

    def log_message(self, fmt, *args):
        pass  # requests are logged below, without their content

    def send_json(self, status, obj):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if status >= 400:  # the request body may be unread, so don't reuse the connection
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def send_problem(self, e):
        self.send_json(e.status, {"error": {"message": e.message, "type": e.kind, "code": e.status}})

    def check_key(self):
        scheme, _, given = self.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not hmac.compare_digest(given.strip().encode(), self.server.key.encode()):
            log.warning("rejected a request from %s: missing or wrong key", self.client_address[0])
            raise BridgeError(401, "invalid_api_key", "missing or wrong bearer token")

    def do_GET(self):
        path = self.path.split("?")[0].rstrip("/")
        try:
            if path == "/healthz":
                return self.send_json(200, {"ok": True, "claude_found": shutil.which(CLAUDE_BIN) is not None})
            if path != "/v1/models":
                raise BridgeError(404, "not_found", "not found")
            self.check_key()
            self.send_json(200, {"object": "list",
                                 "data": [{"id": DEFAULT_MODEL, "object": "model", "owned_by": "claude-plan"}]})
        except BridgeError as e:
            self.send_problem(e)

    def do_POST(self):
        try:
            if self.path.split("?")[0].rstrip("/") != "/v1/chat/completions":
                raise BridgeError(404, "not_found", "not found")
            self.check_key()
            request = self.read_request()
            model = str(request.get("model") or DEFAULT_MODEL)
            if not MODEL_NAME.fullmatch(model):
                raise BridgeError(400, "invalid_request_error", "that model name isn't valid")
            prompt = build_prompt(request.get("messages"))
            if not prompt:
                raise BridgeError(400, "invalid_request_error", "there's no question in messages")
            text, usage = self.run(prompt, model)
        except BridgeError as e:
            return self.send_problem(e)
        self.send_answer(request, model, text, usage)

    def read_request(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            size = 0
        if not 0 < size <= MAX_BODY_BYTES:
            raise BridgeError(413, "invalid_request_error", "the request body is missing or too large")
        try:
            request = json.loads(self.rfile.read(size))
        except ValueError:
            request = None
        if not isinstance(request, dict):
            raise BridgeError(400, "invalid_request_error", "the request body isn't a JSON object")
        return request

    def run(self, prompt, model):
        if not self.server.slots.acquire(timeout=QUEUE_TIMEOUT):
            raise BridgeError(429, "rate_limit_exceeded", "the bridge is busy, try again soon")
        try:
            if not self.server.daily.take():
                raise BridgeError(429, "rate_limit_exceeded", f"the bridge's limit of {DAILY_LIMIT} a day is used up")
            start = time.monotonic()
            text, usage = ask_claude(prompt, model)
            log.info("answered model=%s in=%d out=%d %.1fs", model, usage["prompt_tokens"],
                     usage["completion_tokens"], time.monotonic() - start)
            return text, usage
        except BridgeError as e:
            log.warning("failed status=%d kind=%s", e.status, e.kind)
            if e.kind == "upstream_auth":  # being signed out shouldn't use up the day
                self.server.daily.give_back()
            raise
        finally:
            self.server.slots.release()

    def send_answer(self, request, model, text, usage):
        base = {"id": "chatcmpl-" + uuid.uuid4().hex[:24], "created": int(time.time()), "model": model}
        if not request.get("stream"):
            return self.send_json(200, {**base, "object": "chat.completion", "usage": usage, "choices": [
                {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}]})
        chunk = {**base, "object": "chat.completion.chunk"}
        events = [{**chunk, "choices": [{"index": 0, "delta": {"role": "assistant", "content": text},
                                         "finish_reason": None}]},
                  {**chunk, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]
        if (request.get("stream_options") or {}).get("include_usage"):
            events.append({**chunk, "choices": [], "usage": usage})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        for event in events:
            self.wfile.write(b"data: " + json.dumps(event).encode() + b"\n\n")
        self.wfile.write(b"data: [DONE]\n\n")


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, key):
        super().__init__(address, Handler)
        self.key = key
        self.slots = threading.BoundedSemaphore(MAX_CONCURRENCY)
        self.daily = DailyLimit(DAILY_LIMIT)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    server = Server((HOST, PORT), load_key(KEY_FILE))
    log.info("listening on %s:%d, %s a day", HOST, PORT, DAILY_LIMIT or "no limit")
    server.serve_forever()


if __name__ == "__main__":
    main()
