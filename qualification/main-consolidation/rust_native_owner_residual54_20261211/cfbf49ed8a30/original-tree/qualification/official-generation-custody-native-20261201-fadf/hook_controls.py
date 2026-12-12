"""Run the actual hook against fixed creation and refusal inputs; no Git network."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
COMMIT = "18b9a0a9d4847df66c5e62e9ab585b487cffe33f"
TARGET = "refs/heads/evidence/official-generation-originals-fadf"
REMOTE = "https://github.com/TrillionniumFoundation/hepta-private-ci.git"
GOOD = f"{COMMIT} {COMMIT} {TARGET} {'0' * 40}\n"
cases = [
    ("create", GOOD, [REMOTE, REMOTE], 0),
    ("existing-exact", GOOD.replace("0" * 40, COMMIT), [REMOTE, REMOTE], 1),
    ("existing-other", GOOD.replace("0" * 40, "a" * 40), [REMOTE, REMOTE], 1),
    ("wrong-new-object", GOOD.replace(COMMIT, "b" * 40), [REMOTE, REMOTE], 1),
    ("different-target", GOOD.replace(TARGET, "refs/heads/main"), [REMOTE, REMOTE], 1),
    ("different-remote", GOOD, [REMOTE, REMOTE + "-different"], 1),
    ("two-updates", GOOD + GOOD, [REMOTE, REMOTE], 1),
    ("empty", "", [REMOTE, REMOTE], 1),
    ("deletion", f"(delete) {'0' * 40} {TARGET} {COMMIT}\n", [REMOTE, REMOTE], 1),
    ("short-old", GOOD.replace("0" * 40, "0" * 39), [REMOTE, REMOTE], 1),
]
with tempfile.TemporaryDirectory(prefix="hepta-fixed-push-controls-") as temporary:
    for name, text, args, expected in cases:
        receipt = Path(temporary) / (name + ".json")
        environment = dict(os.environ, HEPTA_PUBLICATION_HOOK_RECEIPT=str(receipt))
        process = subprocess.run([sys.executable, "-B", str(ROOT / "hooks/pre-push"), *args],
                                 input=text, text=True, capture_output=True, timeout=10, env=environment)
        value = json.loads(receipt.read_bytes())
        print(json.dumps({"case": name, "expected": expected, "returncode": process.returncode,
                          "receipt": value, "stdout": process.stdout, "stderr": process.stderr}), flush=True)
        if process.returncode != expected or value["status"] != ("ALLOWED_CREATE_ONLY" if expected == 0 else "REFUSED"):
            raise RuntimeError("actual fixed hook control failed: " + name)
print(json.dumps({"status": "PASS", "controls": len(cases), "git_network_requests": 0, "native_pushes": 0}))
