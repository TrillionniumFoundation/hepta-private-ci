"""Fixed synthetic preflight, then a read-only scan of saved U4/scalar bytes."""
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback
import types
import zipfile
import zlib

TASK = "wsp3b67-colab-e6-bias-threshold-v1"
SOURCE_ZIP = {"bytes": 20536, "sha256": "19d6a2a36e07230167e7654648c243dc6e56dcd7753aaa4d3b112fe3351d0bdc"}
SOURCE_MANIFEST = {"bytes": 1379, "sha256": "bd0be3d0ede7518b26c54d2342c85870299187c7fdbae8d002d40c141899b36d"}
DATA_ZIP = {"bytes": 1259806, "sha256": "b120e4d1023dcdb0491b9be4e668d97bd2b05e0a1ded5845e0528ec74a3fec5c"}
DATA_MANIFEST = {"bytes": 36797, "sha256": "c38b4c401f63b24cd6e6c523956ca7f1780ba9445875b6f7f2cf6af6da0373fa"}
MODULES = ("rn64_reference", "threshold", "rank_lock", "test_tiny", "test_rank_lock", "data_scan")
WORLDS = tuple(f"{i:04d}" for i in range(128))
EXPECTED_DATA = {"U4.f64le", "PARENT4.f64le", "B2_PARENT.f64le"}
EXPECTED_DATA |= {f"{folder}/{world}.jsonl.gz" for folder in ("u4_rows", "scalar") for world in WORLDS}
CAP = 4 << 20


