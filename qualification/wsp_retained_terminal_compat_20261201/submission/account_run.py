#!/usr/bin/env python3
"""One independent private numerical request through the original account guard."""
from __future__ import annotations
import argparse
import hashlib
import importlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import sys
import types

ACCOUNT_RELATIVE = ".local/share/hepta-kaggle/multiaccount-reservation-retirement-6462/account_launcher.py"
ACCOUNT_SHA = "0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70"
NAMES = frozenset(("account_run.py", "kaggle_jobs.py", "kaggle_transport.py", "kaggle_create_only.py"))
REQUEST_ID = "wsp-fresh5-legacy-terminal235-retained32-4cbd-v1"


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read_regular(path, limit):
    import stat
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
            raise ValueError("ENTRY_FILE_IDENTITY")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(limit + 1)
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(data) > limit or any(getattr(info, k) != getattr(after, k) for k in fields):
            raise ValueError("ENTRY_FILE_CHANGED")
        return data
    finally:
        os.close(fd)


def admit(root, expected):
    raw = read_regular(root / "PROTOCOL.json", 65536)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("ENTRY_PROTOCOL_IDENTITY")
    p = json.loads(raw)
    if p.get("status") != "FROZEN_FOR_ONE_PRIVATE_LEGACY_TERMINAL_KAGGLE_REQUEST":
        raise ValueError("ENTRY_DRAFT_NOT_EXECUTABLE")
    if (p.get("schema") != "hepta-fresh5-legacy-terminal235-kaggle-entry-v1"
            or p.get("request_id") != REQUEST_ID
            or p.get("original_account_sha256") != ACCOUNT_SHA
            or set(p.get("source_files", {})) != NAMES):
        raise ValueError("ENTRY_PROTOCOL_SCOPE")
    for name in sorted(NAMES):
        if pin(read_regular(root / name, 131072)) != p["source_files"][name]:
            raise ValueError("ENTRY_SOURCE_IDENTITY")
    if any(name[:-3] in sys.modules for name in NAMES if name != "account_run.py"):
        raise ValueError("ENTRY_FOREIGN_PRELOADED_MODULE")
    binding_raw = read_regular(root / "DATASET_BINDING.private.json", 65536)
    if pin(binding_raw) != p.get("dataset_binding"):
        raise ValueError("ENTRY_ORIGINAL_DATASET_BINDING")
    binding = json.loads(binding_raw)
    ref = binding.get("canonical_ref")
    if (not isinstance(ref, str) or ref.count("/") != 1 or not all(ref.split("/"))
            or binding.get("private") is not True or binding.get("observed_version") != 1
            or binding.get("provider_version_parameter_locked") is not False
            or binding.get("authority") != "external_authenticated_whole_readback"):
        raise ValueError("ENTRY_PRIVATE_V1_CONTENT_PROVENANCE")
    if p.get("dataset_readback_pin") != binding.get("state"):
        raise ValueError("ENTRY_ORIGINAL_COMPLETE_READBACK")
    remote = p.get("remote")
    if remote != {
        "accelerator": "cpu",
        "internet": False,
        "kernel_type": "script",
        "timeout_seconds": 600,
        "dataset_sources": [ref],
        "kernel_sources": [],
        "model_sources": [],
        "competition_sources": [],
        "is_private": True,
    }:
        raise ValueError("ENTRY_REMOTE_SCOPE")
    if p.get("http_timeout_seconds") != 45 or p.get("artifact_byte_limit") != 75497472:
        raise ValueError("ENTRY_RESOURCE_SCOPE")
    if p.get("artifact_manifest") != "fresh5_legacy_terminal235_v1/EXECUTION_MANIFEST.json":
        raise ValueError("ENTRY_MANIFEST_SCOPE")
    if pin(read_regular(root / "payload.py", 2 << 20)) != p.get("payload"):
        raise ValueError("ENTRY_PAYLOAD_IDENTITY")
    return p


