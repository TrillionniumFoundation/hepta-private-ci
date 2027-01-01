"""Explicit source-export Core -> complete native workspace -> ELF object.

This seam is not an Agent selector or an installed-package backend. It admits
one primitive-v8 Core with the ordinary hosted verifier, frames one closed
workspace and uses the existing pinned four-stage pipeline. The generated
object is never loaded or executed. Source and manifest pins are identities,
not proofs of compiler correctness or complete language support.
"""
from __future__ import annotations

from hashlib import sha256
import importlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys
import time

from .hia_core_module_graph_image import MAX_BYTES, WORKSPACE_SCHEMA
from .hia_native_helpers import native_helpers_scope_active
from .hia_producer_scope_state import COMPILER_PRODUCER, HOSTED_SCALAR_PRODUCER
from .hia_program import SCALARS, verify_program
from .hia_program_tools import bounded_json_wire
from .hia_program_selfhost import IMPORTS, SelfhostBuildRejected, TARGET, _path
from .hia_schema import SCHEMA_V8
from .object_symbols import inspect_object_symbols

PROFILE = "hepta.hia.core.complete-pipeline-source-object.v1"
CONTEXT_SCHEMA = "hepta.hia.core.complete-pipeline-source-context.v1"
MAX_SECONDS = 20.0
MAX_CONTEXT_BYTES = 65536
ROOT = Path(__file__).resolve().parents[1]
LOADED_SOURCE_PATHS = (
    "hepta/hia_core_api.py",
    "hepta/hia_complete_pipeline_source.py",
    "hepta/hia_program.py",
    "hepta/hia_program_tools.py",
    "hepta/hia_program_selfhost.py",
    "hepta/hia_native_helpers.py",
    "hepta/hia_producer_scope_state.py",
    "hepta/object_symbols.py",
    "hepta/artifact_publication.py",
    "tools/compile_hia_core_workspace.py",
    "tools/build_hia_core_workspace_pipeline.py",
    "tools/hia_selfhost_contract.py",
)
_CONTEXT_FIELDS = frozenset({
    "schema", "profile", "target", "source_root", "core_schema",
    "verified_input_sha256", "canonical_core_sha256", "canonical_core_bytes",
    "workspace_sha256", "workspace_bytes", "function_count", "exports",
    "loaded_source_paths",
})


def _reject(code, message):
    raise SelfhostBuildRejected(code, message)


