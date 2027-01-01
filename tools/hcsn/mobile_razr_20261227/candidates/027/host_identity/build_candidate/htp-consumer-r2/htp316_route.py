"""Explicit, pinned-source loader for a future 027 HTP controller.

No import cache, old GPU module, controller state, installation or lease is
modified. Original Notally helpers and independent deployment observations are
required from the caller. This is not an automatic route upgrade for 026.
"""
import builtins
import hashlib
from pathlib import Path
import types

ROUTE = "hepta.htp316.controller-evidence-route.v1"
PINS = {
    "htp316_receipt_contract.py": (17192, "2f15f87993edc615859189b48bb569480d99238f85acf777730fb62cda6a3323"),
    "htp316_native_journal.py": (19456, "ec544947164d6c73865e3040d54e54e2c97d94dcc02a50f8af529f51b56116e7"),
    "ordinary_htp316_note_workflow.py": (61620, "20a8a93e4708af0e09ac1ef846cdd187666b9c8b6b1cdddcccb8bb6aafb11553"),
}


def _sources(directory):
    root = Path(directory)
    result = {}
    for name, (size, digest) in PINS.items():
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("HTP316_ROUTE_ORDINARY_SOURCE_REQUIRED: " + name)
        raw = path.read_bytes()
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("HTP316_ROUTE_SOURCE_IDENTITY: " + name)
        result[name] = raw
    return result


def load_modules(directory):
    """Load exact reviewed bytes into isolated modules without sys.modules edits."""
    raw = _sources(directory)
    loaded = {}
    def exact_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name in ("htp316_receipt_contract", "htp316_native_journal"):
            if level or name not in loaded:
                raise ValueError("HTP316_ROUTE_EXPLICIT_DEPENDENCY_REQUIRED")
            return loaded[name]
        return builtins.__import__(name, globals, locals, fromlist, level)
    for filename in PINS:
        name = filename[:-3]
        module = types.ModuleType("hepta_pinned_" + name)
        path = str(Path(directory) / filename)
        module.__file__ = path
        module.__package__ = ""
        module.__dict__["__builtins__"] = dict(vars(builtins), __import__=exact_import)
        exec(compile(raw[filename], path, "exec"), module.__dict__)
        loaded[name] = module
    if _sources(directory) != raw:
        raise ValueError("HTP316_ROUTE_SOURCES_CHANGED_DURING_LOAD")
    contract = loaded["htp316_receipt_contract"]
    workflow = loaded["ordinary_htp316_note_workflow"]
    if workflow.c is not contract or workflow.native.c is not contract or contract.ROUTE != ROUTE:
        raise ValueError("HTP316_ROUTE_DEPENDENCY_IDENTITY")
    return contract, workflow


def configure_route(directory, original_notally_api, original_journal_identity,
                    stem_bytes, head_bytes, independently_verified_deployment):
    """Create the explicit HTP route; no device access or authority is granted."""
    contract, workflow = load_modules(directory)
    fields = {"apk_sha256", "jni_sha256", "artifact_manifest_sha256", "app_uid", "process_name"}
    if type(independently_verified_deployment) is not dict or set(independently_verified_deployment) != fields:
        raise ValueError("HTP316_ROUTE_INDEPENDENT_DEPLOYMENT_FIELDS")
    installed = contract.deployment(contract.Deployment(**independently_verified_deployment))
    model = contract.load_model(stem_bytes, head_bytes)
    workflow.configure(original_notally_api, model, original_journal_identity, installed)
    return contract, workflow
