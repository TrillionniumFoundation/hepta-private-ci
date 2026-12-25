"""Execute one pinned planned request, collect its artifacts and confirm release."""
import datetime
import hashlib
import json
from pathlib import Path
import re
import subprocess

REQUEST = "hcsn-vectorized-contact-gpu-20261214-v1"
DIGEST = "601b35cc8eea867781a25f5368f0c4fdef764ea92af3797af76e1752d81579ca"
SOURCE_SHA = "f0356135185e516cdb8b77821d58c4265f74d06d2061003a1a6f7821bcbe2baa"
PROVISION = "hc-776932af0c184303661e9a180f8236b17103fd6c"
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


def run(step, argv, timeout):
    try:
        p = subprocess.run([str(launcher), *argv], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(json.dumps({"step": step, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                          "argv": ["hepta-compute", *argv], "controller_error": "CLI_TIMEOUT",
                          "timeout_seconds": timeout, "retry_execute": False}), flush=True)
        return None, {}
    try:
        result = json.loads(p.stdout)
    except ValueError:
        result = {"parse_error": True}
    print(json.dumps({"step": step, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      "argv": ["hepta-compute", *argv], "exit_code": p.returncode,
                      "stdout_sha256": hashlib.sha256(p.stdout.encode()).hexdigest(),
                      "stderr_sha256": hashlib.sha256(p.stderr.encode()).hexdigest(),
                      "result": clean(result), "stderr": clean(p.stderr)}, sort_keys=True), flush=True)
    return p.returncode, result


def identity(record):
    return (record.get("request_id") == REQUEST and record.get("digest") == DIGEST
            and record.get("account") == "qiqian" and record.get("provider") == "colab"
            and record.get("provision_key") == PROVISION
            and record.get("intent", {}).get("source_sha256") == SOURCE_SHA
            and record.get("intent", {}).get("accelerator") == "T4"
            and record.get("intent", {}).get("timeout") == 300
            and record.get("intent", {}).get("artifacts") == ["vectorized_gpu_bundle.zip"])


rc, before = run("pre-execute-inspect", ["inspect", "--request-id", REQUEST], 120)
prior = before.get("result", {})
if rc or not before.get("ok") or not identity(prior) or prior.get("state") != "PLANNED":
    raise SystemExit("PINNED_PLANNED_IDENTITY_NOT_CONFIRMED")

# Only one execute invocation. The subsequent commands address this same
# server-owned request, including when execution observation is incomplete.
run("execute", ["execute", "--request-id", REQUEST], 420)
run("collect", ["collect", "--request-id", REQUEST, "--max-bytes", "65536"], 180)
rc, final = run("post-collect-inspect", ["inspect", "--request-id", REQUEST], 120)
record = final.get("result", {})
release = record.get("receipts", {}).get("release", {})
confirmed = (rc == 0 and final.get("ok") and identity(record)
             and record.get("state") == "COLLECTED"
             and record.get("effects", {}).get("release", {}).get("status") == "confirmed"
             and release.get("phase") == "released"
             and release.get("owned_runtime") is True and release.get("owned_kernel") is True
             and release.get("key") == PROVISION)
print(json.dumps({"step": "controller-summary", "request_id": REQUEST,
                  "digest": DIGEST, "release_confirmed": bool(confirmed),
                  "scientific_outcome": clean(record.get("outcome")),
                  "controller_exit_is_not_scientific_qualification": True}), flush=True)
if not confirmed:
    raise SystemExit("FINAL_RELEASE_NOT_CONFIRMED")