def _digest(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _remaining(deadline):
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        _reject("E_HIA_SELFHOST_BUDGET", "a finite absolute pipeline deadline is required")
    left = deadline - time.monotonic()
    if left <= 0:
        _reject("E_HIA_SELFHOST_TIMEOUT", "the source wrapper exhausted its original deadline")
    return left


def _unselected():
    """Conservative presence check, not a lock against concurrent selection."""
    if (native_helpers_scope_active()
            or COMPILER_PRODUCER.get() is not None
            or HOSTED_SCALAR_PRODUCER.get() is not None
            or any(key.startswith("HEPTA_HIA_") and key.endswith("_MANIFEST")
                   for key in os.environ)):
        _reject("E_HIA_SELFHOST_PROFILE", "complete source pipeline cannot inherit another producer")
    # A selected producer must already have imported its defining module.
    # Inspect these ContextVars without importing another producer or image.
    for name in ("hia_typed_workspace_producer", "hia_resource_workspace_producer",
                 "hia_compiler_owned_source_producer"):
        module = sys.modules.get("hepta." + name)
        if module is not None:
            active = getattr(module, "_ACTIVE", None)
            if active is None or active.get() is not None:
                _reject("E_HIA_SELFHOST_PROFILE", "complete source pipeline requires exclusive selection")


def _source_root(value):
    root = _path(value)
    if root != ROOT or root.resolve(strict=True) != root:
        _reject("E_HIA_SELFHOST_SOURCE", "source_root must be this exact nonsymlink source export")
    return root


def _loaded_source_binding(root, sources=None):
    """Bind loaded module origins to the same complete source export."""
    root = _source_root(root)
    observed = set()
    # Also check transitively loaded product modules; a matching caller string
    # or the twelve control modules alone must not accept a mixed source tree.
    # This observes a trusted Python process, not an attestation of its bytecode.
    for name, module in tuple(sys.modules.items()):
        if not (name == "hepta" or name.startswith("hepta.") or name.startswith("tools.")):
            continue
        relative = name.replace(".", "/")
        location = getattr(module, "__file__", None)
        expected = (root / (relative + ".py"), root / relative / "__init__.py")
        if (type(location) is not str or Path(location).absolute() not in expected
                or Path(location).resolve(strict=True) != Path(location).absolute()):
            _reject("E_HIA_SELFHOST_SOURCE", "loaded source origin differs: " + name)
        path = Path(location).absolute().relative_to(root).as_posix()
        if sources is not None and (path not in sources or not _digest(sources[path])):
            _reject("E_HIA_SELFHOST_SOURCE", "loaded source is outside the registered authority: " + path)
        observed.add(path)
    if not set(LOADED_SOURCE_PATHS) <= observed:
        _reject("E_HIA_SELFHOST_SOURCE", "required source-export control modules are missing")
    builder = sys.modules["tools.build_hia_core_workspace_pipeline"]
    contract = sys.modules["tools.hia_selfhost_contract"]
    if builder.ROOT != root or contract.ROOT != root:
        _reject("E_HIA_SELFHOST_SOURCE", "pipeline builder or contract uses another source root")
    return tuple(sorted(observed))


def _pipeline(root):
    # tools is a namespace in the source export, not an installed fallback.
    spec = importlib.util.find_spec("tools")
    locations = () if spec is None or spec.submodule_search_locations is None else tuple(
        Path(item).absolute() for item in spec.submodule_search_locations)
    if spec is None or spec.origin is not None or set(locations) != {root / "tools"}:
        _reject("E_HIA_SELFHOST_SOURCE", "the same source-export tools namespace is required")
    module = importlib.import_module("tools.compile_hia_core_workspace")
    importlib.import_module("tools.build_hia_core_workspace_pipeline")
    _loaded_source_binding(root)
    return module


def _frame_core(document, root, deadline):
    """Preserve every admitted function; move only public exports to the wrapper."""
    _remaining(deadline)
    _unselected()
    checked = verify_program(document)
    _remaining(deadline)
    value = checked.as_dict()
    if (checked.structured_bytes is not None or value.get("schema") != SCHEMA_V8
            or set(value) not in ({"schema", "module", "functions"},
                                  {"schema", "module", "functions", "exports"})):
        _reject("E_HIA_SELFHOST_PROFILE", "only explicit primitive-v8 Core is admitted")
    # Preserve the caller's already admitted explicit export sequence.  Only
    # an implicit scalar inventory receives the existing canonical sort.
    exports = list(value["exports"]) if "exports" in value else sorted(checked.scalar_entrypoints)
    functions = {function["name"]: function for function in value["functions"]}
    if not 1 <= len(exports) <= 128:
        _reject("E_HIA_SELFHOST_PROFILE", "one to 128 existing scalar exports are required")
    for name in exports:
        function = functions[name]
        if (len(function["params"]) > 16 or len(function["returns"]) > 1
                or any(param["type"] not in SCALARS - {"unit"} for param in function["params"])
                or any(kind not in SCALARS for kind in function["returns"])):
            _reject("E_HIA_SELFHOST_PROFILE", "export is outside the unchanged scalar ABI: " + name)
    # as_dict is a detached snapshot. No caller container backs this workspace.
    core = {key: value[key] for key in ("schema", "module", "functions")}
    workspace = {"schema": WORKSPACE_SCHEMA, "entry": core["module"],
                 "modules": [{"core": core, "imports": [], "exports": exports}]}
    _unselected()
    wire = bounded_json_wire(workspace, MAX_BYTES, ensure_ascii=False)
    _remaining(deadline)
    canonical = checked.canonical_bytes
    digest = sha256(canonical).hexdigest()
    context = {
        "schema": CONTEXT_SCHEMA, "profile": PROFILE, "target": TARGET,
        "source_root": str(root), "core_schema": SCHEMA_V8,
        "verified_input_sha256": digest, "canonical_core_sha256": digest,
        "canonical_core_bytes": len(canonical),
        "workspace_sha256": sha256(wire).hexdigest(), "workspace_bytes": len(wire),
        "function_count": len(core["functions"]), "exports": exports,
        "loaded_source_paths": list(LOADED_SOURCE_PATHS),
    }
    raw = bounded_json_wire(context, MAX_CONTEXT_BYTES)
    _remaining(deadline)
    return wire, raw


def _pairs(items):
    value = {}
    for key, item in items:
        if key in value:
            _reject("E_HIA_SELFHOST_PROFILE", "duplicate source wrapper context field")
        value[key] = item
    return value


def _admit_context(raw, wire, sources, deadline):
    """Check internal receipt metadata, never accept it as Core authority.

    Only the public wrapper constructs this context from its actual admission.
    The native pipeline independently admits the complete workspace. Calling a
    private Python helper is not an alternative public proof/admission route.
    """
    _remaining(deadline)
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_CONTEXT_BYTES:
        _reject("E_HIA_SELFHOST_PROFILE", "a bounded immutable wrapper context is required")
    value = json.loads(raw, object_pairs_hook=_pairs)
    if type(value) is not dict or set(value) != _CONTEXT_FIELDS:
        _reject("E_HIA_SELFHOST_PROFILE", "closed source wrapper context required")
    fixed = {"schema": CONTEXT_SCHEMA, "profile": PROFILE, "target": TARGET,
             "core_schema": SCHEMA_V8, "loaded_source_paths": list(LOADED_SOURCE_PATHS)}
    if any(type(value[key]) is not type(item) or value[key] != item
           for key, item in fixed.items()):
        _reject("E_HIA_SELFHOST_PROFILE", "source wrapper profile or loaded-source inventory differs")
    exports = value["exports"]
    if (type(value["source_root"]) is not str
            or type(exports) is not list or not 1 <= len(exports) <= 128
            or any(type(name) is not str
                   or re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]{0,127}", name) is None
                   for name in exports)
            or len(exports) != len(set(exports))
            or type(value["function_count"]) is not int
            or not len(exports) <= value["function_count"] <= 1024
            or type(value["canonical_core_bytes"]) is not int
            or not 0 < value["canonical_core_bytes"] <= MAX_BYTES
            or type(value["workspace_bytes"]) is not int or value["workspace_bytes"] != len(wire)
            or value["workspace_sha256"] != sha256(wire).hexdigest()
            or not _digest(value["canonical_core_sha256"])
            or value["verified_input_sha256"] != value["canonical_core_sha256"]):
        _reject("E_HIA_SELFHOST_PROFILE", "source wrapper input binding differs")
    _unselected()
    if (type(sources) is not dict or not set(LOADED_SOURCE_PATHS) <= sources.keys()
            or any(not _digest(sources[path]) for path in LOADED_SOURCE_PATHS)):
        _reject("E_HIA_SELFHOST_SOURCE", "registered wrapper and complete pipeline sources are required")
    _loaded_source_binding(value["source_root"], sources)
    if bounded_json_wire(value, MAX_CONTEXT_BYTES) != raw:
        _reject("E_HIA_SELFHOST_PROFILE", "source wrapper context must be canonical")
    _remaining(deadline)
    return value