def need(value, text):
    if not value:
        raise ValueError(text)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def exact_json(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    raise TypeError(type(value).__name__)


def wire(value, compact=False):
    return (json.dumps(value, default=exact_json, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       **({"separators": (",", ":")} if compact else {"indent": 2})) + "\n").encode("ascii")


def document(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    def bad(_):
        raise ValueError("NONFINITE_JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def version(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)


def read(path, cap, expected=None, old_version=None):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "BOUND_REGULAR_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1 and 0 <= first.st_size <= cap,
             "REGULAR_SINGLE_LINK_CAP")
        parts, left = [], first.st_size
        while left:
            chunk = os.read(fd, min(left, 65536))
            need(bool(chunk), "SHORT_READ")
            parts.append(chunk)
            left -= len(chunk)
        need(os.read(fd, 1) == b"", "FILE_GREW")
        last = os.fstat(fd)
    finally:
        os.close(fd)
    raw = b"".join(parts)
    need(version(first) == version(last) == version(path.lstat()), "FILE_CHANGED_DURING_READ")
    need(old_version is None or old_version == version(first), "FILE_VERSION_CHANGED")
    need(expected is None or pin(raw) == expected, "FILE_CONTENT_IDENTITY")
    return raw, version(first)


def put(path, raw):
    need(len(raw) <= CAP, "ARTIFACT_FILE_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    read(path, CAP, pin(raw))
    return pin(raw)


def safe_zip(raw, manifest_name, manifest_pin, expected_names, total_bytes):
    need(len(raw) <= CAP, "ZIP_FILE_CAP")
    with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
        infos = archive.infolist()
        need(len(infos) == len(expected_names) + 1
             and {i.filename for i in infos} == set(expected_names) | {manifest_name}, "ZIP_EXACT_NAMESPACE")
        need(sum(i.file_size for i in infos) <= 8 << 20, "ZIP_EXPANDED_TOTAL_CAP")
        for item in infos:
            p = PurePosixPath(item.filename)
            need(str(p) == item.filename and not p.is_absolute() and ".." not in p.parts
                 and not item.is_dir() and not item.flag_bits & 1 and 0 <= item.file_size <= CAP
                 and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG), "SAFE_ZIP_MEMBER")
        manifest_raw = archive.read(manifest_name)
        need(pin(manifest_raw) == manifest_pin, "ZIP_MANIFEST_PIN")
        manifest = document(manifest_raw)
        need(set(manifest["files"]) == set(expected_names), "MANIFEST_COMPLETE_FILE_SET")
        payloads = {}
        for name in sorted(expected_names):
            raw = archive.read(name)
            need(pin(raw) == manifest["files"][name], "ZIP_MEMBER_CRC_AND_SHA")
            payloads[name] = raw
        need(sum(map(len, payloads.values())) == total_bytes, "ZIP_PAYLOAD_TOTAL")
        return manifest, payloads


def no_models():
    forbidden = ("numpy", "torch", "scipy", "hepta", "tensorflow", "transformers")
    need(not any(n == p or n.startswith(p + ".") for n in sys.modules for p in forbidden), "NO_MODEL_IMPORTS")


def limit(kind, soft, hard):
    old_soft, old_hard = resource.getrlimit(kind)
    cap = lambda old, new: new if old == resource.RLIM_INFINITY else min(old, new)
    new_hard = cap(old_hard, hard)
    resource.setrlimit(kind, (min(cap(old_soft, soft), new_hard), new_hard))


def main():
    started, cpu_started = time.monotonic(), time.process_time()
    os.umask(0o077)
    limit(resource.RLIMIT_CPU, 30, 35)
    limit(resource.RLIMIT_AS, 512 << 20, 512 << 20)
    limit(resource.RLIMIT_FSIZE, CAP, CAP)
    def expire(*_):
        raise TimeoutError("THRESHOLD_SCAN_ALARM_50_SECONDS")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(50)
    work = Path.cwd().resolve(strict=True)
    tracked, artifacts, environment = {}, {}, {}
    counts, phase_costs = Counter(), {}
    tiny_inverse = tiny_rank = data_summary = None
    result = {"schema": "hepta.e6.saved-threshold-colab.result.v1", "task_id": TASK, "passed": False,
              "scope": "Saved 1386-row, 128-world two-RN stopping-threshold analysis",
              "new_worlds": 0, "new_graphs_or_PMFs": 0, "model_calls": 0,
              "Core_calls": 0, "native_calls": 0, "TEST_queries": 0, "parameter_writes": 0,
              "quality_evaluated": False, "adoption_authorized": False,
              "partial_internal_RN_work_on_failure_may_be_unaccounted": True,
              "threshold_counter_scope": "Completed states exact on success; lower bounds on failure. Parent attempts/returns counted individually."}
    try:
        need(sys.implementation.name == "cpython" and sys.version_info >= (3, 11)
             and sys.flags.optimize == 0, "CPYTHON_STDLIB_NO_OPTIMIZATION")
        no_models()
        inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        need(inputs.is_absolute() and inputs.resolve(strict=True) == inputs, "BOUND_PRIVATE_INPUT_ROOT")
        need({p.name for p in inputs.iterdir()} == {"SOURCE_PAYLOAD.zip", "THRESHOLD_INPUTS_Q1.private.zip"},
             "EXACT_TWO_INPUT_FILES")
        def checked(path, maximum, expected=None):
            path = Path(path)
            need(str(path) not in tracked, "ONE_BEFORE_READ_PER_FILE")
            raw, old = read(path, maximum, expected)
            tracked[str(path)] = {"identity": pin(raw), "version": old, "cap": maximum}
            return raw
        resource_path = work / "hepta-process-resources.json"
        resource_raw = checked(resource_path, 65536)
        router = document(resource_raw)
        own_path = Path(__file__).absolute()
        own_raw = checked(own_path, 262144)
        need(pin(own_raw)["sha256"] == router["code_sha256"], "ROUTER_ACTUAL_SOURCE_PIN")
        expected_profile = {"address_space_bytes": 17179869184, "affinity_count": 1,
            "aggregate_memory_or_CPU_quota_claimed": False, "cgroup_enforced": False, "core_bytes": 0,
            "cpu_hard_seconds": 560, "cpu_soft_seconds": 550, "file_bytes": CAP,
            "name": "private-cpu-process-600-as16g-v1", "nice": 15, "nofile": 64,
            "scope": "scientific-child-process", "wall_seconds": 600}
        need(router["schema"] == "hepta-colab-private-process-resource-cpu600-v1"
             and router["profile"] == expected_profile and router["cgroup_enforced"] is False,
             "EXACT_PRIVATE_CPU600_PROFILE")
        need(len(os.sched_getaffinity(0)) == 1, "ONE_ACTUAL_CPU")
        environment = {"schema": "hepta.e6.threshold-colab.environment.v1", "python": sys.version,
            "python_executable": sys.executable, "implementation": sys.implementation.name,
            "actual_source": pin(own_raw), "resource_attestation": pin(resource_raw), "resource_record": router,
            "rlimits_actual": {n: list(resource.getrlimit(getattr(resource, n)))
                               for n in ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")},
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "zlib_compile_version": zlib.ZLIB_VERSION, "zlib_runtime_version": zlib.ZLIB_RUNTIME_VERSION,
            "observed_direct_dependencies": {}, "full_interpreter_closure_attested": False}
        executable = Path(sys.executable).resolve(strict=True)
        environment["executable_identity"] = pin(checked(executable, 128 << 20))
        for module in (gzip, hashlib, io, json, resource, stat, time, zipfile, zlib):
            location = getattr(module, "__file__", None)
            if location:
                location = Path(location).resolve(strict=True)
                if str(location) not in tracked:
                    checked(location, CAP)
                environment["observed_direct_dependencies"][module.__name__] = tracked[str(location)]["identity"]
            else:
                environment["observed_direct_dependencies"][module.__name__] = {"builtin": True}
        source_raw = checked(inputs / "SOURCE_PAYLOAD.zip", CAP, SOURCE_ZIP)
        source_manifest, source = safe_zip(source_raw, "SOURCE_MANIFEST.json", SOURCE_MANIFEST,
                                          {n + ".py" for n in MODULES}, 60446)
        need(source_manifest["schema"] == "hepta.e6.threshold-colab.source-bundle.v1", "SOURCE_BUNDLE_SCHEMA")
        source_dir = work / "fixed_source"
        source_dir.mkdir(mode=0o700, exist_ok=False)
        for name, raw in source.items():
            put(source_dir / name, raw)
            checked(source_dir / name, CAP, source_manifest["files"][name])
        def load(name):
            need(name in MODULES and name not in sys.modules, "FRESH_FIXED_MODULE")
            module = types.ModuleType(name)
            module.__file__ = str(source_dir / (name + ".py"))
            sys.modules[name] = module
            exec(compile(source[name + ".py"], module.__file__, "exec", dont_inherit=True), module.__dict__)
            return module
        for name in ("rn64_reference", "threshold", "rank_lock"):
            load(name)
        t, c = time.monotonic(), time.process_time()
        tiny_inverse = load("test_tiny").run_fixed_menu()
        need(tiny_inverse["passed"] is True and tiny_inverse["api_requests"] == 93
             and tiny_inverse["returned"] == 66 and tiny_inverse["refused"] == 27
             and tiny_inverse["state_internal_single_thresholds"] == 9
             and tiny_inverse["independent_bisection_predicates"] == 2541
             and tiny_inverse["total_direct_and_helper_fraction_conversions"] == 95,
             "FIXED_93_API_MENU_ON_THIS_CLOUD")
        phase_costs["cloud_inverse_tiny"] = {"wall_seconds": time.monotonic() - t,
                                             "cpu_seconds": time.process_time() - c}
        t, c = time.monotonic(), time.process_time()
        tiny_rank = load("test_rank_lock").run_fixed_menu()
        need(tiny_rank["passed"] is True and tiny_rank["api_requests"] == 32
             and tiny_rank["returned"] == 14 and tiny_rank["expected_contract_refusals"] == 18
             and tiny_rank["proved_supplied_program_cases"] == 9
             and tiny_rank["unproved_supplied_program_cases"] == 5 and tiny_rank["pair_comparisons"] == 15,
             "FIXED_32_API_RANK_MENU_ON_THIS_CLOUD")
        phase_costs["cloud_rank_tiny"] = {"wall_seconds": time.monotonic() - t,
                                          "cpu_seconds": time.process_time() - c}
        no_models()
        # No read of the actual data ZIP by this entry occurs before both menus pass.
        data_raw = checked(inputs / "THRESHOLD_INPUTS_Q1.private.zip", CAP, DATA_ZIP)
        data_manifest, payloads = safe_zip(data_raw, "MANIFEST.json", DATA_MANIFEST, EXPECTED_DATA, 1192633)
        need(data_manifest["schema"] == "hepta.e6.exact-threshold-input-payload.v1"
             and data_manifest["payload_files"] == 259
             and data_manifest["total_payload_bytes"] == 1192633, "ORIGINAL_259_DATA_CONTRACT")
        module = load("data_scan")
        t, c = time.monotonic(), time.process_time()
        data_summary, rows = module.run(payloads, counts)
        phase_costs["saved_data_scan"] = {"wall_seconds": time.monotonic() - t,
                                         "cpu_seconds": time.process_time() - c}
        need(data_summary["input_and_exact_arithmetic_passed"] is True
             and data_summary["physical_rows"] == 1386 and data_summary["worlds"] == 128
             and counts["gzip_row_files_decoded"] == 256 and counts["world_joins_completed"] == 128
             and counts["physical_rows_joined"] == counts["physical_rows_solved"] == 1386
             and counts["parent_words_verified"] == counts["parent_RN_add_returns"] == 5544,
             "COMPLETE_FROZEN_DATA_AXIS")
        need(set(rows) == set(WORLDS) and sum(map(len, rows.values())) == 1386, "COMPLETE_ROW_GROUPS")
        row_payloads = {}
        row_manifest = {"schema": "hepta.e6.threshold-row-results.v1", "task_id": TASK,
                        "status": "complete_arithmetic_scan", "worlds": 128, "physical_rows": 1386,
                        "files": {}, "data_input_archive": DATA_ZIP, "source_bundle": SOURCE_ZIP,
                        "fraction_encoding": "objects with decimal numerator and denominator strings",
                        "rank_unproved_is_not_reclassified_as_false": True,
                        "full_domain_policy_PMF_or_quality_evaluated": False}
        for world in WORLDS:
            raw = b"".join(wire(row, compact=True) for row in rows[world])
            need(len(raw) <= CAP, "ONE_ROW_GROUP_DECODED_CAP")
            compressed = gzip.compress(raw, mtime=0)
            need(len(compressed) <= CAP, "ONE_ROW_GROUP_COMPRESSED_CAP")
            name = "rows/" + world + ".jsonl.gz"
            row_payloads[name] = compressed
            row_manifest["files"][name] = {**pin(compressed), "row_count": len(rows[world]),
                                            "decoded_identity": pin(raw)}
        row_payloads["MANIFEST.json"] = wire(row_manifest)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
            for name, raw in sorted(row_payloads.items()):
                item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                item.create_system = 3
                item.external_attr = (stat.S_IFREG | 0o600) << 16
                archive.writestr(item, raw)
        row_zip = buffer.getvalue()
        need(len(row_zip) <= CAP, "ROW_RESULTS_ZIP_CAP")
        with zipfile.ZipFile(io.BytesIO(row_zip), "r") as archive:
            need(len(archive.infolist()) == 129 and set(archive.namelist()) == set(row_payloads),
                 "COMPLETE_128_ROW_GROUP_ZIP")
            for name, raw in row_payloads.items():
                need(archive.read(name) == raw, "ROW_ZIP_CRC_RAW_READBACK")
        artifacts["ROWS.private.zip"] = put(work / "ROWS.private.zip", row_zip)
        result.update(passed=True, actual_executed_source=pin(own_raw), source_bundle=SOURCE_ZIP,
                      data_archive=DATA_ZIP, data_manifest=DATA_MANIFEST,
                      first_data_read_after_both_cloud_menus=True,
                      tiny_inverse=tiny_inverse, tiny_rank=tiny_rank,
                      summary=data_summary, data_counts=dict(sorted(counts.items())),
                      row_archive=artifacts["ROWS.private.zip"], row_archive_members=129,
                      row_output_manifest=pin(row_payloads["MANIFEST.json"]))
    except BaseException as error:
        result.update(passed=False, error_type=type(error).__name__, error=str(error)[:2000],
                      traceback=traceback.format_exc(limit=10)[-12000:])
    finally:
        after, after_errors = {}, {}
        for path, old in tracked.items():
            try:
                raw, _ = read(Path(path), old["cap"], old["identity"], old["version"])
                after[path] = pin(raw)
            except BaseException as error:
                after_errors[path] = {"type": type(error).__name__, "message": str(error)[:1000]}
        if after_errors:
            result["passed"] = False
        try:
            no_models()
        except BaseException as error:
            result.update(passed=False, forbidden_import_error=str(error))
        result.update(source_and_read_inputs_before={k: v["identity"] for k, v in tracked.items()},
                      source_and_read_inputs_after=after, after_errors=after_errors,
                      source_and_read_inputs_after_equal=not after_errors,
                      tiny_inverse_completed=tiny_inverse is not None,
                      tiny_rank_completed=tiny_rank is not None,
                      tiny_inverse=tiny_inverse, tiny_rank=tiny_rank,
                      tiny_inverse_attempted_prefix=getattr(sys.modules.get("test_tiny"), "RUN_STATE", None)
                          if tiny_inverse is None else None,
                      tiny_rank_attempted_prefix=getattr(sys.modules.get("test_rank_lock"), "STATE", None)
                          if tiny_rank is None else None,
                      data_counts=dict(sorted(counts.items())), phase_costs=phase_costs,
                      cpu_seconds=time.process_time() - cpu_started, wall_seconds=time.monotonic() - started,
                      maxrss_KiB_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      source_input_failure_retained=True, automatic_retry=False,
                      whole_policy_new_NumPy_forward_equivalence=False,
                      acceptance_requires_trusted_terminal_and_all_collected_artifact_cap=True)
        environment["tracked_file_count"] = len(tracked)
        environment["all_observed_identities_checked_after"] = not after_errors
        if not (work / "ROWS.private.zip").exists():
            buffer = io.BytesIO()
            with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
                archive.writestr("FAILURE.json", wire({"passed": False,
                    "complete_row_groups_available": False, "data_counts": dict(counts),
                    "failure_type": result.get("error_type"), "partial_source_results_not_rerun": True}))
            artifacts["ROWS.private.zip"] = put(work / "ROWS.private.zip", buffer.getvalue())
        artifacts["ENVIRONMENT.json"] = put(work / "ENVIRONMENT.json", wire(environment))
        result["declared_artifact_pins_before_RESULT"] = dict(artifacts)
        result_raw = wire(result)
        need(sum(v["bytes"] for v in artifacts.values()) + len(result_raw) <= 7 << 20,
             "DECLARED_ARTIFACTS_7M_RESERVE_FOR_8M_COLLECTION")
        artifacts["RESULT.json"] = put(work / "RESULT.json", result_raw)
        # Collection additionally checks ALL returned artifacts including provider
        # attestations, logs and router receipt against the total 8 MiB contract.
        for name, expected in artifacts.items():
            read(work / name, CAP, expected)
        signal.alarm(0)
    print(json.dumps({"passed": result["passed"], "task_id": TASK,
                      "result": artifacts["RESULT.json"], "declared_artifacts": artifacts}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
