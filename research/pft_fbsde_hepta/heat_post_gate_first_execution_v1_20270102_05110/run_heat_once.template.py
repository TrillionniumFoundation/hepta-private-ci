"""Frozen single-process Colab run. AST preparation only; never pre-run this file."""
import base64
import builtins
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import types
import unittest
import zipfile

CAPSULE_B64 = "__CAPSULE_B64__"
CAPSULE_SHA256 = "__CAPSULE_SHA256__"
FREEZE_SHA256 = "__FREEZE_SHA256__"
OBSERVER_B64 = "__OBSERVER_B64__"
OBSERVER_SHA256 = "__OBSERVER_SHA256__"
WRAPPER_TEMPLATE_SHA256 = "__TEMPLATE_SHA256__"
RUN_ID = "pft-heat-dyadic-colab-20270102-05110-v1"
PREFIX = "_pft_heat_once_05110_v1"
WORK_NAME = "pft_heat_dyadic_v1_05110_once"
ARTIFACT_NAME = "pft_heat_dyadic_v1_05110_artifacts.zip"
MAX_ARCHIVE_INPUT_BYTES = 30 * 1024 * 1024
LOAD_ORDER = ["heat_contract_types","heat_contract_decode","heat_pipeline_interfaces","heat_gate_reference_codec","heat_word_arithmetic","heat_integer_budget","heat_word_posterior","heat_exact_posterior","heat_binary_update","heat_precision_plan","heat_producer_pipeline","heat_independent_budget","heat_exact_posterior_oracle","heat_count_independent_reader","heat_reference_log_bounds","heat_reference_field_reader","producer_fixtures","heat_independent_fixtures","test_producer_static_fixtures","test_heat_independent_reader","test_root_heat_integration"]
BOUNDARIES = {
    "heat_contract_decode": [
        "decode_update_task",
        "decode_candidate_layout"
    ],
    "heat_gate_reference_codec": [
        "decode_gate_reference",
        "encode_gate_reference",
        "validate_gate_reference"
    ],
    "heat_word_arithmetic": [
        "normalize",
        "multiply",
        "add",
        "validate_word",
        "scaled_integer",
        "quantize_weights",
        "quantize_words"
    ],
    "heat_integer_budget": [
        "largest_remainder"
    ],
    "heat_word_posterior": [
        "posterior_for_example",
        "produce_raw_counts",
        "serialize_counts"
    ],
    "heat_exact_posterior": [
        "posterior_for_example",
        "produce_raw_counts"
    ],
    "heat_binary_update": [
        "propose_rows",
        "serialize_candidate",
        "saved_count_gap"
    ],
    "heat_precision_plan": [
        "assess_reference_precision"
    ],
    "heat_producer_pipeline": [
        "produce_update",
        "serialize_bundle"
    ],
    "heat_exact_posterior_oracle": [
        "_row",
        "exact_posterior_row",
        "exact_largest_remainder",
        "posterior_error_numerator",
        "backend_error_bound"
    ],
    "heat_count_independent_reader": [
        "verify_post_gate_counts",
        "verify_count_bytes"
    ],
    "heat_reference_log_bounds": [
        "log_ratio_bounds"
    ],
    "heat_reference_field_reader": [
        "_fresh_reference_gap",
        "_reference_gain",
        "verify_field_bytes"
    ],
    "test_root_heat_integration": [
        "save_read_bytes",
        "run_fixed_integration"
    ]
}
BUDGET_CLASSES = {"heat_word_arithmetic":"WordBudget","heat_integer_budget":"IntegerBudget","heat_independent_budget":"OracleBudget"}


def load_observer():
    data = base64.b64decode(OBSERVER_B64, validate=True)
    if hashlib.sha256(data).hexdigest() != OBSERVER_SHA256:
        raise RuntimeError("observer source identity mismatch")
    name = PREFIX + ".observer"
    if name in sys.modules:
        raise RuntimeError("observer namespace already exists for this run")
    module = types.ModuleType(name)
    module.__file__ = "frozen:heat_once_observer.py"
    sys.modules[name] = module
    exec(compile(data, module.__file__, "exec"), module.__dict__)
    return module, data