def _inspect_capture_and_object(wire, data, capture, context, deadline):
    """Bind actual completed capture and exact object symbols before publication."""
    _remaining(deadline)
    expected = {
        "returncode": 0, "stdin_bytes": len(wire), "stdin_written_bytes": len(wire),
        "stdin_sha256": sha256(wire).hexdigest(),
        "stdout_bytes": len(data), "stdout_sha256": sha256(data).hexdigest(),
        "stderr_bytes": 0, "stderr_sha256": sha256(b"").hexdigest(),
        "stdout_complete": True, "stderr_complete": True, "leader_reaped": True,
        "execution": "sealed-memfd-exec", "runtime_executable_dependencies": [],
    }
    if (type(capture) is not dict
            or any(type(capture.get(key)) is not type(value) or capture.get(key) != value
                   for key, value in expected.items())
            or type(capture.get("wall_seconds")) not in (int, float)
            or not math.isfinite(capture["wall_seconds"]) or capture["wall_seconds"] < 0):
        _reject("E_HIA_SELFHOST_CAPTURE", "original complete native capture does not bind this object")
    symbols = inspect_object_symbols(data, "ELF64", 62)
    if (symbols["defined"] != frozenset(context["exports"])
            or not symbols["undefined"] <= IMPORTS):
        _reject("E_HIA_SELFHOST_OBJECT", "complete pipeline object imports or exports differ")
    _remaining(deadline)
    return {key: sorted(value) for key, value in symbols.items()}


def _build_core_pipeline_object(document, output_directory, *, source_root, manifest,
                                manifest_sha256, deadline, target, kind, linker,
                                machine_plan, foreign_buffer_exports):
    """The public API supplies the deadline before importing this module."""
    if (type(target) is not str or target != TARGET or type(kind) is not str or kind != "object"
            or linker is not None or machine_plan is not None
            or type(foreign_buffer_exports) not in (tuple, list) or foreign_buffer_exports):
        _reject("E_HIA_SELFHOST_PROFILE", "source pipeline emits only canonical x86-64 ELF objects")
    if not _digest(manifest_sha256) or manifest is None:
        _reject("E_HIA_SELFHOST_PIN", "an independent lowercase operator manifest SHA256 is required")
    if _remaining(deadline) > MAX_SECONDS:
        _reject("E_HIA_SELFHOST_BUDGET", "source pipeline cannot extend its original twenty seconds")
    _unselected()
    root = _source_root(source_root)
    pipeline = _pipeline(root)
    _remaining(deadline)
    wire, context = _frame_core(document, root, deadline)
    _unselected()
    _loaded_source_binding(root)
    _remaining(deadline)
    # The existing two-file directory transaction owns validation, publication,
    # final closes and failure withdrawal under this same absolute deadline.
    return pipeline.compile_pipeline(
        wire, manifest, output_directory, _deadline=deadline,
        _manifest_sha256=manifest_sha256, _source_context=context)
