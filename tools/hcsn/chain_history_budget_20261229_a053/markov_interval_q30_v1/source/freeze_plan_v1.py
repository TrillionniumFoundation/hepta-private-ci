"""Metadata-only freeze: reads/AST-parses files; does not import target code."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
def pin(path):
    b = path.read_bytes()
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
def write(name, value):
    path = ROOT / name
    if path.exists():
        raise FileExistsError(path)
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
def main():
    names = ["markov_interval_q30_v1.py", "markov_reference_v1.py",
             "qualify_markov_interval_v1.py", "run_qualification_supervised_v1.py",
             "owned_children_v3.py", "freeze_inputs_v1.py", "freeze_plan_v1.py",
             "QUALIFICATION_INPUTS_V1.json", "EXPANDED_INPUTS_V1.jsonl",
             "INPUT_FREEZE_RECEIPT_V1.json", "STATIC_PROOF_AND_SCOPE_V1_ZH.md"]
    checks = []
    def check(name, ok):
        checks.append({"name": name, "pass": bool(ok)})
        if not ok:
            raise AssertionError(name)
    pins = {name: pin(ROOT / name) for name in names}
    check("candidate_original_bytes", pins["markov_interval_q30_v1.py"] == {
        "bytes": 3424, "sha256": "d6581cebd7c9c101c5d3e38bd892ff90cd0270bc44444da361fee4cd681a9999"})
    check("owned_original_bytes", pins["owned_children_v3.py"] == {
        "bytes": 5498, "sha256": "caf326ebfb4934435a572a2e190b1e1c1117d5744ecd7fd59e8a14578839835c"})
    trees = {}
    for name in names:
        if name.endswith(".py"):
            trees[name] = ast.parse((ROOT / name).read_text(), filename=name)
            check("syntax_" + name, True)
    inputs = json.loads((ROOT / "QUALIFICATION_INPUTS_V1.json").read_bytes())
    check("grid_parameters", inputs["grid_p"] == [1,8192,16384,32768,49152,57344,65535]
          and inputs["grid_h"] == [0,1,4096,32768,61440,65536] and inputs["grid_depth"] == 8)
    check("42_grid_tracks", len(inputs["grid_tracks"]) == 42)
    check("six_diagnostics_642_steps", len(inputs["diagnostic_tracks"]) == 6
          and sum(len(t["observations"]) for t in inputs["diagnostic_tracks"]) == 642)
    check("12_ratio_boundaries", len(inputs["ratio_boundaries"]) == 12)
    check("42_fixed_rejections", len(inputs["rejections"]) == inputs["rejection_count"] == 42)
    check("unique_control_ids", len({r["id"] for r in inputs["rejections"]}) == 42)
    check("sealed_expansion_22062", len((ROOT / "EXPANDED_INPUTS_V1.jsonl").read_bytes().splitlines()) == 22062)
    imports = {node.module for node in ast.walk(trees["markov_reference_v1.py"]) if isinstance(node, ast.ImportFrom)}
    check("independent_reference_imports", imports == {"fractions"})
    check("reference_no_candidate_names", not any(isinstance(n, ast.Name) and n.id in {
        "candidate", "MarkovIntervalState", "ratio_bounds"} for n in ast.walk(trees["markov_reference_v1.py"])))
    output = Path("/tmp/a053-markov-interval-first-v1")
    check("fresh_future_output_absent", not output.exists())
    interpreter = Path(sys.executable).resolve()
    interp = {"path": str(interpreter), **pin(interpreter), "version": sys.version}
    plan = {"schema": "a053.markov-interval.qualification-plan.v1",
        "attempt": "a053-markov-q30-finite-functional-v1",
        "status_at_freeze": "SOURCE_ONLY_NOT_IMPORTED_OR_RUN",
        "input_root": str(ROOT), "output_root": str(output), "child_output": str(output / "child"),
        "inputs": pins, "interpreter": interp, "expected_rejections": 42,
        "transition_count": 22062, "grid_transition_count": 21420, "diagnostic_transition_count": 642,
        "normal_initial_states": 48, "ratio_boundary_count": 12,
        "expected_normal_codec_roundtrips": 22062, "expected_risk_comparisons": 44124,
        "maximum_candidate_launches": 1, "retries": 0,
        "child_argv_without_plan_hash": [str(interpreter), "-I", "-B",
            str(ROOT / "qualify_markov_interval_v1.py"), "--plan", str(ROOT / "RUN_PLAN_V1.json"),
            "--plan-sha256"],
        "child_environment": {"LANG": "C", "LC_ALL": "C", "TZ": "UTC"},
        "limits": {"child_as_bytes": 536870912, "child_cpu_seconds": [30,35],
            "child_wall_seconds": 45, "supervisor_wall_seconds": 60,
            "supervisor_as_bytes_after_spawn": 134217728, "supervisor_cpu_seconds_after_spawn": [10,12],
            "file_bytes": 16777216, "transition_output_bytes": 14680064,
            "derived_transition_serialization_maximum": 12675888,
            "maximum_reference_rational_bits": 4097, "one_shared_logical_cpu": True,
            "owned_cleanup_seconds": [2,5], "external_tool_observation_seconds": 90,
            "memory_scope": "per-process RLIMIT_AS; child512MiB and controller128MiB, not cgroup aggregate"},
        "candidate_invocation_scope": "only declared finite functional arithmetic and codec",
        "reference_order": "per step candidate first, independent exact rational reference second; no reference-derived candidate inputs",
        "fixed_input_seal_precedes_import": True, "post_all_input_pin_checks": True,
        "child_outputs": ["INPUT_SEAL.json","WIDTH_BOUND_TABLE.json","TRANSITIONS.original.jsonl",
                          "CONTROLS.original.json","RESULT.json","FINAL_EVENT.json"],
        "controller_outputs": ["INTENT.json","CHILD.stdout","CHILD.stderr","RESULT.json","FINAL_EVENT.json"],
        "qualifies": ["exact finite declared-model containment","certain decision",
                      "same-information conditional zero-one risk nonincrease","MIQ1 layout"],
        "does_not_qualify": ["unknown or fitted parameters","real data calibration","extra-information baselines",
                            "arbitrary restored-state history","ordinary Owner or native integration",
                            "cryptanalysis","B05 test success","performance benchmark"],
        "on_failure": "retain original partial outputs and exit; no automatic retry or budget/input changes"}
    write("RUN_PLAN_V1.json", plan)
    plan_pin = pin(ROOT / "RUN_PLAN_V1.json")
    argv = [str(interpreter), "-I", "-B", str(ROOT / "run_qualification_supervised_v1.py"),
            "--plan", str(ROOT / "RUN_PLAN_V1.json"), "--plan-sha256", plan_pin["sha256"]]
    write("EXECUTION_ARGUMENTS_V1.json", {"argv": argv, "cwd": str(ROOT),
        "external_observation_seconds": 90, "execute_only_after_parent_static_review": True})
    write("METADATA_FREEZE_REVIEW_V1.json", {"checks": checks, "all_passed": all(r["pass"] for r in checks),
        "candidate_imports": 0, "reference_imports": 0, "candidate_steps": 0,
        "plan_pin": plan_pin, "interpreter": interp})
    print(json.dumps({"plan_pin": plan_pin, "checks": len(checks), "candidate_imports": 0,
                      "reference_imports": 0, "candidate_steps": 0}, sort_keys=True))
if __name__ == "__main__":
    main()
