#!/usr/bin/env python3
"""Source-pinned account adapter for ACK-only recovery; no creation command."""
import argparse
import hashlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import stat
import sys
CORE_SHA = "bb774ec6b0e3fb606efd4fab5e8b74ed3492e9e283e2d17e804b625141d5e9a0"

class ReconcileError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message

    def as_dict(self):
        return {"code": self.code, "message": self.message}

PINS = {
    "kaggle_transport.py": "99e44c8054eab22534399de3eef9088fcbb98406f64726ab99241d6b5054566c",
    "kaggle_jobs.py": "5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef",
    "kaggle_create_only.py": "0efeea9fcb10350720b41e197ae70ff7a3c8907f4e741efa689681c24073ea35",
    "hepta_kaggle.py": "e6cb8a000dba3a238b08a43e760bb691d6211a98e5b6842f97f5d02b764fd301",
    "tool_contract.py": "5b6a7fe714fdd32506707651ee3a98d9e81846e3eaaab4db83bda13d5895f309",
}
LAUNCHER_SHA = "0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70"


def checked_file(path, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        s = os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_uid != os.getuid() or s.st_nlink != 1 or s.st_size > 131072:
            raise ReconcileError("SOURCE_FILE_INVALID", "A pinned installed file failed admission.")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(131073)
        if len(raw) != s.st_size or (expected and hashlib.sha256(raw).hexdigest() != expected):
            raise ReconcileError("SOURCE_FILE_MISMATCH", "A pinned installed file changed.")
        after = os.fstat(fd)
        if (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
            raise ReconcileError("SOURCE_FILE_CHANGED", "A pinned installed file changed while read.")
        return raw
    finally:
        os.close(fd)


def main():
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--original-launcher", type=Path, required=True)
    p.add_argument("--account", required=True)
    p.add_argument("--request-id", required=True)
    p.add_argument("--expected-record-sha256", required=True)
    p.add_argument("--expected-source-sha256", required=True)
    p.add_argument("--http-timeout", type=int, default=45)
    a = p.parse_args()
    if not 1 <= a.http_timeout <= 60:
        raise ReconcileError("INVALID_TIMEOUT", "HTTP timeout must be in 1..60.")
    core_path = Path(__file__).with_name("ack_reconcile.py")
    core_raw = checked_file(core_path, CORE_SHA)
    core_scope = {"__name__": "frozen_ack_reconcile"}
    exec(compile(core_raw, str(core_path), "exec"), core_scope)
    reconcile = core_scope["reconcile"]
    core_error = core_scope["ReconcileError"]
    launcher_raw = checked_file(a.original_launcher, LAUNCHER_SHA)
    spec = importlib.util.spec_from_file_location("frozen_account_launcher", a.original_launcher)
    launcher = importlib.util.module_from_spec(spec)
    # Execute exactly the bytes checked above; module main is not invoked.
    exec(compile(launcher_raw, str(a.original_launcher), "exec"), launcher.__dict__)
    config = json.loads(checked_file(launcher.CONFIG))
    if a.account not in config["accounts"]:
        raise ReconcileError("ACCOUNT_NOT_CONFIGURED", "The selected account is not configured.")
    entry, original_argv = launcher.invocation(
        a.account, "batch",
        ["--http-timeout", str(a.http_timeout), "resume", "--request-id", a.request_id],
        config)
    release = launcher.RELEASES["batch"]
    for name, expected in PINS.items():
        checked_file(release / name, expected)
    for name in ("KAGGLE_API_TOKEN", "KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_CONFIG_DIR"):
        os.environ.pop(name, None)
    for name in ("kaggle_transport", "kaggle_jobs", "kaggle_create_only", "tool_contract"):
        if name in sys.modules:
            raise ReconcileError("FOREIGN_PRELOAD", "A transport module was imported before admission.")
    sys.path.insert(0, str(release))
    import kaggle_transport
    from kaggle_create_only import CreateOnlyKaggleAdapter
    kaggle_transport.KaggleTransport._load_credentials = launcher.isolated_oauth_load
    # The original launcher exclusively supplies identity, credential and state.
    # No corresponding caller overrides are present in this entry's CLI.
    original = argparse.ArgumentParser(add_help=False)
    original.add_argument("--state-dir", required=True)
    original.add_argument("--credentials-file", required=True)
    original.add_argument("--expected-username", required=True)
    original.add_argument("--http-timeout", type=int, required=True)
    original.add_argument("command", choices=["resume"])
    original.add_argument("--request-id", required=True)
    routed = original.parse_args(original_argv)
    transport = kaggle_transport.KaggleTransport(
        timeout=routed.http_timeout, credentials_file=routed.credentials_file,
        expected_username=routed.expected_username)
    adapter = CreateOnlyKaggleAdapter(transport, Path(routed.state_dir))
    try:
        result = reconcile(adapter, a.request_id,
                           expected_record_sha256=a.expected_record_sha256,
                           expected_source_sha256=a.expected_source_sha256)
        print(json.dumps(kaggle_transport.scrub({"ok": True, "result": result}), sort_keys=True))
        return 4 if result.get("remote_state") == "ERROR" else 0
    except (ReconcileError, core_error, kaggle_transport.AdapterError) as exc:
        print(json.dumps(kaggle_transport.scrub({"ok": False, "error": exc.as_dict()}), sort_keys=True))
        return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ReconcileError as exc:
        print(json.dumps({"ok": False, "error": exc.as_dict()}, sort_keys=True))
        raise SystemExit(1)
