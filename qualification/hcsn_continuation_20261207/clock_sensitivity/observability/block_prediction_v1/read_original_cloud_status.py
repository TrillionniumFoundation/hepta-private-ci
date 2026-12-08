"""One observation of the original cloud identities; never allocate or submit."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time


ROOT = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/resource_status_after_gn_20261208_v1")
COMMANDS = {
    "colab": ["/home/qian-qi/.local/bin/hepta-colab-account", "qiqian", "manage", "reconcile", "--key",
        "hc-de67954247bdbee4daabba76bb5bb61c7d57fd5b"],
    "kaggle": ["/home/qian-qi/.local/bin/hepta-kaggle-account", "qiqian", "batch", "--http-timeout", "30", "resume", "--request-id",
        "hc-142fb3fa5a56eb613c2d59e03fde83359a64ee1a"],
}
PUBLIC_KEYS = {"ok", "state", "phase", "code", "error_code", "http_status", "api_error_code", "api_error_status",
    "denied_permission", "rpc_action", "runtime_submit_attempts", "kernel_submit_attempts", "owned_runtime",
    "owned_kernel", "remote_effect_unknown", "reservation_released", "allocation_confirmed"}


def write(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as out:
        out.write(raw); out.flush(); os.fsync(out.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def public_fields(value, found):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in PUBLIC_KEYS and (item is None or isinstance(item, (bool, int, float)) or
                    isinstance(item, str) and len(item) < 160 and re.fullmatch(r"[A-Za-z0-9_./:-]+", item)):
                if {"field": key, "value": item} not in found:
                    found.append({"field": key, "value": item})
            public_fields(item, found)
    elif isinstance(value, list):
        for item in value:
            public_fields(item, found)


def observe(provider):
    began = time.perf_counter()
    command = COMMANDS[provider]
    timed_out = False
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=55, check=False)
        stdout, stderr, code = done.stdout, done.stderr, done.returncode
    except subprocess.TimeoutExpired as error:
        timed_out = True
        stdout, stderr, code = error.stdout or b"", error.stderr or b"", None
    stdout_pin = write(ROOT / (provider + ".stdout.private"), stdout)
    stderr_pin = write(ROOT / (provider + ".stderr.private"), stderr)
    fields, parsed = [], False
    try:
        public_fields(json.loads(stdout), fields); parsed = True
    except (ValueError, TypeError):
        pass
    return {"provider": provider, "original_identity": command[-1], "command": command,
        "returncode": code, "CLI_timeout": timed_out, "stdout_is_JSON": parsed,
        "public_status_fields": fields, "private_original_stdout": stdout_pin, "private_original_stderr": stderr_pin,
        "seconds": time.perf_counter() - began, "observed_UTC": datetime.now(timezone.utc).isoformat(),
        "new_allocation_or_kernel_submission_requested": False, "account_rotation": False,
        "release_requested": False, "automatic_retry": False,
        "this_read_cannot_reclassify_historical_unknown_cost_as_zero": True}


def main():
    began = time.perf_counter()
    ROOT.mkdir(mode=0o700, exist_ok=False)
    write(ROOT / "INTENT.json", (json.dumps({"commands": COMMANDS, "original_identities_only": True,
        "authorization": "root requested one current original-key read; no create, resend, release or account rotation"}, indent=2) + "\n").encode())
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(observe, COMMANDS))
    receipt = {"schema": "hepta.original-cloud-status-after-GN.v1", "results": results,
        "seconds_before_receipt": time.perf_counter() - began, "raw_account_information_remains_owner_private": True}
    pin = write(ROOT / "PUBLIC_RECEIPT.json", (json.dumps(receipt, indent=2) + "\n").encode())
    print(json.dumps({**receipt, "public_receipt": pin}))


if __name__ == "__main__":
    main()