def stage_sources(root, ob):
    capsule = base64.b64decode(CAPSULE_B64, validate=True)
    if hashlib.sha256(capsule).hexdigest() != CAPSULE_SHA256:
        raise ob.EvidenceFailure("embedded capsule identity mismatch")
    with zipfile.ZipFile(io.BytesIO(capsule)) as archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
        if len(names) != len(LOAD_ORDER) + 3 or len(set(names)) != len(names):
            raise ob.EvidenceFailure("capsule member count or uniqueness mismatch")
        if any(Path(name).name != name or "/" in name or "\\" in name for name in names):
            raise ob.EvidenceFailure("capsule member path is not a bare filename")
        if any(item.file_size > 131072 for item in infos):
            raise ob.EvidenceFailure("capsule member size admission")
        content = {name: archive.read(name) for name in names}
    if hashlib.sha256(content["SOURCE_FREEZE.json"]).hexdigest() != FREEZE_SHA256:
        raise ob.EvidenceFailure("source freeze identity mismatch")
    freeze = json.loads(content["SOURCE_FREEZE.json"])
    expected = {row["path"]: row for row in freeze["files"]}
    if set(content) != set(expected) | {"SOURCE_FREEZE.json"}:
        raise ob.EvidenceFailure("source freeze does not bind exactly all capsule files")
    verified = []
    for name, data in content.items():
        digest = hashlib.sha256(data).hexdigest()
        if name in expected and (digest != expected[name]["sha256"] or len(data) != expected[name]["bytes"]):
            raise ob.EvidenceFailure("source member identity mismatch: " + name)
        ob.write_new(root / "sources" / name, data, sync=True)
        verified.append({"path": name, "bytes": len(data), "sha256": digest})
    return content, freeze, verified


def load_science(root, content, observer, ob):
    modules = {}
    original_import = builtins.__import__
    allowed_standard = {"dataclasses", "fractions", "hashlib", "json", "os", "pathlib",
                        "unittest", "enum", "math", "re", "typing", "functools"}
    if PREFIX in sys.modules:
        raise ob.EvidenceFailure("private package already exists")
    package = types.ModuleType(PREFIX)
    package.__path__ = []
    package.__package__ = PREFIX
    sys.modules[PREFIX] = package

    def frozen_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level:
            if level != 1 or name not in LOAD_ORDER or name not in modules:
                raise ImportError("frozen relative dependency not loaded and wrapped: " + name)
            return modules[name]
        if name.split(".", 1)[0] not in allowed_standard:
            raise ImportError("scientific dependency is not frozen: " + name)
        return original_import(name, globals, locals, fromlist, level)

    frozen_builtins = dict(vars(builtins))
    frozen_builtins["__import__"] = frozen_import
    for name in LOAD_ORDER:
        private_name = PREFIX + "." + name
        if private_name in sys.modules:
            raise ob.EvidenceFailure("scientific module already exists before first load")
        module = types.ModuleType(private_name)
        module.__file__ = str(root / "sources" / (name + ".py"))
        module.__package__ = PREFIX
        module.__dict__["__builtins__"] = frozen_builtins
        sys.modules[private_name] = module
        exec(compile(content[name + ".py"], module.__file__, "exec"), module.__dict__)
        if name in BUDGET_CLASSES:
            cls = getattr(module, BUDGET_CLASSES[name])
            observer.budget_types += (cls,)
            cls.__init__ = observer.wrap(cls.__init__, name + "." + cls.__name__ + ".__init__")
        for function_name in BOUNDARIES.get(name, ()):
            original = getattr(module, function_name)
            setattr(module, function_name, observer.wrap(original, name + "." + function_name))
        modules[name] = module
    return modules


