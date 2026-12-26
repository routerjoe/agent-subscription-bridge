import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bridge  # noqa: E402

KEY = "k" * 40
ASK = {"messages": [{"role": "user", "content": "Is this plan sound?"}]}


class BridgeTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(bridge, "CLAUDE_BIN", os.path.join(HERE, "fake_claude.py")))
        self.server = bridge.Server(("127.0.0.1", 0), KEY)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, path="/v1/chat/completions", body=ASK, key=KEY, mode="ok"):
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        data = None if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", data, headers)
        with mock.patch.dict(os.environ, FAKE_MODE=mode):
            try:
                with urllib.request.urlopen(request, timeout=20) as r:
                    return r.status, r.read().decode()
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, e.read().decode()

    def test_answers_and_counts_usage(self):
        status, body = self.call()
        body = json.loads(body)
        self.assertEqual(status, 200)
        self.assertIn("Is this plan sound?", body["choices"][0]["message"]["content"])
        self.assertEqual(body["usage"], {"prompt_tokens": 7, "completion_tokens": 5, "total_tokens": 12})

    def test_runs_without_tools_in_an_empty_folder_that_is_deleted(self):
        text = json.loads(self.call()[1])["choices"][0]["message"]["content"]
        args = json.loads(text.split("args=")[1].split("\n")[0])
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertNotIn("Is this plan sound?", " ".join(args))
        cwd, files = text.split("cwd=")[1].split(" files=")
        self.assertEqual(files, "[]")
        self.assertFalse(os.path.exists(cwd))

    def test_wrong_or_missing_key_is_rejected(self):
        for key in (None, "wrong", KEY + "x", "clé"):
            with self.subTest(key=key):
                self.assertEqual(self.call(key=key)[0], 401)
        self.assertEqual(self.call("/v1/models", body=None, key=None)[0], 401)

    def test_health_needs_no_key(self):
        status, body = self.call("/healthz", body=None, key=None)
        self.assertEqual((status, json.loads(body)["claude_found"]), (200, True))

    def test_errors_are_never_passed_off_as_answers(self):
        for mode, expected in (("quota", 429), ("auth", 503), ("empty", 502), ("crash", 502)):
            with self.subTest(mode=mode):
                self.assertEqual(self.call(mode=mode)[0], expected)

    def test_slow_answer_times_out(self):
        with mock.patch.object(bridge, "TIMEOUT", 0.5):
            self.assertEqual(self.call(mode="slow")[0], 504)

    def test_missing_cli_is_a_clean_error(self):
        with mock.patch.object(bridge, "CLAUDE_BIN", "/nope/claude"):
            self.assertEqual(self.call()[0], 502)

    def test_daily_limit(self):
        self.server.daily.limit = 1
        self.assertEqual([self.call(mode=m)[0] for m in ("auth", "auth", "ok", "ok")], [503, 503, 200, 429])

    def test_bad_requests(self):
        for body in (b"not json", [], {"messages": []}, {**ASK, "model": "--dangerous"}):
            with self.subTest(body=body):
                self.assertEqual(self.call(body=body)[0], 400)

    def test_model_name_is_passed_on(self):
        self.assertIn('"--model", "sonnet"', json.loads(self.call(body={**ASK, "model": "sonnet"})[1])
                      ["choices"][0]["message"]["content"])

    def test_streaming(self):
        body = self.call(body={**ASK, "stream": True, "stream_options": {"include_usage": True}})[1]
        events = [line[6:] for line in body.splitlines() if line.startswith("data: ")]
        self.assertEqual(events[-1], "[DONE]")
        self.assertIn("Is this plan sound?", json.loads(events[0])["choices"][0]["delta"]["content"])
        self.assertEqual(json.loads(events[-2])["usage"]["total_tokens"], 12)

    def test_long_chats_drop_the_oldest_turns_and_keep_instructions(self):
        chat = [{"role": "system", "content": "Be blunt."}] + [
            {"role": "user", "content": f"turn {i} " + "x" * 100} for i in range(20)]
        prompt = bridge.build_prompt(chat, max_bytes=600)
        self.assertIn("Be blunt.", prompt)
        self.assertIn("turn 19", prompt)
        self.assertNotIn("turn 0 ", prompt)
        with self.assertRaises(bridge.BridgeError):
            bridge.build_prompt(chat[:2], max_bytes=50)


if __name__ == "__main__":
    unittest.main()
