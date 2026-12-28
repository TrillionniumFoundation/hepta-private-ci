"""One read-only evaluation of the configured Kaggle T4 pool."""
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess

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


args = ["evaluate", "--provider", "kaggle", "--accelerator", "T4", "--timeout", "300", "--json"]
p = subprocess.run([str(launcher), *args], capture_output=True, text=True, timeout=160)
try:
    result = json.loads(p.stdout)
except ValueError:
    result = {"parse_error": True}
print(json.dumps({"step": "configured-colab-pool-evaluation", "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  "argv": ["hepta-compute", *args], "exit_code": p.returncode,
                  "stdout_sha256": hashlib.sha256(p.stdout.encode()).hexdigest(),
                  "stderr_sha256": hashlib.sha256(p.stderr.encode()).hexdigest(),
                  "result": clean(result), "stderr": clean(p.stderr)}, sort_keys=True), flush=True)
