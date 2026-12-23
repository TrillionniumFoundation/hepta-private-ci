"""One private CPU600 invocation: two DAG checks and paired state measurement.

SOURCE TEMPLATE ONLY. Final build must bind payload, input descriptors and the
reviewed runtime adapter. No installed provider or scientific source is changed.
"""
import base64
import contextlib
import hashlib
import importlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import traceback
import zipfile
import zlib

PAYLOAD_B64 = "__PAYLOAD_B64__"
PAYLOAD_SHA256 = "__PAYLOAD_SHA256__"
ROOT = Path.cwd()
OUT = ROOT / "combined_results"
STAGE = ROOT / "combined_sources"
PROVENANCE = OUT / "provenance"
STAGE_NAMES = ("dag_checks", "paired_measurement")
MAX_FILE = 4 << 20
MAX_SOURCE = 512 << 10
MAX_FILES = 1024
DEADLINE_SECONDS = 576
EXPECTED_PACKAGES = {"numpy": "2.4.6", "scipy": "1.16.3",
                     "mpmath": "1.3.0", "torch": "2.14.1+cpu"}
ARCHIVE_PARTS = {
    "dag_checks": ("dag_checks_results.zip",),
    "paired_measurement": tuple("paired_measurement_results.part%02d" % i for i in range(1, 8)),
    "provenance": ("combined_provenance.part01", "combined_provenance.part02"),
}
DECLARED = tuple(name for group in ARCHIVE_PARTS.values() for name in group) + (
    "dag_checks_status.json", "paired_measurement_status.json", "combined_execution_status.json")
