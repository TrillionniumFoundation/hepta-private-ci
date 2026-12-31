"""Freeze verified private extraction artifacts for the existing CPU600 contract.

This is a local preparation tool. It never requests cloud resources, performs a
model forward, imports torch, or copies private inputs into the public source.
The generated remote manifest is a staging declaration; the normal runtime
must still verify remote ownership, permissions, bytes and resource admission.
"""

import argparse
import ast
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import types
import zipfile


MIB = 1024 * 1024
SOURCE_LIMIT = 262144
INPUT_FILE_LIMIT = 4 * MIB
INPUT_TOTAL_LIMIT = 8 * MIB
TRANSPORT_LIMIT = 9 * MIB
MANIFEST_LIMIT = 131072
TERMINAL_LIMIT = 256 * 1024
LICENSE = "User-Authorized-Private-and-Apache-2.0"
TERMINAL_STATUS = "COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION"
BASE_ID = "24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7"
PARENTS = {
    "configured_parent": {
        "candidate_id": "76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6",
        "adapter_sha256": "52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73",
    },
    "latest_retained": {
        "candidate_id": "8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a",
        "adapter_sha256": "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0",
    },
}
INPUT_PINS = {
    "training": "4fbb42cb01cfe474eaf3e1858ccb59ab5125bf3490326bd72e865613adc5ca62",
    "protection": "e27fb274c18065858f77e4e4bed5f2ee25c9dc76983d3c309b4d80ca325e7ffc",
    "development": "d1373a8319e422cb7626ff15ff428d54a77e77cc58bc9552d3559683ae1c2953",
}
ARTIFACT_NAMES = (
    "configured_parent.features.private.npz",
    "latest_retained.features.private.npz",
    "head_weights.private.npz",
)
MODULE_NAMES = (
    "runner_body.py", "input_contract.py", "row_obstruction.py",
    "protected_row.py", "independent_checks.py", "margin_edit.py",
)
SHA_PATTERN = re.compile(r"[0-9a-f]{64}\Z")
FILE_PATTERN = re.compile(r"[A-Za-z0-9_.-]{1,120}\Z")
# Existing v24 hepta_compute_base.SAFE_ID syntax; task ownership is the request ID.
REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def strict_json(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key: " + key)
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def require_sha(value, field):
    if not isinstance(value, str) or SHA_PATTERN.fullmatch(value) is None:
        raise ValueError("Invalid SHA-256 identity: " + field)
    return value


def absolute_path(value, *, must_exist=True, directory=False):
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts or "\x00" in str(path):
        raise ValueError("An absolute non-traversing path is required")
    for component in reversed((path, *path.parents)):
        try:
            info = component.lstat()
        except FileNotFoundError:
            if must_exist or component != path:
                raise
            continue
        if stat.S_ISLNK(info.st_mode):
            raise ValueError("Symlink paths are not accepted")
        if component != path and not stat.S_ISDIR(info.st_mode):
            raise ValueError("A path parent is not a directory")
    if must_exist and directory and not path.is_dir():
        raise ValueError("Expected a directory")
    return path


def read_regular(path, limit):
    path = absolute_path(path)
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NONBLOCK | os.O_NOFOLLOW
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
            raise ValueError("Expected a bounded ordinary file: " + path.name)
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    current = path.lstat()
    if len(raw) > limit or identity(before) != identity(after) or identity(before) != identity(current):
        raise ValueError("File changed while freezing: " + path.name)
    return raw


def check_false_fields(value, names, where):
    for name in names:
        if value.get(name) is not False:
            raise ValueError(where + " must declare " + name + "=false")


def validate_terminal(terminal):
    if not isinstance(terminal, dict) or terminal.get("schema") != "pft.actual-row-feature-extraction.v1":
        raise ValueError("Unknown extraction terminal schema")
    if terminal.get("status") != TERMINAL_STATUS:
        raise ValueError("Extraction has not completed the required full baseline execution")
    check_false_fields(terminal, (
        "production_mutated", "optimizer_created", "development_labels_read",
        "independent_evaluation_qualified", "torch_cuda_initialized_at_end",
    ), "Extraction")
    counts = {"model_loads": 2, "model_load_attempts": 2, "full_forwards": 98,
              "full_forward_attempts": 98, "complete_snapshot_checks_inside_original_loader": 2}
    for name, expected in counts.items():
        if type(terminal.get(name)) is not int or terminal[name] != expected:
            raise ValueError("Incomplete extraction coverage: " + name)
    stages = terminal.get("stages")
    if (not isinstance(stages, list) or not stages or
            any(not isinstance(s, dict) or s.get("status") != "COMPLETED" for s in stages)):
        raise ValueError("Extraction stages are incomplete")
    environment = terminal.get("environment", {})
    check_false_fields(environment, ("cuda_initialized", "grad_enabled"), "Extraction environment")
    if environment.get("threads") != 1 or environment.get("interop_threads") != 1:
        raise ValueError("Extraction did not use the frozen one-thread CPU path")
    admission = terminal.get("external_admission", {})
    if admission.get("actual_conditions_verified") is not True:
        raise ValueError("Extraction has no verified external resource admission")
    require_sha(admission.get("receipt_sha256"), "admission receipt")
    require_sha(terminal.get("extractor_sha256"), "feature extractor")
    require_sha(terminal.get("plan_sha256"), "feature extraction plan")
    baselines = terminal.get("baselines")
    if not isinstance(baselines, dict) or set(baselines) != set(PARENTS):
        raise ValueError("Exactly the two frozen parent bindings are required")
    sources = terminal.get("source_identity")
    if not isinstance(sources, dict) or not sources:
        raise ValueError("Actual extraction source identities are missing")
    source_pins = {name: require_sha(value.get("sha256"), "extraction source")
                   for name, value in sources.items()}
    identities = terminal.get("input_identity", {})
    if set(identities) != set(INPUT_PINS):
        raise ValueError("Extraction input partitions differ")
    if any(identities[name].get("sha256") != digest for name, digest in INPUT_PINS.items()):
        raise ValueError("Extraction did not use the declared 32/16/1 freeze")
    for parent, expected in PARENTS.items():
        binding = baselines[parent]
        if any(binding.get(name) != value for name, value in expected.items()):
            raise ValueError("Frozen parent identity differs: " + parent)
        if binding.get("base_id") != BASE_ID or binding.get("source_sha256") != source_pins:
            raise ValueError("Parent base/source identity differs")
        if binding.get("input_sha256") != INPUT_PINS:
            raise ValueError("Parent input identity differs")
        if binding.get("feature_extractor_sha256") != terminal["extractor_sha256"]:
            raise ValueError("Parent binding references another extractor")
        if binding.get("admission_receipt_sha256") != admission["receipt_sha256"]:
            raise ValueError("Parent binding references another admission")
        check_false_fields(binding, ("development_labels_read", "independent_evaluation_qualified"), parent)
        recorded = terminal.get("candidate_identity", {}).get(parent, {})
        if recorded.get("candidate_id") != expected["candidate_id"] or recorded.get("adapter", {}).get("sha256") != expected["adapter_sha256"]:
            raise ValueError("Restored adapter identity differs from parent binding")
    costs = terminal.get("cost", {})
    for field in ("process_cpu_seconds", "entry_to_terminal_wall_seconds", "process_peak_rss_bytes"):
        value = costs.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("Extraction cost receipt is incomplete")
    return source_pins


def load_sources(source_root, solver_root, margin_root):
    locations = {
        **{name: source_root / name for name in MODULE_NAMES[:3]},
        "protected_row.py": solver_root / "protected_row.py",
        "independent_checks.py": solver_root / "independent_checks.py",
        "margin_edit.py": margin_root / "margin_edit.py",
    }
    raw = {}
    for name in MODULE_NAMES:
        value = read_regular(locations[name], SOURCE_LIMIT)
        text = value.decode("utf-8")
        ast.parse(text, filename=name)
        raw[name] = value
    # Execute only the small array/binding validator; no solver or torch import.
    contract = types.ModuleType("pft_freeze_input_contract")
    contract.__file__ = str(locations["input_contract.py"])
    exec(compile(raw["input_contract.py"], contract.__file__, "exec"), contract.__dict__)
    return locations, raw, contract


def read_npz_snapshot(raw, spec):
    """Parse exactly the immutable bytes whose extraction hash was checked."""
    import numpy as np
    if len(raw) != spec["bytes"] or sha256(raw) != spec["sha256"]:
        raise ValueError("Extraction artifact byte identity differs")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 100 or len({x.filename for x in entries}) != len(entries):
            raise ValueError("Duplicate or excessive NPZ entries")
        if sum(x.file_size for x in entries) > 32 * MIB:
            raise ValueError("NPZ uncompressed array budget exceeded")
        if any(x.is_dir() or "/" in x.filename or "\\" in x.filename or
               not x.filename.endswith(".npy") for x in entries):
            raise ValueError("Unexpected NPZ entry name")
    with np.load(io.BytesIO(raw), allow_pickle=False) as values:
        arrays = {name: values[name] for name in values.files}
    declared = spec.get("arrays")
    if not isinstance(declared, dict) or set(declared) != set(arrays):
        raise ValueError("NPZ array inventory differs from the completed receipt")
    for name, array in arrays.items():
        if declared[name] != {"shape": list(array.shape), "dtype": str(array.dtype)}:
            raise ValueError("NPZ dtype/shape differs from the completed receipt: " + name)
        if array.dtype.kind == "O" or array.dtype.kind == "c" or (array.dtype.kind == "f" and not np.isfinite(array).all()):
            raise ValueError("Object, complex or nonfinite NPZ array")
    return arrays


def build_bootstrap(sources):
    """Embed six source modules only. No input, protocol or receipt bytes."""
    source_text = {name: raw.decode("utf-8") for name, raw in sources.items()}
    hashes = {name: sha256(raw) for name, raw in sources.items()}
    prefix = '''"""CPU600 scientific bootstrap: embedded code only; private inputs stay external."""
import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import sys
import tempfile
import time
import traceback
import zipfile

sys.dont_write_bytecode = True
BOOT_WALL = time.perf_counter()
BOOT_CPU = time.process_time()
'''
    body = '''

def failure(error):
    result = {
        "schema": "pft.real-checkpoint-fixed-feature-result.v2",
        "status": "FAILED", "failure_scope": "cloud bootstrap or scientific module",
        "error_type": type(error).__name__, "error": str(error)[:4096],
        "production_adopted": False, "independent_evaluation_qualified": False,
        "bootstrap_wall_seconds": time.perf_counter()-BOOT_WALL,
        "bootstrap_cpu_seconds": time.process_time()-BOOT_CPU,
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    prior = Path("RESULT.json")
    if prior.is_file() and prior.stat().st_size <= 4194304:
        try:
            old = json.loads(prior.read_bytes())
            if isinstance(old, dict) and old.get("status") == "FAILED":
                result["scientific_failure"] = old
        except Exception:
            pass
    prior.write_text(json.dumps(result, ensure_ascii=True, indent=2, allow_nan=False)+"\\n")
    # A valid empty NPZ requires only stdlib ZIP; works even if NumPy is absent.
    with zipfile.ZipFile("PROPOSALS.npz", "w", compression=zipfile.ZIP_STORED):
        pass


def interrupted(signum, frame):
    raise RuntimeError("Cloud scientific process interrupted by signal " + str(signum))


try:
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGXCPU):
        signal.signal(signum, interrupted)
    code_root = Path(tempfile.mkdtemp(prefix=".pft-source-", dir=os.getcwd()))
    for name, text in EMBEDDED_SOURCES.items():
        if Path(name).name != name or not name.endswith(".py"):
            raise ValueError("Invalid embedded module name")
        raw = text.encode("utf-8")
        if hashlib.sha256(raw).hexdigest() != EMBEDDED_SHA256[name]:
            raise ValueError("Embedded source identity differs")
        descriptor = os.open(code_root/name, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
        os.chmod(code_root/name, 0o400)
    sys.path.insert(0, str(code_root))
    runpy.run_path(str(code_root/"runner_body.py"), run_name="__main__")
    if not Path("RESULT.json").is_file() or not Path("PROPOSALS.npz").is_file():
        raise ValueError("Scientific runner did not produce its declared outputs")
    result = json.loads(Path("RESULT.json").read_bytes())
    if (result.get("status") == "FAILED" or result.get("production_adopted") is not False
            or result.get("independent_evaluation_qualified") is not False):
        raise ValueError("Scientific result has invalid completion/scope fields")
except BaseException as error:
    failure(error)
    traceback.print_exc()
    raise
'''
    raw = (prefix + "\nEMBEDDED_SOURCES = " + repr(source_text) +
           "\nEMBEDDED_SHA256 = " + repr(hashes) + body).encode("utf-8")
    if len(raw) > SOURCE_LIMIT:
        raise ValueError("Embedded cloud source exceeds 262144 bytes")
    ast.parse(raw.decode("utf-8"), filename="cloud_source.py")
    return raw


def remote_directory(value):
    if not isinstance(value, str) or not value.startswith("/") or "\x00" in value:
        raise ValueError("Remote input directory must be an absolute POSIX path")
    path = PurePosixPath(value)
    if ".." in path.parts or path == PurePosixPath("/"):
        raise ValueError("Remote input directory must be a task-specific directory")
    return path


def write_private(path, raw):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError("Output is not an owned single-link private ordinary file")


def freeze(args):
    request_id = args.request_id
    if not isinstance(request_id, str) or REQUEST_ID_PATTERN.fullmatch(request_id) is None:
        raise ValueError("Request ID violates the existing runtime SAFE_ID schema")
    extraction = absolute_path(args.extraction, directory=True)
    source_root = absolute_path(args.sources, directory=True)
    solver_root = absolute_path(args.solver_sources, directory=True)
    margin_root = absolute_path(args.margin_sources, directory=True)
    output = absolute_path(args.output, must_exist=False)
    if output.exists():
        raise ValueError("Output directory already exists; this freezer never overwrites")
    remote = remote_directory(args.remote_input_directory)
    locations, source_raw, contract = load_sources(source_root, solver_root, margin_root)
    terminal_raw = read_regular(extraction / "terminal.private.json", TERMINAL_LIMIT)
    terminal = strict_json(terminal_raw)
    source_pins = validate_terminal(terminal)
    specs = terminal.get("artifacts")
    if not isinstance(specs, list) or len(specs) != 3:
        raise ValueError("Exactly three completed extraction NPZ artifacts are required")
    if any(not isinstance(spec, dict) for spec in specs):
        raise ValueError("Invalid extraction artifact inventory")
    spec_by_name = {spec.get("name"): spec for spec in specs}
    if set(spec_by_name) != set(ARTIFACT_NAMES):
        raise ValueError("Extraction artifact names differ")
    artifacts, arrays, identities = {}, {}, {}
    for name in ARTIFACT_NAMES:
        spec = spec_by_name[name]
        if type(spec.get("bytes")) is not int or not 0 < spec["bytes"] <= INPUT_FILE_LIMIT:
            raise ValueError("Extraction artifact exceeds the private per-file limit")
        require_sha(spec.get("sha256"), "extraction artifact")
        raw = read_regular(extraction / name, INPUT_FILE_LIMIT)
        arrays[name] = read_npz_snapshot(raw, spec)
        artifacts[name] = raw
        identities[name] = {"bytes": len(raw), "sha256": sha256(raw)}
    module_hashes = {name: sha256(raw) for name, raw in source_raw.items()}
    protocol = {
        "schema": "pft.real-checkpoint-fixed-feature.v2",
        "margin": .01, "numerical_atol": 1e-5,
        "independent_evaluation_qualified": False,
        "partition_counts": {"training": 32, "protection": 16, "development": 1},
        "qualified_independent_holdout_count": 0,
        "development_scope": "historical exposed input; not independent or prospective evaluation",
        "base_id": BASE_ID, "input_sha256": dict(INPUT_PINS),
        "source_sha256": source_pins,
        "source_files_sha256": module_hashes,
        "feature_extractor_sha256": terminal["extractor_sha256"],
        "admission_receipt_sha256": terminal["external_admission"]["receipt_sha256"],
        "feature_extraction_identity": sha256(terminal_raw),
        "feature_extraction_status": terminal["status"],
        "feature_extraction_counts": {"model_loads": 2, "full_forwards": 98},
        "feature_extraction_cost": terminal["cost"],
        "artifacts": identities,
        "parents": {parent: {**expected, "binding_sha256": sha256(canonical(terminal["baselines"][parent]))}
                    for parent, expected in PARENTS.items()},
    }
    heads = arrays["head_weights.private.npz"]
    contract.validate_heads(heads)
    if contract.binding(heads["binding_json"]) != terminal["baselines"]:
        raise ValueError("Shared head binding differs from completed terminal baselines")
    for parent in PARENTS:
        data = arrays[parent + ".features.private.npz"]
        observed = contract.validate_parent(parent, data, heads, protocol)
        if observed != terminal["baselines"][parent]:
            raise ValueError("Feature binding differs from the completed terminal baseline")
    protocol_raw = canonical(protocol) + b"\n"
    artifacts["experiment_protocol.json"] = protocol_raw
    if len(artifacts) != 4 or any(len(raw) > INPUT_FILE_LIMIT for raw in artifacts.values()):
        raise ValueError("Private input file count or per-file budget differs")
    total = sum(map(len, artifacts.values()))
    if total > INPUT_TOTAL_LIMIT:
        raise ValueError("Four private inputs exceed 8388608 bytes")
    if re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", LICENSE) is None:
        raise ValueError("License label violates the private manifest contract")
    files = [{"name": name, "path": str(remote / name), "bytes": len(raw), "sha256": sha256(raw)}
             for name, raw in artifacts.items()]
    if any(FILE_PATTERN.fullmatch(item["name"]) is None for item in files):
        raise ValueError("Private input filename violates the runtime contract")
    private_manifest = {"schema": "hepta-private-input-manifest-v1", "owning_task": request_id,
                        "is_private": True, "license_name": LICENSE,
                        "total_bytes": total, "files": files}
    manifest_raw = canonical(private_manifest) + b"\n"
    if len(manifest_raw) > MANIFEST_LIMIT:
        raise ValueError("Private input manifest exceeds 131072 bytes")
    transport = io.BytesIO()
    with zipfile.ZipFile(transport, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, raw in artifacts.items():
            archive.writestr(name, raw)
        archive.writestr("manifest.json", manifest_raw)
    transport_size = transport.tell()
    if transport_size > TRANSPORT_LIMIT:
        raise ValueError("Equivalent ZIP_STORED transport exceeds 9437184 bytes")
    bootstrap = build_bootstrap(source_raw)
    # Freeze cannot silently race edits to the six scientific source modules.
    if any(read_regular(locations[name], SOURCE_LIMIT) != raw for name, raw in source_raw.items()):
        raise ValueError("Scientific source changed during freeze; create a new freeze after edits finish")
    if read_regular(extraction / "terminal.private.json", TERMINAL_LIMIT) != terminal_raw:
        raise ValueError("Extraction terminal changed during freeze")
    source_manifest = {
        "schema": "pft.cloud-source-code-manifest.v1",
        "cloud_source": {"name": "cloud_source.py", "bytes": len(bootstrap), "sha256": sha256(bootstrap)},
        "modules": {name: {"bytes": len(raw), "sha256": sha256(raw)} for name, raw in source_raw.items()},
        "private_input_bytes_embedded": False, "model_weights_embedded": False,
        "builder_sha256": sha256(Path(__file__).read_bytes()),
        "execution_performed": False,
    }
    output.mkdir(mode=0o700)
    private_root = output / "private_inputs"
    private_root.mkdir(mode=0o700)
    for name, raw in artifacts.items():
        write_private(private_root / name, raw)
    write_private(output / "private-input-manifest.json", manifest_raw)
    write_private(output / "cloud_source.py", bootstrap)
    write_private(output / "SOURCE_MANIFEST.json", canonical(source_manifest) + b"\n")
    summary = {
        "schema": "pft.private-cloud-run-freeze.v1", "status": "FROZEN_INPUTS_NOT_EXECUTED",
        "request_id": request_id,
        "execution_performed": False, "cloud_started": False,
        "production_adopted": False, "independent_evaluation_qualified": False,
        "source": source_manifest["cloud_source"],
        "protocol_sha256": sha256(protocol_raw), "feature_extraction_identity": sha256(terminal_raw),
        "private_manifest_sha256": sha256(manifest_raw),
        "input_file_count": 4, "input_total_bytes": total,
        "input_largest_file_bytes": max(map(len, artifacts.values())),
        "equivalent_stored_transport_bytes": transport_size,
        "transport_size_scope": "four exact input files plus this manifest using ZIP_STORED; runtime creates actual transport",
        "remote_input_directory": str(remote), "private_manifest": private_manifest,
        "license_scope": "user-authorized private data and derived adapter/features; Apache-2.0 licensed base material",
        "remote_staging_requirements": {"owner": "configured execution account", "file_mode": "0600",
            "directory_mode": "0700", "single_link_regular_files": True, "symlink_paths_forbidden": True,
            "runtime_revalidation_required": True},
        "artifacts_to_collect": ["RESULT.json", "PROPOSALS.npz"],
        "automatic_runtime_attestations": ["hepta-input-attestation.json", "hepta-process-resources.json"],
    }
    write_private(output / "FREEZE_PRIVATE_SUMMARY.json", canonical(summary) + b"\n")
    return {key: summary[key] for key in ("status", "request_id", "execution_performed", "cloud_started",
            "input_file_count", "input_total_bytes", "input_largest_file_bytes",
            "equivalent_stored_transport_bytes", "protocol_sha256", "private_manifest_sha256")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request-id", required=True, help="Exact runtime request ID; also binds private manifest owning_task")
    parser.add_argument("--extraction", required=True, help="Completed extraction directory")
    parser.add_argument("--sources", required=True, help="Directory containing runner_body/input_contract/row_obstruction")
    parser.add_argument("--solver-sources", required=True, help="Directory containing protected_row/independent_checks")
    parser.add_argument("--margin-sources", required=True, help="Directory containing margin_edit")
    parser.add_argument("--output", required=True, help="New task-owned local staging directory")
    parser.add_argument("--remote-input-directory", required=True, help="Absolute remote directory to receive the four private inputs")
    args = parser.parse_args()
    result = freeze(args)
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
