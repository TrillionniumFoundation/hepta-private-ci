"""Stage one immutable harness and plan a new explicitly bound Kaggle request."""
import ast
import base64
import gzip
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

REQUEST = "hcsn-adaptive-field-gpu-20261214-v1"
SOURCE_SHA = "88371a0030a40b10fcb349d2b9b28e6b00bc0ca7906507a57019e6759d8168fe"
root = Path.home()/".local/state/hcsn-adaptive-field-qualification-20261214-v1"
root.mkdir(parents=True, exist_ok=True)
if root.is_symlink():
    raise SystemExit("STAGING_SYMLINK_REFUSED")
envelope = json.load(sys.stdin)
if set(envelope) != {"gzip_base64"}:
    raise SystemExit("UNEXPECTED_ENVELOPE")
payload = gzip.decompress(base64.b64decode(envelope["gzip_base64"], validate=True))
if len(payload) != 80030 or hashlib.sha256(payload).hexdigest() != SOURCE_SHA:
    raise SystemExit("DECOMPRESSED_IDENTITY_MISMATCH")
files = {"adaptive_field_cloud_standalone.py": payload.decode("utf-8")}
if set(files) != {"adaptive_field_cloud_standalone.py"}:
    raise SystemExit("UNEXPECTED_STAGED_FILES")
for name, content in files.items():
    payload = content.encode()
    if Path(name).name != name or hashlib.sha256(payload).hexdigest() != SOURCE_SHA:
        raise SystemExit("SOURCE_IDENTITY_MISMATCH")
    ast.parse(content)
    target = root/name
    if target.exists():
        if target.is_symlink() or target.read_bytes() != payload:
            raise SystemExit("STAGING_IDENTITY_CONFLICT")
    else:
        with target.open("xb") as stream:
            stream.write(payload)
    print(json.dumps({"step": "stage", "name": name, "bytes": len(payload),
                      "sha256": hashlib.sha256(payload).hexdigest()}), flush=True)
launcher = Path.home()/".local/bin/hepta-compute"
if hashlib.sha256(launcher.read_bytes()).hexdigest() != "66213676630370f9c65caec2d73aff3bc5083fe8ef6249939a9fea36a30cf4ef":
    raise SystemExit("LAUNCHER_CHANGED")


def clean(value):
    if isinstance(value, dict):
        return {key: ("<redacted>" if re.search("token|secret|password|cookie|authorization|email|ssh_target", key, re.I) else clean(item))
                for key, item in value.items()}
    if isinstance(value, list):
        return [clean(item) for item in value]
    if isinstance(value, str):
        value = value.replace(str(Path.home()), "<worker-home>")
        value = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z]{2,}", "<email-redacted>", value)
        return re.sub(r"https?://\S+\?\S+", "<url-query-redacted>", value)
    return value


args = ["plan", "--provider", "kaggle", "--account", "qiqian", "--accelerator", "T4",
        "--timeout", "300", "--request-id", REQUEST,
        "--source", str(root/"adaptive_field_cloud_standalone.py"),
        "--artifact", "adaptive_field_cloud_bundle.zip", "--json"]
p = subprocess.run([str(launcher), *args], capture_output=True, text=True, timeout=180)
try:
    result = json.loads(p.stdout)
except ValueError:
    result = {"parse_error": True}
print(json.dumps({"step": "plan", "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  "argv": clean(["hepta-compute", *args]), "exit_code": p.returncode,
                  "stdout_sha256": hashlib.sha256(p.stdout.encode()).hexdigest(),
                  "stderr_sha256": hashlib.sha256(p.stderr.encode()).hexdigest(),
                  "result": clean(result), "stderr": clean(p.stderr)}, sort_keys=True), flush=True)
