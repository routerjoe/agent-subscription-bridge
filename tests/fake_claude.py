#!/usr/bin/env python3
"""Stands in for the claude command, so the tests need no account and no network."""
import json
import os
import sys
import time

prompt, mode = sys.stdin.read(), os.environ.get("FAKE_MODE", "ok")
if mode == "slow":
    time.sleep(30)
if mode == "crash":
    sys.exit("something broke")
result = {"ok": "Echo: " + prompt, "quota": "You've hit your session limit", "auth": "Not logged in · Please run /login",
          "empty": ""}[mode]
if mode == "ok":
    result += f"\nargs={json.dumps(sys.argv[1:])}\ncwd={os.getcwd()} files={os.listdir('.')}"
print(json.dumps({"type": "result", "subtype": "success", "is_error": mode in ("quota", "auth"), "result": result,
                  "usage": {"input_tokens": 3, "cache_read_input_tokens": 4, "output_tokens": 5}}))
