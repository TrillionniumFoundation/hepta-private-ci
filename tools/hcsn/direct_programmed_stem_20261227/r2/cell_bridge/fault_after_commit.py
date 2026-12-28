"""Qualification fixture: retain a real committed response, corrupt only its acknowledgement."""

import json
from pathlib import Path
import subprocess
import sys

payload = sys.stdin.buffer.read(65537)
if len(payload) > 65536:
    raise ValueError("fixture input bound")
receipt = Path(sys.argv[1])
if receipt.exists():
    raise FileExistsError(receipt)
result = subprocess.run(sys.argv[2:], input=payload, capture_output=True, timeout=20)
if result.returncode:
    sys.stderr.buffer.write(result.stderr)
    raise SystemExit(result.returncode)
response = json.loads(result.stdout)
with receipt.open("xb") as stream:
    stream.write(result.stdout)
response["input_digest"] = "0" * 64
print(json.dumps(response, separators=(",", ":")))