def run():
    beginning_wall, beginning_cpu = time.perf_counter(), time.process_time()
    ob, observer_source = load_observer()
    beginning_utc = ob.utc_now()
    working_directory = Path.cwd().resolve()
    root, artifact = working_directory / WORK_NAME, working_directory / ARTIFACT_NAME
    claim = working_directory / (WORK_NAME + "_STARTED.json")
    if artifact.exists():
        raise ob.EvidenceFailure("an artifact already exists for this fixed run")
    claim_data = {"run_id": RUN_ID, "start_utc": beginning_utc,
                  "capsule_sha256": CAPSULE_SHA256, "freeze_sha256": FREEZE_SHA256,
                  "observer_sha256": OBSERVER_SHA256, "wrapper_template_sha256": WRAPPER_TEMPLATE_SHA256,
                  "once_claim_scope": "this persistent working directory and provider request"}
    ob.write_new(claim, ob.json_bytes(claim_data), sync=True)
    root.mkdir(mode=0o700, exist_ok=False)
    for name in ("sources", "captures", "reader_output", "integration_output"):
        (root / name).mkdir(mode=0o700)
    ob.write_new(root / "STARTED.json", ob.json_bytes(claim_data), sync=True)
    ob.write_new(root / "heat_once_observer.py", observer_source, sync=True)
    observer = ob.Observer(root)
    result, fatal, setup_wall = None, None, None
    source_before, source_after = [], []
    try:
        content, freeze, source_before = stage_sources(root, ob)
        declared = {(entry["module"], entry["function"]) for entry in freeze["observed_boundaries"]}
        observed = {(module, name) for module, names in BOUNDARIES.items() for name in names}
        if declared != observed or freeze["load_order"] != LOAD_ORDER:
            raise ob.EvidenceFailure("observed boundary/load order contract differs")
        if freeze["budget_constructors"] != BUDGET_CLASSES:
            raise ob.EvidenceFailure("budget constructor coverage differs")
        modules = load_science(root, content, observer, ob)
        os.environ["PFT_HEAT_READER_TEST_OUTPUT"] = str(root / "reader_output")
        os.environ["PFT_HEAT_INTEGRATION_OUTPUT"] = str(root / "integration_output")
        result = ob.FrozenResult(observer, RUN_ID)
        suite = unittest.TestSuite()
        order = []
        for group in freeze["test_suites"]:
            test_class = getattr(modules[group["module"]], group["class"])
            for name in group["methods"]:
                suite.addTest(test_class(name))
                order.append(group["module"] + "." + group["class"] + "." + name)
        if len(order) != 15 or len(set(order)) != 15:
            raise ob.EvidenceFailure("fixed six/seven/two test group contract differs")
        setup_wall = time.perf_counter() - beginning_wall
        observer.flush({"run_id": RUN_ID, "phase": "before_first_test",
                        "test_order": order, "unknown_uncheckpointed_suffix": True})
        suite.run(result)
    except BaseException as exc:
        fatal = {"type": type(exc).__name__, "module": type(exc).__module__,
                 "message": str(exc), "traceback": "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))}
    for row in source_before:
        try:
            data = (root / "sources" / row["path"]).read_bytes()
            source_after.append({"path": row["path"], "bytes": len(data),
                                 "sha256": hashlib.sha256(data).hexdigest(),
                                 "unchanged": len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]})
        except BaseException as exc:
            source_after.append({"path": row["path"], "unchanged": False,
                                 "metadata_read_error": type(exc).__name__ + ": " + str(exc)})
    completed = bool(result is not None and result.testsRun == 15 and fatal is None)
    all_passed = bool(completed and result.wasSuccessful())
    source_ok = bool(len(source_after) == len(LOAD_ORDER) + 3 and all(row["unchanged"] for row in source_after))
    terminal = {"run_id": RUN_ID, "phase": "terminal", "tests": result.records if result else [],
                "all_fifteen_test_groups_completed": completed, "all_tests_passed": all_passed,
                "source_unchanged": source_ok, "fatal": fatal,
                "unknown_uncheckpointed_suffix": observer.failure is not None}
    try:
        observer.flush(terminal)
    except BaseException as exc:
        observer.poison("terminal_checkpoint", exc)
        terminal["unknown_uncheckpointed_suffix"] = True
    report = {
        **terminal, "qualified_functional_result": all_passed and source_ok and observer.failure is None,
        "source_freeze_sha256": FREEZE_SHA256, "source_capsule_sha256": CAPSULE_SHA256,
        "observer_sha256": OBSERVER_SHA256, "wrapper_template_sha256": WRAPPER_TEMPLATE_SHA256,
        "source_before": source_before, "source_after": source_after,
        "observer_totals": observer.totals, "capture_bytes": observer.capture_bytes,
        "capture_count": len(observer.capture_index), "event_count": len(observer.events),
        "distinct_budget_objects": len(observer.budgets), "evidence_failure": observer.failure,
        "start_utc": beginning_utc, "terminal_utc": ob.utc_now(), "setup_wall_seconds": setup_wall,
        "wall_through_terminal_checkpoint_seconds": time.perf_counter() - beginning_wall,
        "cpu_through_terminal_checkpoint_seconds": time.process_time() - beginning_cpu,
        "process_max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "cost_scope": "single process including source loading, original science, tests, complete capture and checkpoint; excludes final report writing and archive assembly",
        "measurement_scope": "frozen selected function boundaries and all three budget constructors; unwrapped scalar/method operations are not individual call records",
        "raw_returns_and_original_exceptions": "captures plus CALL_LEDGER.json",
        "actual_saved_files": "reader_output/ and integration_output/; fixed tests perform xb, flush, fsync and actual read_bytes",
        "fixed_functional_fixtures_only": True, "model_quality_experiment": False,
        "native_pon_eligibility": False, "economic_credit": 0,
        "scientific_retry_count": 0, "automatic_parameter_search": False,
        "hard_interruption_policy": "any suffix after the last durable checkpoint remains unknown; never restart this request",
    }
    ob.atomic_json(root / "RESULT.json", report)
    manifest, total = [], 0
    for path in sorted(path for path in root.rglob("*") if path.is_file()):
        data = path.read_bytes()
        total += len(data)
        manifest.append({"path": path.relative_to(root).as_posix(), "bytes": len(data),
                         "sha256": hashlib.sha256(data).hexdigest()})
    if total > MAX_ARCHIVE_INPUT_BYTES:
        raise ob.EvidenceFailure("archive input admission limit; original work remains on disk")
    ob.write_new(root / "MANIFEST.json", ob.json_bytes({"files": manifest, "bytes": total,
                                                       "scope": "all files except this manifest"}), sync=True)
    archive_start_wall, archive_start_cpu = time.perf_counter(), time.process_time()
    with zipfile.ZipFile(artifact, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(path for path in root.rglob("*") if path.is_file()):
            archive.write(path, path.relative_to(root).as_posix())
    archive_wall = time.perf_counter() - archive_start_wall
    archive_cpu = time.process_time() - archive_start_cpu
    final_bytes = artifact.read_bytes()
    if len(final_bytes) > 32 * 1024 * 1024:
        raise ob.EvidenceFailure("provider artifact size admission exceeded")
    print(json.dumps({"run_id": RUN_ID, "artifact": str(artifact),
                      "artifact_bytes": len(final_bytes), "artifact_sha256": hashlib.sha256(final_bytes).hexdigest(),
                      "qualified_functional_result": report["qualified_functional_result"],
                      "test_groups_run": result.testsRun if result else 0,
                      "observer_totals": observer.totals, "evidence_failure": observer.failure,
                      "archive_wall_seconds": archive_wall, "archive_cpu_seconds": archive_cpu,
                      "overall_wall_seconds": time.perf_counter() - beginning_wall,
                      "overall_cpu_seconds": time.process_time() - beginning_cpu}, sort_keys=True), flush=True)
    return 0 if report["qualified_functional_result"] else 1


if __name__ == "__main__":
    raise SystemExit(run())