def load_original():
    path = Path.home() / ACCOUNT_RELATIVE
    raw = read_regular(path, 65536)
    if hashlib.sha256(raw).hexdigest() != ACCOUNT_SHA:
        raise ValueError("ENTRY_ORIGINAL_ACCOUNT_SOURCE_CHANGED")
    spec = importlib.util.spec_from_file_location("original_hepta_kaggle_account", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require_original_venv():
    venv = Path.home() / ".local/share/hepta-kaggle/venv"
    # Invocation identity is literal: resolving the venv executable's symlink
    # would silently admit the system interpreter and its different SDK setup.
    if (sys.executable != str(venv / "bin/python") or sys.prefix != str(venv)
            or sys.prefix == sys.base_prefix):
        raise ValueError("ENTRY_ORIGINAL_VENV_REQUIRED")


def main():
    os.umask(0o077)
    require_original_venv()
    logging.disable(logging.CRITICAL)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("account")
    parser.add_argument("--protocol-sha256", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("submit-once", "status", "inspect", "artifacts"):
        sub.add_parser(name)
    sub.add_parser("logs").add_argument("--cursor")
    a = parser.parse_args()
    root = Path(__file__).resolve().parent
    p = admit(root, a.protocol_sha256)
    sys.path.insert(0, str(root))
    modules = {name: importlib.import_module(name)
               for name in ("kaggle_transport", "kaggle_jobs", "kaggle_create_only")}
    for name, module in modules.items():
        if Path(module.__file__).resolve() != root / (name + ".py"):
            raise ValueError("ENTRY_IMPORT_ORIGIN")
    if a.account != p.get("configured_account"):
        raise ValueError("ENTRY_FIXED_CONFIGURED_ACCOUNT")
    original = load_original()
    config = json.loads(original.CONFIG.read_text())
    entry, _ = original.invocation(a.account, "batch", sys.argv[2:], config)
    binding = json.loads(read_regular(root / "DATASET_BINDING.private.json", 65536))
    if entry["username"] != binding["canonical_ref"].split("/")[0]:
        raise ValueError("ENTRY_ORIGINAL_DATASET_OWNER_ACCOUNT")
    for name in ("KAGGLE_API_TOKEN", "KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_CONFIG_DIR"):
        os.environ.pop(name, None)
    T = modules["kaggle_transport"]
    A = modules["kaggle_create_only"]
    transport = T.KaggleTransport(timeout=45, credentials_file=entry["credentials_file"],
                                 expected_username=entry["username"])
    transport._load_credentials = types.MethodType(original.isolated_oauth_load, transport)
    adapter = A.CreateOnlyKaggleAdapter(transport, Path(entry["batch_state_dir"]))
    if a.command == "submit-once":
        result = adapter.submit(
            request_id=REQUEST_ID, source=root / "payload.py",
            timeout=p["remote"]["timeout_seconds"], accelerator=p["remote"]["accelerator"],
            internet=False, kernel_type="script", dataset_sources=p["remote"]["dataset_sources"],
            kernel_sources=(), model_sources=(), competition_sources=())
    elif a.command == "status":
        result = adapter.status(REQUEST_ID)
    elif a.command == "logs":
        result = adapter.logs(REQUEST_ID, cursor=a.cursor, limit=16384)
    elif a.command == "artifacts":
        result = adapter.artifacts(REQUEST_ID, max_bytes=p["artifact_byte_limit"],
                                   manifest_name=p["artifact_manifest"])
    else:
        with adapter.ledger.locked(REQUEST_ID):
            record = adapter.ledger.load(REQUEST_ID)
            transport._verify_expected_account(record["account"])
            result = adapter.receipt(record, observation="local_ledger_only")
    print(json.dumps(T.scrub({"ok": True, "result": result}), sort_keys=True, allow_nan=False))
    if a.command == "submit-once":
        return 0 if result.get("submission_state") == "ACCEPTED" else 4
    return 4 if result.get("remote_state") == "ERROR" else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as exc:
        code = getattr(exc, "code", "PRIVATE_NUMERIC_ENTRY_FAILED")
        if not isinstance(code, str) or not code.replace("_", "").isalnum():
            code = "PRIVATE_NUMERIC_ENTRY_FAILED"
        print(json.dumps({"ok": False, "error": {"code": code, "type": type(exc).__name__}}))
        raise SystemExit(2)

