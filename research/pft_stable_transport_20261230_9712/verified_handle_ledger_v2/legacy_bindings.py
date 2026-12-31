"""Load unchanged, pinned legacy sources in a trusted fresh Python process."""
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path

_BASE = Path(__file__).resolve().parent
_LEGACY = _BASE / "legacy"
_EXPECTED = {
    "affine_exact": "993d980422dd903380a654ebafd932e20d6808f232cbad532af42d814c019692",
    "ledger_model": "0eed8666483fe313225a2fa1110e36f94a18831016255058d2b40c1bb6deaba5",
    "envelope_ledger": "b50bc496a263332717fd8f613b48620d02b92673491c72053cfb30b97916e043",
    "ledger_codec": "ded6566bfcfac067a0c74b884db8c9f14fa4c6acbb93a3aba13e0e8cf76b26c2",
}
_t0, _c0 = time.monotonic(), time.process_time()
_sources = {}
for _name, _sha in _EXPECTED.items():
    _path = _LEGACY / (_name + ".py")
    _raw = _path.read_bytes()
    if hashlib.sha256(_raw).hexdigest() != _sha:
        raise RuntimeError("legacy source identity mismatch: " + _name)
    _sources[_name + ".py"] = {"bytes": len(_raw), "sha256": _sha}
    if _name in sys.modules:
        _module = sys.modules[_name]
        if Path(getattr(_module, "__file__", "")).resolve() != _path:
            raise RuntimeError("foreign preloaded legacy module: " + _name)
    else:
        _spec = importlib.util.spec_from_file_location(_name, _path)
        _module = importlib.util.module_from_spec(_spec)
        sys.modules[_name] = _module
        _spec.loader.exec_module(_module)
    globals()[_name] = _module

_WRAPPER_NAMES = ("legacy_bindings.py", "handle_records.py", "verified_handles.py")
_wrapper = {}
for _name in _WRAPPER_NAMES:
    _raw = (_BASE / _name).read_bytes()
    _wrapper[_name] = {"bytes": len(_raw), "sha256": hashlib.sha256(_raw).hexdigest()}


def _digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


LEGACY_PROFILE_SHA256 = _digest(_sources)
WRAPPER_PROFILE_SHA256 = _digest(_wrapper)
BOOTSTRAP_AUDIT = {
    "legacy_sources": _sources, "wrapper_sources": _wrapper,
    "source_hash_bytes": sum(x["bytes"] for x in _sources.values()) +
                         sum(x["bytes"] for x in _wrapper.values()),
    "wall_seconds": time.monotonic() - _t0,
    "cpu_seconds": time.process_time() - _c0,
    "scope": "source hashing and legacy module loading; not total physical I/O",
}


def binding_for_context_digest(context_sha256, arena_limits):
    """Provenance binding, not authentication or a replacement for full Context."""
    ledger_model.validate_sha(context_sha256)
    return {
        "schema": "hepta.verified-handles.wrapper-context.v1",
        "context_sha256": context_sha256,
        "arena_limits_sha256": _digest(arena_limits),
        "legacy_profile_sha256": LEGACY_PROFILE_SHA256,
        "wrapper_profile_sha256": WRAPPER_PROFILE_SHA256,
    }


def bootstrap_audit():
    return json.loads(json.dumps(BOOTSTRAP_AUDIT))
