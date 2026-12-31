"""Load the unchanged qualified wrapper only after metadata and private-input gates."""
from dataclasses import asdict
from pathlib import Path
import importlib
import sys
from handle_actual_common import require
from handle_actual_contract import ARENA_LIMITS

BASE = Path(__file__).resolve().parent
WRAPPER = BASE / "qualified_wrapper"
MODULES = {"legacy_bindings": "legacy_bindings.py",
           "handle_records": "handle_records.py", "verified_handles": "verified_handles.py",
           "affine_exact": "legacy/affine_exact.py", "ledger_model": "legacy/ledger_model.py",
           "ledger_codec": "legacy/ledger_codec.py", "envelope_ledger": "legacy/envelope_ledger.py"}


def load_runtime(frozen_paths, context_sha, result):
    expected = {name: str((WRAPPER / relative).resolve())
                for name, relative in MODULES.items()}
    require(set(expected.values()) <= set(frozen_paths), "all live wrapper modules are frozen")
    for name, path in expected.items():
        module = sys.modules.get(name)
        if module is not None:
            require(str(Path(module.__file__).resolve()) == path, "foreign module cache: " + name)
    sys.path.insert(0, str(WRAPPER))
    try:
        records = importlib.import_module("handle_records")
        bindings = importlib.import_module("legacy_bindings")
        handles = importlib.import_module("verified_handles")
    finally:
        sys.path.remove(str(WRAPPER))
    observed = {name: str(Path(sys.modules[name].__file__).resolve()) for name in expected}
    require(observed == expected, "active imported-module identities")
    result["active_wrapper_paths"] = observed
    limits = records.ArenaLimits(**ARENA_LIMITS)
    binding = bindings.binding_for_context_digest(context_sha, asdict(limits))
    result["wrapper_binding"] = binding

    class PublicRuntime:
        def open(self, context_bytes, trace):
            return handles.Arena.open(context_bytes, binding=binding, limits=limits, trace=trace)

    return PublicRuntime()

