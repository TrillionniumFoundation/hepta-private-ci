"""Single finite SOURCE ONLY entry; root must publish and separately authorize execution."""
import time
START, CPU_START = time.monotonic(), time.process_time_ns()
import hashlib
import json
import os
from pathlib import Path
import sys
import traceback

BASE = Path("/home/qian-qi/.cache/ndu-policy-critic-global-bridge-theory-282018167c22-v1/source_v1")
SUPPORT = Path("/home/qian-qi/.cache/ndu-strict-margin-subspace-theory-282018167c22-v1/source_v1/check_examples.py")
SUPPORT_BYTES = 11820
SUPPORT_SHA = "2378e3182a75f1f32ddbf20620454b35900cca3dc37f6ed33e8d730705b2c797"

def need(ok, message):
    if not ok:
        raise ValueError(message)

def local_inventory():
    members = list(BASE.iterdir())
    need(len(members) <= 32 and all(p.is_file() and not p.is_symlink() for p in members),
         "flat_closed_source_directory")
    return {p.name for p in members}

def main():
    support, q = None, None
    before, external, runtime = {}, {}, {}
    progress, failure = {}, None
    manifest_pin = None
    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1, "fixed_isolated_interpreter")
        need(len(sys.argv) == 2 and len(sys.argv[1]) == 64
             and all(c in "0123456789abcdef" for c in sys.argv[1]), "actual_manifest_argument")
        need(Path(__file__).resolve() == BASE/"run_examples.py"
             and not any(os.environ.get(k) for k in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH")),
             "same_entry_no_unregistered_loader_environment")
        need(SUPPORT.resolve(strict=True) == SUPPORT and SUPPORT.is_file() and not SUPPORT.is_symlink()
             and SUPPORT.stat().st_nlink == 1 and SUPPORT.stat().st_size == SUPPORT_BYTES,
             "same_small_exact_support_source")
        with SUPPORT.open("rb") as stream:
            raw = stream.read(SUPPORT_BYTES+1)
        need(len(raw) == SUPPORT_BYTES and hashlib.sha256(raw).hexdigest() == SUPPORT_SHA,
             "complete_exact_support_source_pin")
        support = dict(__name__="policy_bridge_exact_support", __file__=str(SUPPORT))
        exec(compile(raw, str(SUPPORT), "exec"), support)
        support["START"] = START
        identity, read_json, deadline = support["identity"], support["read_json"], support["deadline"]
        q = support["Exact"]()
        deadline()
        manifest_pin = identity(BASE/"SOURCE_MANIFEST.json")
        need(manifest_pin["sha256"] == sys.argv[1], "actual_source_manifest")
        manifest = read_json(BASE/"SOURCE_MANIFEST.json", manifest_pin)
        need(manifest["schema"] == "hepta.policy-critic-bridge.source-manifest.v1"
             and type(manifest["files"]) is dict, "known_closed_manifest")
        before = {name:identity(BASE/name) for name in manifest["files"]}
        need(before == manifest["files"]
             and local_inventory() == set(before)|{"SOURCE_MANIFEST.json"}, "complete_source_identity")
        bindings = read_json(BASE/"SOURCE_BINDINGS.json", before["SOURCE_BINDINGS.json"])
        external = {path:identity(path) for path in bindings["files"]}
        need(external == bindings["files"] and external[str(SUPPORT)]
             == dict(bytes=SUPPORT_BYTES,sha256=SUPPORT_SHA), "actual_read_external_sources_unchanged")
        runtime_bindings = read_json(BASE/"RUNTIME_BINDINGS.json", before["RUNTIME_BINDINGS.json"])
        runtime = {path:identity(path) for path in runtime_bindings["files"]}
        need(runtime == runtime_bindings["files"]
             and str(Path(sys.executable).resolve()) == runtime_bindings["interpreter"],
             "same_fixed_stdlib_runtime")
        plan = read_json(BASE/"ALGEBRA_PLAN.json", before["ALGEBRA_PLAN.json"])
        module_path = BASE/"policy_bridge_examples.py"
        raw = module_path.read_bytes()
        need(len(raw) == before[module_path.name]["bytes"]
             and hashlib.sha256(raw).hexdigest() == before[module_path.name]["sha256"],
             "same_complete_finite_examples_source")
        module = dict(__name__="policy_bridge_fixed_examples", __file__=str(module_path))
        exec(compile(raw, str(module_path), "exec"), module)
        need(plan["schema"] == "hepta.policy-critic-bridge.fixed-algebra-plan.v1"
             and plan["case_names"] == list(module["CASE_NAMES"]) and plan["case_count"] == 11
             and plan["real_seed_data_allowed"] is False, "frozen_eleven_case_plan")
        module["run"](q, progress)
        need(progress["complete"] is True and progress["active"] is None
             and [v["name"] for v in progress["completed"]] == plan["case_names"]
             and all(v["verified"] is True for v in progress["completed"]), "all_finite_cases_complete")
        need({name:identity(BASE/name) for name in before} == before
             and identity(BASE/"SOURCE_MANIFEST.json") == manifest_pin
             and local_inventory() == set(before)|{"SOURCE_MANIFEST.json"}
             and {path:identity(path) for path in external} == external
             and {path:identity(path) for path in runtime} == runtime, "all_pinned_inputs_unchanged")
        deadline()
    except BaseException as error:
        failure = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
    report = dict(schema="hepta.policy-critic-bridge.fixed-algebra-result.v1", passed=failure is None,
        failure=failure, progress=progress, fractions=None if q is None else q.report(),
        source_manifest=manifest_pin, source_before=before, external_before=external,
        runtime_before=runtime, source_runtime_unchanged=failure is None,
        wall_through_checks_seconds=time.monotonic()-START,
        cpu_through_checks_ns=time.process_time_ns()-CPU_START,
        new_models=0, new_gradients=0, new_Hessians=0, new_LP_solves=0, new_actual_endpoints=0,
        old_examples_main_called=False, Native_tests_run=0,
        terminal_rule="passed is conditional on actual H exit0, durable complete confirmed and both EOFs")
    raw = json.dumps(report, sort_keys=True, separators=(",",":"), allow_nan=False)
    need(len(raw.encode()) <= 1048576, "finite_report_output_cap")
    if failure is None:
        support["deadline"]()
    print(raw, flush=True)
    if failure is None:
        support["deadline"]()
    return 0 if failure is None else 1

if __name__ == "__main__":
    raise SystemExit(main())
