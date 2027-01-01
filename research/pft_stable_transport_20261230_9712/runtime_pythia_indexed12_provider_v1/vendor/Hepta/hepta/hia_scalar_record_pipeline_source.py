"""Explicit scalar-record source export through the existing native HIA owners.

Original structured input crosses a fresh bounded child. HIA performs nominal
lowering; Python owns JSON transport, file custody and independent primitive
admission. This local Linux x86-64 object path is not a sandbox, installed or
Agent backend, or a compiler/machine-refinement proof.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import stat
import struct
import sys
import tempfile
import time

from . import hia_complete_pipeline_source as primitive
from .clang_capture import CaptureRejected, run_bounded
from .hia_program import SCALARS, _decode, verify_program
from .hia_program_selfhost import SelfhostBuildRejected, TARGET, _OutputDirectory, _path, _read
from .hia_program_tools import bounded_json_wire
from .hia_schema import COMPOSITE_SCHEMA_V4, SCHEMA_V8

ROOT = Path(__file__).resolve().parents[1]
PROFILE = "hepta.hia.core.scalar-record-source-object.v1"
BUNDLE_SCHEMA = "hepta.hia.scalar-record-pipeline-operator.v1"
CONTEXT_SCHEMA = "hepta.hia.scalar-record-pipeline-context.v1"
RESULT_SCHEMA = "hepta.hia.scalar-record-native-lowering.v1"
CHILD = "tools/hia_scalar_record_pipeline_child.py"
MAX_INPUT = 64 << 10
MAX_PRIMITIVE = 128 << 10
MAX_STDOUT = 512 << 10
MAX_STDERR = 64 << 10
MAX_CONTEXT = 2 << 20
MAX_BUNDLE = 1 << 20
MAX_SECONDS = 20.0
MAX_WORKER_ADDRESS = 1 << 30
ROLES = ("types", "helpers", "functions", "constructor", "outer")
SELECTORS = {
    "types": "HEPTA_HIA_COMPOSITE_TYPES_MANIFEST",
    "helpers": "HEPTA_HIA_TASK_HELPERS_MANIFEST",
    "functions": "HEPTA_HIA_COMPOSITE_FUNCTIONS_MANIFEST",
    "constructor": "HEPTA_HIA_COMPOSITE_CONSTRUCTOR_MANIFEST",
    "outer": "HEPTA_HIA_COMPOSITE_OUTER_MANIFEST",
}
KERNELS = {"functions": ("admit", "records", "advanced", "terms", "render"),
           "constructor": ("owner", "render"), "outer": ("owner", "render")}
LIMITS = {"manifest": 1 << 20, "image": 1 << 20, "compiler": 1 << 20,
          "cold": 16 << 20, "pipeline": 4198400}
_BUNDLE_FIELDS = {"schema", "profile", "target", "source_root", "compiler", "cold_report",
                  "selectors", "pipeline", "source_manifest", "files"}
_CONTEXT_FIELDS = {"schema", "profile", "target", "source_root", "exports", "primitive_context", "lowering"}
_OPS = frozenset({"const", "int.add.wrap", "int.sub.wrap", "int.mul.wrap",
                  "record.make", "record.unpack", "record.get"})
_IDENT = re.compile(r"[A-Za-z_][A-Za-z_0-9]{0,127}\Z")
_remaining = primitive._remaining
_unselected = primitive._unselected
_source_root = primitive._source_root
_inspect_capture_and_object = primitive._inspect_capture_and_object


def _reject(message, code="E_HIA_SCALAR_RECORD_PROFILE"):
    raise SelfhostBuildRejected(code, message)


def _json(raw):
    return json.loads(raw, object_pairs_hook=primitive._pairs,
                      parse_constant=lambda value: _reject("nonfinite control JSON"))


def _sha(raw):
    return sha256(raw).hexdigest()


def _map_sha(value):
    return _sha(json.dumps(value, sort_keys=True, separators=(",", ":")).encode())


def _pin(snapshot, kind):
    return {"path": str(snapshot.path), "kind": kind,
            "bytes": len(snapshot.raw), "sha256": _sha(snapshot.raw)}


def _name(value):
    if type(value) is not str or _IDENT.fullmatch(value) is None or value.startswith("__hia_"):
        _reject("profile requires ordinary bounded ASCII names")
    return value


def _fields(value, fields, where):
    if type(value) is not dict or set(value) != set(fields):
        _reject("closed " + where + " fields required")


def _profile(raw):
    """Subset/size gate only: no type resolution, slot assignment or lowering."""
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_INPUT:
        _reject("one immutable structured input of at most 64 KiB is required")
    document, canonical = _decode(raw)
    _fields(document, {"schema", "module", "types", "functions"}, "structured module")
    if document["schema"] != COMPOSITE_SCHEMA_V4 or len(canonical) > MAX_INPUT:
        _reject("this explicit profile accepts composite v4 only")
    _name(document["module"])
    definitions = document["types"]
    if type(definitions) is not list or not 1 <= len(definitions) <= 16:
        _reject("one to sixteen scalar record declarations are required")
    names = set(); scalars = SCALARS - {"unit"}
    for item in definitions:
        _fields(item, {"name", "kind", "params", "fields"}, "record")
        name = _name(item["name"])
        if item["kind"] != "record" or item["params"] != [] or name in names or name in SCALARS:
            _reject("only distinct nongeneric record declarations are selected")
        names.add(name)
        if type(item["fields"]) is not list or not 1 <= len(item["fields"]) <= 16:
            _reject("a selected record has one to sixteen scalar fields")
        for field in item["fields"]:
            _fields(field, {"name", "type"}, "record field"); _name(field["name"])
            if type(field["type"]) is not str or field["type"] not in scalars:
                _reject("nested, recursive, generic, unit and resource fields are outside this profile")
    functions = document["functions"]
    if type(functions) is not list or not 1 <= len(functions) <= 16:
        _reject("one to sixteen scalar functions are required")
    def parameters(items, *, nominal):
        if type(items) is not list or len(items) > 16:
            _reject("parameter/output inventory exceeds the selected bound")
        for item in items:
            _fields(item, {"name", "type"}, "parameter/output"); _name(item["name"])
            if type(item["type"]) is not str or item["type"] not in (scalars | names if nominal else scalars):
                _reject("parameter/output type is outside the selected scalar record profile")
    for function in functions:
        _fields(function, {"name", "params", "returns", "effects", "entry", "blocks"}, "function")
        _name(function["name"]); _name(function["entry"])
        parameters(function["params"], nominal=False)
        if (type(function["returns"]) is not list or len(function["returns"]) > 1
                or any(type(kind) is not str or kind not in scalars for kind in function["returns"])
                or function["effects"] != []):
            _reject("the selected public ABI is scalar and has no effects")
        blocks = function["blocks"]
        if type(blocks) is not list or len(blocks) != 1:
            _reject("this first record profile has one straight-line block per function")
        block = blocks[0]; _fields(block, {"id", "params", "ops", "term"}, "block")
        _name(block["id"]); parameters(block["params"], nominal=False)
        if type(block["ops"]) is not list or len(block["ops"]) > 128:
            _reject("selected block instruction bound exceeded")
        for instruction in block["ops"]:
            _fields(instruction, {"op", "args", "out", "attrs"}, "instruction")
            if type(instruction["op"]) is not str or instruction["op"] not in _OPS:
                _reject("only record.make/unpack/get and selected scalar arithmetic are admitted")
            if type(instruction["args"]) is not list or len(instruction["args"]) > 16:
                _reject("instruction argument bound exceeded")
            for name in instruction["args"]:
                _name(name)
            parameters(instruction["out"], nominal=True)
            if type(instruction["attrs"]) is not dict:
                _reject("instruction attributes must be an object")
        _fields(block["term"], {"op", "values"}, "return")
        if block["term"]["op"] != "ret" or type(block["term"]["values"]) is not list or len(block["term"]["values"]) > 1:
            _reject("only a scalar return terminator is selected")
        for name in block["term"]["values"]:
            _name(name)
    # Duplicate fields/SSA, selected-field existence, arities and actual types
    # remain native semantic checks. In-profile invalid cases reach the owners.
    return document, canonical


def _input(document):
    if type(document) is bytes:
        raw = document
    elif type(document) is str:
        if len(document) > MAX_INPUT:
            _reject("structured input exceeds its byte profile")
        raw = document.encode("utf-8")
    elif type(document) is dict:
        raw = bounded_json_wire(document, MAX_INPUT, ensure_ascii=False)
    else:
        _reject("submit original structured JSON, not a pre-lowered or VerifiedProgram value")
    _profile(raw)
    return raw


def _relative(base, value):
    if (type(value) is not str or not value or "\\" in value or "\0" in value
            or Path(value).is_absolute() or any(p in ("", ".", "..") for p in value.split("/"))):
        _reject("owner bundle component path must be a strict relative path")
    return base / value


def _graph(selectors, pipeline, compiler, cold, read):
    """Read all existing manifests without importing or executing an HIA image."""
    from tools.build_hia_json_preflight import admit_cold_build
    from tools.build_hia_core_workspace_pipeline import SCHEMA, SOURCES
    if type(selectors) is not dict or set(selectors) != set(ROLES):
        _reject("all five original native owner selections are mandatory")
    compiler_snapshot, cold_snapshot = read(compiler, "compiler"), read(cold, "cold")
    sources = admit_cold_build(compiler_snapshot.raw, cold_snapshot.raw)
    compiler_sha, cold_sha = _sha(compiler_snapshot.raw), _sha(cold_snapshot.raw)
    prefix = "examples/hia_bootstrap/"
    def single(path, stem, schema):
        manifest = read(path, "manifest"); value = _json(manifest.raw)
        _fields(value, {"schema", "source_sha256", "image_path", "image_sha256", "compiler_sha256"}, "image manifest")
        if (value["schema"] != schema or value["source_sha256"] != sources.get(prefix + stem + ".hepta")
                or value["compiler_sha256"] != compiler_sha
                or type(value["image_path"]) is not str or Path(value["image_path"]).name != value["image_path"]):
            _reject("original native image manifest source/compiler differs")
        image = read(_relative(manifest.path.parent, value["image_path"]), "image")
        if _sha(image.raw) != value["image_sha256"]:
            _reject("original native image bytes differ from its manifest")
    single(selectors["types"], "composite_types", "hepta.hia.composite-types-native.v1")
    single(selectors["helpers"], "task_helpers", "hepta.hia.task-helpers-native.v1")
    for role in ("functions", "constructor", "outer"):
        manifest = read(selectors[role], "manifest"); value = _json(manifest.raw)
        fields = {"schema", "kernels", "types_source_sha256"}
        if role != "constructor":
            fields.add("helpers_source_sha256")
        if role == "outer":
            fields.add("function_sources_sha256")
        _fields(value, fields, role + " manifest")
        if (value["schema"] != "hepta.hia.composite-" + role + "-native.v1"
                or type(value["kernels"]) is not dict or set(value["kernels"]) != set(KERNELS[role])
                or value["types_source_sha256"] != sources.get(prefix + "composite_types.hepta")
                or (role != "constructor" and value["helpers_source_sha256"] != sources.get(prefix + "task_helpers.hepta"))
                or (role == "outer" and value["function_sources_sha256"] != {
                    n: sources.get(prefix + "composite_function_" + n + ".hepta") for n in KERNELS["functions"]})):
            _reject("complete native owner or dependency inventory differs")
        singular = "function" if role == "functions" else role
        for name in KERNELS[role]:
            single(_relative(manifest.path.parent, value["kernels"][name]),
                   "composite_" + singular + "_" + name,
                   "hepta.hia.composite-" + singular + "-" + name + "-native.v1")
    manifest = read(pipeline, "manifest"); value = _json(manifest.raw)
    if (type(value) is not dict or value.get("schema") != SCHEMA
            or value.get("status") != "NATIVE_WORKSPACE_PIPELINE_BUILT"
            or value.get("source_manifest") != sources
            or value.get("source_sha256") != {name: sources.get(name) for name in SOURCES}
            or value.get("cold_report_sha256") != cold_sha
            or type(value.get("image_sha256")) is not dict or value["image_sha256"].get("compiler") != compiler_sha
            or value.get("mandatory_complete_primitive_Core_admission") is not True
            or value.get("executable_path") != "hia-workspace-compile"):
        _reject("existing primitive pipeline is not from the same exact cold/source/compiler")
    executable = read(manifest.path.parent / "hia-workspace-compile", "pipeline")
    if (_sha(executable.raw) != value.get("executable_sha256") or len(executable.raw) < 64
            or executable.raw[:7] != b"\x7fELF\x02\x01\x01"
            or struct.unpack_from("<HH", executable.raw, 16) != (2, 62)):
        _reject("existing primitive pipeline executable differs")
    return sources


@dataclass(frozen=True)
class _Bundle:
    manifest: object
    value: dict
    snapshots: tuple


def _bundle(path, expected, deadline):
    _remaining(deadline)
    if not primitive._digest(expected):
        _reject("an independent operator manifest SHA256 is mandatory", "E_HIA_SELFHOST_PIN")
    manifest = _read(path, MAX_BUNDLE)
    if _sha(manifest.raw) != expected:
        _reject("operator manifest differs from the independent SHA256", "E_HIA_SELFHOST_PIN")
    value = _json(manifest.raw); _fields(value, _BUNDLE_FIELDS, "operator manifest")
    if (value["schema"] != BUNDLE_SCHEMA or value["profile"] != PROFILE or value["target"] != TARGET
            or value["source_root"] != str(ROOT)):
        _reject("operator profile/target/source export differs")
    rows = value["files"]
    if type(rows) is not list or not 1 <= len(rows) <= 48:
        _reject("bounded complete operator file inventory required")
    pins = {}
    for row in rows:
        _fields(row, {"path", "kind", "bytes", "sha256"}, "operator file")
        path = _path(row["path"])
        if (str(path) != row["path"] or row["path"] in pins or type(row["kind"]) is not str or row["kind"] not in LIMITS
                or type(row["bytes"]) is not int or not 0 < row["bytes"] <= LIMITS[row["kind"]]
                or not primitive._digest(row["sha256"])):
            _reject("operator file identity is not closed and bounded")
        pins[row["path"]] = row
    snapshots = {}
    def read(path, kind):
        _remaining(deadline); path = _path(path); key = str(path)
        if key not in pins or pins[key]["kind"] != kind:
            _reject("an actual owner dependency is outside the independently pinned inventory")
        snapshot = _read(path, LIMITS[kind])
        if _pin(snapshot, kind) != pins[key]:
            _reject("operator input identity changed", "E_HIA_SELFHOST_STALE")
        if key in snapshots and snapshots[key] != snapshot:
            _reject("repeated dependency read changed", "E_HIA_SELFHOST_STALE")
        snapshots[key] = snapshot
        return snapshot
    sources = _graph(value["selectors"], value["pipeline"], value["compiler"], value["cold_report"], read)
    if set(snapshots) != set(pins) or value["source_manifest"] != sources:
        _reject("operator inventory/source map is not exactly the dependency graph")
    if sum(row["kind"] == "image" for row in rows) != 11:
        _reject("the original five owners require their complete eleven-image inventory")
    if _read(manifest.path, MAX_BUNDLE) != manifest:
        _reject("operator manifest changed during complete admission", "E_HIA_SELFHOST_STALE")
    _remaining(deadline)
    return _Bundle(manifest, value, tuple(snapshots[key] for key in sorted(snapshots)))


def _loaded_source_binding(root, sources=None):
    paths = primitive._loaded_source_binding(root, sources)
    own = "hepta/hia_scalar_record_pipeline_source.py"
    if own not in paths or (sources is not None and CHILD not in sources):
        _reject("the record wrapper/child must belong to the registered source export")
    return paths


def _tool_identity(path):
    """Observe a trusted external interpreter; do not call it sealed input."""
    path = _path(path)
    if path.resolve(strict=True) != path:
        _reject("interpreter observation requires its canonical path")
    def identity(info):
        return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
                info.st_uid, info.st_gid, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK), "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= 128 << 20:
            _reject("bounded regular interpreter observation required")
        raw = stream.read((128 << 20) + 1); after = os.fstat(stream.fileno())
        if len(raw) != before.st_size or identity(before) != identity(after):
            _reject("interpreter changed during complete observation", "E_HIA_SELFHOST_STALE")
    if identity(path.stat(follow_symlinks=False)) != identity(before):
        _reject("interpreter path changed during observation", "E_HIA_SELFHOST_STALE")
    return {"path": str(path), "bytes": len(raw), "sha256": _sha(raw),
            "host_identity": [str(item) for item in identity(before)], "sealed_executable": False}


def _capture_record(command, raw, capture, *, failure=None, elapsed=None):
    if failure is None:
        out, err = capture.raw_stdout, capture.raw_stderr
        if type(out) is not bytes or type(err) is not bytes:
            _reject("native lowering capture omitted original raw streams", "E_HIA_SELFHOST_CAPTURE")
        rc, out_size, err_size = capture.returncode, len(out), len(err)
    else:
        observation = failure.capture
        out, err = (None, None) if observation is None else (observation.stdout, observation.stderr)
        rc = None if observation is None else observation.returncode
        out_size = None if observation is None else observation.stdout_total_bytes
        err_size = None if observation is None else observation.stderr_total_bytes
    return {"transport": "clang_capture.run_bounded", "command": command,
            "returncode": rc, "stdin_prepared_bytes": len(raw), "stdin_sha256": _sha(raw),
            "stdout_base64": None if out is None else base64.b64encode(out).decode("ascii"),
            "stderr_base64": None if err is None else base64.b64encode(err).decode("ascii"),
            "stdout_snapshot_bytes": out_size, "stderr_snapshot_bytes": err_size,
            "stdout_snapshot_complete": out is not None and len(out) == out_size,
            "stderr_snapshot_complete": err is not None and len(err) == err_size,
            "capture_returned_successfully": failure is None,
            "failure_code": None if failure is None else failure.code,
            "capture_error": None if failure is None else failure.capture_error,
            "wall_seconds": elapsed, "stdin_consumption_inferred_from_parent": False,
            "sandbox_or_all_descendant_reap_claimed": False}


def _admit_result(result, raw, bundle):
    fields = {"schema", "status", "input_bytes", "input_sha256", "structured_sha256",
              "primitive_core", "primitive_sha256", "operator_sha256", "source_manifest_sha256",
              "loaded_source_sha256", "native_transport_calls", "hosted_lowering_calls",
              "primitive_admission_rechecked", "generated_object_executed", "machine_refinement_proved"}
    _fields(result, fields, "native lowering result")
    document, canonical = _profile(raw)
    fixed = {"schema": RESULT_SCHEMA, "status": "NATIVE_SCALAR_RECORD_LOWERED",
             "input_bytes": len(raw), "input_sha256": _sha(raw), "structured_sha256": _sha(canonical),
             "operator_sha256": _sha(bundle.manifest.raw),
             "source_manifest_sha256": _map_sha(bundle.value["source_manifest"]),
             "hosted_lowering_calls": 0, "primitive_admission_rechecked": True,
             "generated_object_executed": False, "machine_refinement_proved": False}
    if any(type(result[k]) is not type(v) or result[k] != v for k, v in fixed.items()):
        _reject("native lowering result does not bind the original structured input")
    counts = result["native_transport_calls"]
    if (type(counts) is not dict or set(counts) != {"constructor", "types", "functions", "outer"}
            or any(type(n) is not int or n <= 0 for n in counts.values())):
        _reject("completed native owner transport observations are required")
    required = {CHILD, "hepta/hia_scalar_record_pipeline_source.py", "hepta/hia_program.py",
                "hepta/hia_program_composite.py", "hepta/hia_composite_constructor_native.py",
                "hepta/hia_composite_types_native.py", "hepta/hia_composite_functions_native.py",
                "hepta/hia_composite_outer_native.py", "hepta/hia_task_helpers_native.py"}
    loaded = result["loaded_source_sha256"]
    if (type(loaded) is not dict or not required <= loaded.keys()
            or any(bundle.value["source_manifest"].get(name) != digest for name, digest in loaded.items())):
        _reject("native child loaded source identities differ")
    core = result["primitive_core"]
    if type(core) is not str or len(core) > MAX_PRIMITIVE:
        _reject("bounded complete primitive Core output required")
    primitive_raw = core.encode("utf-8")
    if len(primitive_raw) > MAX_PRIMITIVE or _sha(primitive_raw) != result["primitive_sha256"]:
        _reject("primitive output bytes/hash differ")
    # Fresh ordinary Core admission; never run Python composite lowering here.
    checked = verify_program(primitive_raw); value = checked.as_dict()
    expected = {f["name"]: f for f in document["functions"]}
    actual = {f["name"]: f for f in value["functions"]}
    if (checked.structured_bytes is not None or checked.canonical_bytes != primitive_raw
            or value["schema"] != SCHEMA_V8 or value["module"] != document["module"]
            or len(expected) != len(document["functions"]) or len(actual) != len(value["functions"])
            or set(actual) != set(expected) or value.get("exports") != sorted(expected)):
        _reject("native output must retain the entire scalar module and export inventory")
    for name, original in expected.items():
        lowered = actual[name]
        if ([p["type"] for p in original["params"]] != [p["type"] for p in lowered["params"]]
                or original["returns"] != lowered["returns"] or original["effects"] != lowered["effects"]):
            _reject("native lowering changed the public scalar interface")
    return primitive_raw


def _lower(raw, bundle, deadline):
    _remaining(deadline)
    python = Path(sys.executable).resolve(strict=True)
    tool = _tool_identity(python)
    command = [str(python), "-I", "-S", "-B", str(ROOT / CHILD),
               str(bundle.manifest.path), _sha(bundle.manifest.raw), repr(float(deadline))]
    observation = None; started = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="hia-scalar-record-") as directory:
            environment = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
                           "TMPDIR": directory, "PYTHONDONTWRITEBYTECODE": "1"}
            if "HOME" in os.environ:
                environment["HOME"] = os.environ["HOME"]
            captured = run_bounded(command, cwd=directory, input_text=raw.decode("utf-8"),
                timeout=_remaining(deadline), stdin_limit=MAX_INPUT, stdout_limit=MAX_STDOUT,
                stderr_limit=MAX_STDERR, env=environment, _deadline=deadline)
            observation = _capture_record(command, raw, captured, elapsed=time.monotonic() - started)
            _remaining(deadline)
            if type(captured.returncode) is not int or captured.returncode != 0 or captured.raw_stderr:
                _reject("native scalar record child refused; original capture is attached", "E_HIA_SCALAR_RECORD_NATIVE")
            result = _json(captured.raw_stdout)
            primitive_raw = _admit_result(result, raw, bundle)
            if _tool_identity(python) != tool:
                _reject("Python executable changed during native lowering", "E_HIA_SELFHOST_STALE")
            if _bundle(bundle.manifest.path, _sha(bundle.manifest.raw), deadline) != bundle:
                _reject("native lowering inputs changed", "E_HIA_SELFHOST_STALE")
        _remaining(deadline)
        return primitive_raw, {"operator_path": str(bundle.manifest.path),
            "operator_sha256": _sha(bundle.manifest.raw), "original_structured_utf8": raw.decode("utf-8"),
            "result": result, "capture": observation, "python": tool, "deadline": float(deadline)}
    except BaseException as error:
        if isinstance(error, CaptureRejected):
            observation = _capture_record(command, raw, None, failure=error, elapsed=time.monotonic() - started)
        error.record_lowering_capture = observation
        error.record_lowering_input = raw
        # A post-failure identity error never masks the actual primary cause.
        try:
            if _tool_identity(python) != tool:
                error.add_note("Python identity changed after the primary lowering failure")
        except BaseException as secondary:
            error.add_note("post-failure Python identity unavailable: " + str(secondary))
        raise


def _check_context_inputs(context, sources, deadline):
    _remaining(deadline)
    lowering = context["lowering"]
    if type(lowering["deadline"]) is not float or lowering["deadline"] != deadline:
        _reject("native lowering must retain the same original absolute deadline")
    bundle = _bundle(lowering["operator_path"], lowering["operator_sha256"], deadline)
    if bundle.value["source_manifest"] != sources:
        _reject("record and primitive pipeline no longer use the same exact source")
    python = lowering["python"]
    _fields(python, {"path", "bytes", "sha256", "host_identity", "sealed_executable"}, "interpreter observation")
    if _tool_identity(python["path"]) != python:
        _reject("native lowering interpreter changed before publication", "E_HIA_SELFHOST_STALE")
    _loaded_source_binding(ROOT, sources)
    return bundle


def _admit_context(raw, wire, sources, deadline):
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_CONTEXT:
        _reject("bounded immutable scalar record context required")
    value = _json(raw); _fields(value, _CONTEXT_FIELDS, "scalar record context")
    if (value["schema"] != CONTEXT_SCHEMA or value["profile"] != PROFILE
            or value["target"] != TARGET or value["source_root"] != str(ROOT)):
        _reject("scalar record context profile differs")
    lowering = value["lowering"]
    _fields(lowering, {"operator_path", "operator_sha256", "original_structured_utf8", "result", "capture", "python", "deadline"}, "lowering context")
    bundle = _check_context_inputs(value, sources, deadline)
    original = lowering["original_structured_utf8"]
    if type(original) is not str or len(original) > MAX_INPUT:
        _reject("original structured bytes are missing")
    original = original.encode("utf-8")
    primitive_raw = _admit_result(lowering["result"], original, bundle)
    capture = lowering["capture"]
    if (type(capture) is not dict or type(capture.get("returncode")) is not int or capture["returncode"] != 0
            or capture.get("capture_returned_successfully") is not True
            or capture.get("stdin_prepared_bytes") != len(original) or capture.get("stdin_sha256") != _sha(original)
            or capture.get("stdout_snapshot_complete") is not True or capture.get("stderr_snapshot_complete") is not True
            or capture.get("failure_code") is not None or capture.get("capture_error") is not None):
        _reject("complete original native child capture is required")
    expected_command = [lowering["python"]["path"], "-I", "-S", "-B", str(ROOT / CHILD),
                        lowering["operator_path"], lowering["operator_sha256"], repr(float(deadline))]
    if capture.get("command") != expected_command or capture.get("transport") != "clang_capture.run_bounded":
        _reject("native child command differs from the fixed same-deadline source entry")
    try:
        out = base64.b64decode(capture["stdout_base64"], validate=True)
        err = base64.b64decode(capture["stderr_base64"], validate=True)
    except (ValueError, TypeError) as error:
        raise SelfhostBuildRejected("E_HIA_SELFHOST_CAPTURE", "invalid preserved native capture") from error
    if (len(out) > MAX_STDOUT or err or capture["stdout_snapshot_bytes"] != len(out)
            or capture["stderr_snapshot_bytes"] != 0 or _json(out) != lowering["result"]):
        _reject("native child original streams do not join its result")
    expected_wire, expected_context = primitive._frame_core(primitive_raw, ROOT, deadline)
    if (wire != expected_wire or value["primitive_context"] != _json(expected_context)
            or value["exports"] != value["primitive_context"]["exports"]):
        _reject("native lowered Core does not join the exact primitive workspace")
    primitive._admit_context(expected_context, wire, sources, deadline)
    if bounded_json_wire(value, MAX_CONTEXT) != raw:
        _reject("scalar record context must be canonical")
    return value


def _build_scalar_record_pipeline_object(document, output_directory, *, source_root,
                                          manifest, manifest_sha256, deadline, target, kind):
    if target != TARGET or type(target) is not str or kind != "object" or type(kind) is not str:
        _reject("scalar record pipeline emits only Linux x86-64 ELF objects")
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        _reject("native scalar record lowering requires Linux x86-64")
    if _remaining(deadline) > MAX_SECONDS:
        _reject("scalar record wrapper cannot extend the original twenty seconds")
    _unselected(); root = _source_root(source_root)
    pipeline = primitive._pipeline(root)
    raw = _input(document); output = _path(output_directory)
    if output.exists() or output.is_symlink():
        _reject("a new output directory is required before selecting native code")
    directory = _OutputDirectory(output.parent)
    try:
        directory.check()
    finally:
        directory.close()
    bundle = _bundle(manifest, manifest_sha256, deadline)
    _loaded_source_binding(root, bundle.value["source_manifest"])
    primitive_raw, lowering = _lower(raw, bundle, deadline)
    try:
        wire, primitive_context = primitive._frame_core(primitive_raw, root, deadline)
        context = {"schema": CONTEXT_SCHEMA, "profile": PROFILE, "target": TARGET,
            "source_root": str(root), "exports": _json(primitive_context)["exports"],
            "primitive_context": _json(primitive_context), "lowering": lowering}
        context_raw = bounded_json_wire(context, MAX_CONTEXT)
        pipeline_path = bundle.value["pipeline"]
        pipeline_pin = next(row["sha256"] for row in bundle.value["files"] if row["path"] == pipeline_path)
        _unselected(); _remaining(deadline)
        # The old transaction owns final readbacks/closes/deadline/withdrawal.
        return pipeline.compile_pipeline(wire, pipeline_path, output, _deadline=deadline,
            _manifest_sha256=pipeline_pin, _source_context=context_raw, _scalar_record=True)
    except BaseException as error:
        error.record_lowering_capture = lowering["capture"]
        error.record_lowering_input = raw
        raise