STARTED = None

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def unique_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    def bad(value):
        raise ValueError("Non-finite JSON token: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def stamp(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)

def read(path, cap=MAX_FILE):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("File symlink")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
        raise ValueError("Bounded regular single-link file required")
    raw = path.read_bytes()
    if stamp(before) != stamp(path.lstat()) or len(raw) != before.st_size:
        raise ValueError("File identity changed during read")
    return raw

def create(path, raw):
    if len(raw) > MAX_FILE:
        raise ValueError("A complete single file exceeds the private FSIZE contract")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with path.open("xb") as stream:
        os.chmod(stream.fileno(), 0o600)
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if read(path) != raw:
        raise ValueError("Create/readback differs")

def record(path, value):
    create(path, encoded(value))

def relative(name):
    if not isinstance(name, str):
        raise ValueError("Source path must be a string")
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts or str(path) != name:
        raise ValueError("Canonical relative source member required")
    return path

def remaining():
    return DEADLINE_SECONDS - (time.monotonic() - STARTED)

def ensure_time():
    if remaining() <= 0:
        raise TimeoutError("Cooperative elapsed-time boundary reached")

def error_record(exc):
    return {"type": type(exc).__name__, "message": str(exc)}

def snapshot(paths, expected, label):
    observed, errors = {}, []
    for name, path in sorted(paths.items()):
        try:
            raw = read(path)
            observed[name] = identity(raw)
            create(PROVENANCE / label / relative(name), raw)
        except BaseException as exc:
            errors.append({"name": name, **error_record(exc),
                           "traceback": traceback.format_exc()})
    result = {"expected": expected, "observed": observed,
              "equal": not errors and observed == expected, "errors": errors}
    record(PROVENANCE / (label + ".json"), result)
    return result

def environment():
    result = {"python": sys.version, "python_version": ".".join(map(str, sys.version_info[:3])),
              "executable": sys.executable, "packages": {}}
    for name in EXPECTED_PACKAGES:
        module = importlib.import_module(name)
        result["packages"][name] = {
            "metadata": importlib.metadata.version(name),
            "actual": str(module.__version__), "module_file": str(module.__file__),
            **identity(read(Path(module.__file__), cap=MAX_FILE))}
    import torch
    result["torch_threads"] = torch.get_num_threads()
    result["torch_interop_threads"] = torch.get_num_interop_threads()
    return result

def environment_valid(value):
    return (value["python_version"] == "3.13.18"
            and value["torch_threads"] == value["torch_interop_threads"] == 1
            and all(value["packages"][name]["metadata"] == expected
                    and value["packages"][name]["actual"] == expected
                    for name, expected in EXPECTED_PACKAGES.items()))

def unpack_payload():
    packed = base64.b64decode(PAYLOAD_B64, validate=True)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(packed, MAX_SOURCE + 1)
    if (len(raw) > MAX_SOURCE or not decoder.eof or decoder.unused_data
            or decoder.unconsumed_tail or identity(raw)["sha256"] != PAYLOAD_SHA256):
        raise ValueError("Bounded exact source payload differs")
    payload = unique_json(raw)
    if payload.get("schema") != "combined-dag-paired-source-payload-v1":
        raise ValueError("Wrong combined source payload")
    files, config = payload["files"], payload["configuration"]
    if not isinstance(files, list) or not 1 <= len(files) <= 96:
        raise ValueError("Source closure count")
    expected, paths = {}, {}
    for item in files:
        name = item["name"]
        if name in expected or name == "ENTRY.py":
            raise ValueError("Duplicate/reserved source member")
        path = STAGE / relative(name)
        raw = item["text"].encode()
        want = {"bytes": item["bytes"], "sha256": item["sha256"]}
        if identity(raw) != want:
            raise ValueError("Embedded source identity differs")
        create(path, raw)
        expected[name], paths[name] = want, path
    entry = Path(__file__).resolve()
    paths["ENTRY.py"], expected["ENTRY.py"] = entry, identity(read(entry))
    if config.get("schema") != "combined-dag-paired-configuration-v1":
        raise ValueError("Wrong combined configuration")
    if set(config["stages"]) != set(STAGE_NAMES):
        raise ValueError("Exactly the two prospective stages are required")
    record(PROVENANCE / "CONFIGURATION.json", config)
    return config, paths, expected

def private_inputs(config):
    root = Path(os.environ.get("HEPTA_PRIVATE_INPUT_ROOT", ""))
    attestation = Path(os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION", ""))
    if not root.is_absolute() or root.is_symlink():
        raise ValueError("Installed private input root is required")
    if any(parent.is_symlink() for parent in root.parents):
        raise ValueError("Private input parent symlink")
    if attestation != ROOT / "hepta-input-attestation.json":
        raise ValueError("Installed native input attestation path differs")
    raw = read(attestation, cap=65536)
    proof = unique_json(raw)
    binding = proof["router_binding"]
    if (proof["schema"] != "hepta-colab-private-input-attestation-cpu600-v1"
            or proof["manifest_sha256"] != config["private_manifest"]["sha256"]
            or binding["task_id"] != config["request_id"]
            or set(binding) != {"task_id", "intent_sha256", "account_identity_sha256"}
            or any(not re.fullmatch(r"[a-f0-9]{64}", binding[k])
                   for k in ("intent_sha256", "account_identity_sha256"))
            or proof["all_file_bytes_verified_before_child"] is not True
            or proof["all_file_bytes_unchanged_after_child"] is not None
            or proof["input_root"] != str(root)):
        raise ValueError("Native private input admission differs")
    if any(set(row) != {"name", "bytes", "sha256"} for row in proof["files"]):
        raise ValueError("Native input descriptor fields")
    descriptors = {row["name"]: {"bytes": row["bytes"], "sha256": row["sha256"]}
                   for row in proof["files"]}
    if len(descriptors) != len(proof["files"]) or descriptors != config["inputs"]:
        raise ValueError("Exact private input declarations differ")
    if (not 1 <= len(descriptors) <= 16
            or any(type(v["bytes"]) is not int or not 0 < v["bytes"] <= MAX_FILE
                   for v in descriptors.values())
            or type(proof["total_bytes"]) is not int
            or sum(v["bytes"] for v in descriptors.values()) != proof["total_bytes"]
            or proof["total_bytes"] > 8 << 20):
        raise ValueError("Installed private input bounds")
    if set(p.name for p in root.iterdir()) != set(descriptors):
        raise ValueError("Private input namespace differs")
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}", n) for n in descriptors):
        raise ValueError("Private input filename")
    create(PROVENANCE / "NATIVE_INPUT_ATTESTATION_BEFORE.original.json", raw)
    return {name: root / name for name in descriptors}, descriptors

def import_modules(config):
    names = [row["name"] for row in config["modules"]]
    if len(set(names)) != len(names) or any(name in sys.modules for name in names):
        raise ValueError("Module names are duplicate/already loaded")
    roots = [STAGE / relative(name) for name in config["import_roots"]]
    if any(not root.is_dir() or root.is_symlink() for root in roots):
        raise ValueError("Frozen import root")
    sys.path[:0] = [str(root) for root in roots]
    modules = {}
    for row in config["modules"]:
        name, path = row["name"], STAGE / relative(row["path"])
        module = importlib.import_module(name)
        if Path(module.__file__).resolve() != path:
            raise ValueError("Candidate import origin differs: " + name)
        modules[name] = module
    return modules

class PartsWriter:
    """Non-seeking complete ZIP stream; every declared part is at most 4 MiB."""
    def __init__(self, paths):
        self.paths, self.index, self.total, self.stream = paths, 0, 0, None
    def tell(self):
        return self.total
    def seek(self, *_):
        raise io.UnsupportedOperation("Non-seeking ZIP stream")
    def flush(self):
        if self.stream is not None:
            self.stream.flush()
            os.fsync(self.stream.fileno())
    def close_part(self):
        self.flush()
        if self.stream is not None:
            self.stream.close()
            self.stream = None
    def write(self, value):
        if self.total + len(value) > len(self.paths)*MAX_FILE:
            raise ValueError("Full ZIP exceeds fixed declared part capacity")
        view = memoryview(value)
        for_start = len(view)
        while view:
            if self.stream is None:
                self.stream = self.paths[self.index].open("xb")
                os.chmod(self.stream.fileno(), 0o600)
            n = min(len(view), MAX_FILE-self.total % MAX_FILE)
            if self.stream.write(view[:n]) != n:
                raise OSError("Short complete ZIP-part write")
            self.total += n
            view = view[n:]
            if self.total % MAX_FILE == 0:
                self.close_part()
                self.index += 1
        return for_start
    def finish(self):
        self.close_part()
        for path in self.paths:
            if not path.exists():
                create(path, b"")

def archive(directory, destinations, raw_cap, file_cap):
    files = {}
    def onerror(exc):
        raise exc
    for base, dirs, names in os.walk(directory, followlinks=False, onerror=onerror):
        if any((Path(base) / name).is_symlink() for name in dirs):
            raise ValueError("Output directory symlink")
        for name in names:
            path = Path(base) / name
            files[path.relative_to(directory).as_posix()] = identity(read(path))
    if len(files)+1 > file_cap or sum(row["bytes"] for row in files.values()) > raw_cap:
        raise ValueError("Complete namespace exceeds prospective raw/count bound")
    record(directory / "FILE_MANIFEST.json",
           {"schema": "combined-complete-original-files-v1", "files": files})
    files["FILE_MANIFEST.json"] = identity(read(directory / "FILE_MANIFEST.json"))
    if sum(row["bytes"] for row in files.values()) > raw_cap:
        raise ValueError("Complete raw namespace including manifest exceeds its bound")
    stream = PartsWriter(destinations)
    try:
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
            for name in sorted(files):
                bundle.write(directory / name, name)
        stream.finish()
    finally:
        stream.close_part()
    part_words = [read(path) for path in destinations]
    raw = b"".join(part_words)
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        if (len(bundle.namelist()) != len(files) or set(bundle.namelist()) != set(files)
                or bundle.testzip() is not None):
            raise ValueError("Complete ZIP namespace/CRC differs")
        for name, want in files.items():
            if identity(bundle.read(name)) != want:
                raise ValueError("Complete ZIP member identity differs")
    return {"archive": identity(raw), "members": len(files),
            "parts": [{"name": p.name, **identity(b)} for p, b in zip(destinations, part_words)],
            "raw_bytes": sum(row["bytes"] for row in files.values())}

def run_stage(name, contract, adapter, modules, input_paths):
    directory = OUT / name
    result, problem, emitted, emitted_bytes = None, None, [], 0
    started = time.monotonic()
    with (directory / "stdout.original.txt").open("x") as out, \
         (directory / "stderr.original.txt").open("x") as err:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                ensure_time()
                def emit(key, value):
                    nonlocal emitted_bytes
                    ensure_time()
                    expected = contract["emit_names"]
                    if len(emitted) >= len(expected) or key != expected[len(emitted)]:
                        raise ValueError("Unexpected/duplicate emitted record")
                    filename = key if contract["names_include_json_suffix"] else key+".json"
                    path = relative(filename)
                    if path.suffix != ".json" or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", p) for p in path.parts):
                        raise ValueError("Unsafe record name")
                    raw = encoded(value)
                    if len(raw) > contract["record_byte_cap"] or emitted_bytes+len(raw) > contract["record_total_cap"]:
                        raise ValueError("Complete logical-record preservation bound exceeded")
                    create(directory / "records" / path, raw)
                    emitted.append(key)
                    emitted_bytes += len(raw)
                if name == "dag_checks":
                    runtime = adapter.make_runtime(STAGE, "dag-checks", None)
                    result = modules[contract["module"]].run_checks(runtime["carry_engine"], emit)
                else:
                    runtime = adapter.make_runtime(STAGE, "paired-measurement", input_paths)
                    result = modules[contract["module"]].run_measurement(
                        runtime["bundle"], runtime["neural_module"], runtime["vector_engine"],
                        runtime["carry_engine"], emit)
                record(directory / "RETURN_VALUE.json", result)
                if emitted != contract["emit_names"]:
                    raise ValueError("Incomplete prospective record sequence")
                if not isinstance(result, dict) or any(
                        key not in result or type(result[key]) is not type(wanted) or result[key] != wanted
                        for key, wanted in contract["required_result"].items()):
                    raise ValueError("Stage return contract differs")
            except BaseException as exc:
                problem = error_record(exc)
                trace = traceback.format_exc()
                create(directory / "EXCEPTION.original.txt", trace.encode())
                print(trace, file=sys.stderr, end="")
            finally:
                out.flush(); err.flush()
                os.fsync(out.fileno()); os.fsync(err.fileno())
    terminal = {"schema": "combined-independent-stage-terminal-v1", "stage": name,
                "executed": True, "passed": problem is None, "error": problem,
                "emitted": emitted, "emitted_bytes": emitted_bytes, "expected_records": contract["emit_names"],
                "return_value_retained": (directory / "RETURN_VALUE.json").exists(),
                "wall_seconds": time.monotonic() - started,
                "scope": contract["scope"], "old_suites_called": False,
                "optimizer_called": False}
    record(directory / "TERMINAL.json", terminal)
    return terminal

def main():
    global STARTED
    os.umask(0o077)
    if any(path.exists() for path in (OUT, STAGE, *(ROOT / x for x in DECLARED))):
        raise FileExistsError("Create-only combined output already exists")
    OUT.mkdir(mode=0o700); STAGE.mkdir(mode=0o700); PROVENANCE.mkdir(mode=0o700)
    for name in STAGE_NAMES:
        (OUT / name).mkdir(mode=0o700)
    STARTED = time.monotonic()
    sys.dont_write_bytecode = True
    os.environ.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    config, sources, source_expected = None, {}, {}
    inputs, input_expected, env_before = {}, {}, None
    terminals, packages, errors, attempted = {}, {}, [], set()
    integrity, packaging_complete = False, False
    record(PROVENANCE / "LAUNCH_INTENT.json",
           {"schema": "combined-launch-intent-v1", "payload_sha256": PAYLOAD_SHA256,
            "stages": list(STAGE_NAMES), "retries": 0})
    try:
        config, sources, source_expected = unpack_payload()
        inputs, input_expected = private_inputs(config)
        source_before = snapshot(sources, source_expected, "source_before")
        input_before = snapshot(inputs, input_expected, "input_before")
        if not source_before["equal"] or not input_before["equal"]:
            raise ValueError("Source/input before identity differs")
        import torch
        torch.set_num_threads(1); torch.set_num_interop_threads(1)
        env_before = environment()
        record(PROVENANCE / "ENVIRONMENT_BEFORE.json", env_before)
        if not environment_valid(env_before):
            raise ValueError("Existing admitted environment differs")
        modules = import_modules(config)
        adapter = modules[config["runtime_adapter_module"]]
        integrity = True
        for name in STAGE_NAMES:
            if not integrity:
                break
            attempted.add(name)
            terminals[name] = run_stage(name, config["stages"][name], adapter, modules, inputs)
            s = snapshot(sources, source_expected, "source_after_" + name)
            i = snapshot(inputs, input_expected, "input_after_" + name)
            integrity = s["equal"] and i["equal"]
            if not integrity:
                errors.append({"stage": name, "type": "IdentityFailure",
                               "message": "Complete source/input after snapshot differs"})
    except BaseException as exc:
        integrity = False
        errors.append(error_record(exc))
        trace = traceback.format_exc()
        create(PROVENANCE / "GLOBAL_EXCEPTION.original.txt", trace.encode())
        print(trace, file=sys.stderr, end="")
        integrity = False
    finally:
        try:
            s = snapshot(sources, source_expected, "source_final")
            i = snapshot(inputs, input_expected, "input_final")
            integrity = integrity and bool(sources) and bool(inputs) and s["equal"] and i["equal"]
            if env_before is not None:
                env_after = environment()
                record(PROVENANCE / "ENVIRONMENT_AFTER.json", env_after)
                integrity = integrity and environment_valid(env_after) and env_after == env_before
            for name in STAGE_NAMES:
                if name not in terminals:
                    terminals[name] = {"schema": "combined-independent-stage-terminal-v1",
                        "stage": name, "executed": name in attempted, "passed": False,
                        "error": {"type": "IncompleteStageControl" if name in attempted else "NotStarted",
                                  "message": "Prior exception; preserve all existing prefix files"},
                        "emitted": None if name in attempted else [], "old_suites_called": False,
                        "optimizer_called": False}
                    record(OUT / name / "TERMINAL.json", terminals[name])
                packages[name] = archive(OUT / name, tuple(ROOT / p for p in ARCHIVE_PARTS[name]),
                                         raw_cap=(3 if name == "dag_checks" else 24) << 20, file_cap=256)
                status = {"schema": "combined-stage-artifact-status-v1", "stage": name,
                          "passed": terminals[name]["passed"], "executed": terminals[name]["executed"],
                          "complete_archive": True, "payload_sha256": PAYLOAD_SHA256,
                          "terminal": identity(read(OUT / name / "TERMINAL.json")),
                          **packages[name]}
                record(ROOT / (name + "_status.json"), status)
                record(PROVENANCE / (name + "_status.json"), status)
            packages["provenance"] = archive(PROVENANCE, tuple(ROOT / p for p in ARCHIVE_PARTS["provenance"]),
                                              raw_cap=6 << 20, file_cap=MAX_FILES)
            packaging_complete = True
        except BaseException as exc:
            errors.append(error_record(exc))
            integrity = False
            print(traceback.format_exc(), file=sys.stderr, end="")
    passed = (integrity and packaging_complete and not errors
              and all(row["passed"] for row in terminals.values())
              and set(terminals) == set(STAGE_NAMES))
    status = {"schema": "combined-dag-paired-execution-v1", "passed": passed,
              "hold_runtime": not (integrity and packaging_complete),
              "complete_archives": packaging_complete, "source_and_inputs_unchanged": integrity,
              "payload_sha256": PAYLOAD_SHA256, "packages": packages, "errors": errors,
              "stages": terminals, "total_wall_seconds": time.monotonic() - STARTED,
              "wall_scope": "staging/imports/two stages/snapshots/complete archives",
              "native_exit_and_two_attestations_require_external_collection": True,
              "old_six_three_sixteen_suites_called": False, "optimizer_called": False}
    record(ROOT / "combined_execution_status.json", status)
    actual = {name: identity(read(ROOT / name)) for name in DECLARED if (ROOT / name).exists()}
    if set(actual) != set(DECLARED) or sum(row["bytes"] for row in actual.values()) > 96 << 20:
        raise ValueError("Declared complete artifacts missing/oversize; retain runtime")
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({"passed": passed, "hold_runtime": status["hold_runtime"],
                      "stage_states": {k: {"executed": v["executed"], "passed": v["passed"]}
                                       for k, v in terminals.items()},
                      "artifacts": actual}, sort_keys=True))
    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())
