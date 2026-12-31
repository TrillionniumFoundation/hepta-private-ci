"""Metadata-only plan freeze. No import of candidate, reference, or supervisor."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent

def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write(name, value):
    with (ROOT / name).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")

def main():
    names = [
        "candidate/bernoulli_uniform_mixture_q16_v1.py",
        "history/CONDITIONAL_CALIBRATION_PROOF_V1_ZH.md",
        "CONDITIONAL_CALIBRATION_PROOF_V1R1_ZH.md", "PROOF_FROM_V1.diff",
        "independent_endpoint_reference_v1.py", "qualify_labeled_mixture_v1.py",
        "run_labeled_qualification_supervised_v1.py", "owned_children_v3.py",
        "history/run_qualification_supervised_markov_v1.py", "SUPERVISOR_FROM_MARKOV_V1.diff",
        "freeze_inputs_v1.py", "freeze_plan_v1.py", "QUALIFICATION_INPUTS_V1.json",
        "FINITE_ARITHMETIC_PROTOCOL_V1_ZH.md", "EXTERNAL_DATA_CONTRACT_UNSATISFIED_V1.json",
    ]
    pins = {name: pin(ROOT / name) for name in names}
    checks = []
    def check(name, condition):
        checks.append({"name": name, "pass": condition is True})
        if condition is not True:
            raise AssertionError(name)
    check("unchanged_candidate", pins[names[0]] == {"bytes":7901,
          "sha256":"cf024e696667757299cb5665cd72a772da694473e915848070c6c86006de2ae5"})
    check("retained_original_proof", pins[names[1]] == {"bytes":11105,
          "sha256":"e1da39e486b43346bb031d2bedfdba8594408e4b93a6d58f0c2c90edb19fe4af"})
    check("unchanged_owned_helper", pins["owned_children_v3.py"] == {"bytes":5498,
          "sha256":"caf326ebfb4934435a572a2e190b1e1c1117d5744ecd7fd59e8a14578839835c"})
    trees = {}
    for name in names:
        if name.endswith(".py"):
            trees[name] = ast.parse((ROOT / name).read_bytes(), filename=name)
            check("syntax_only_" + name, True)
    ref = trees["independent_endpoint_reference_v1.py"]
    imports = [n.module for n in ast.walk(ref) if isinstance(n, ast.ImportFrom)]
    check("reference_only_fraction_import", imports == ["fractions"]
          and not any(isinstance(n, ast.Import) for n in ast.walk(ref)))
    check("reference_no_binary_search", not any(isinstance(n, ast.While) for n in ast.walk(ref)))
    check("reference_no_candidate_or_comb_call", not any(isinstance(n, ast.Call)
          and isinstance(n.func, ast.Name) and n.func.id in
          {"comb","bernoulli_uniform_mixture_q16_hull","joint_declared_parameter_hulls",
           "intersect_declared_q16_hulls","_alpha","_counts"}
          for n in ast.walk(ref)))
    data = json.loads((ROOT / "QUALIFICATION_INPUTS_V1.json").read_bytes())
    cases = data["cases"]
    ids = (["H%02d"%i for i in range(18)] + ["J%02d"%i for i in range(5)]
           + ["I%02d"%i for i in range(5)] + ["R%02d"%i for i in range(28)])
    check("fixed_case_order", [row["id"] for row in cases] == ids)
    check("fixed_positive_rejected", [row["expect"]["ok"] for row in cases]
          == [True]*28 + [False]*28)
    expected = {"public_calls":56,"positive_records":28,"expected_rejections":28,
                "direct_positive_hulls":18,"positive_joint_wrappers":5,
                "positive_intersections":5,"successful_hull_results":28,
                "zero_count_hull_results":3,"nonzero_hull_results":25,
                "reference_endpoint_polynomial_evaluations":125}
    check("fixed_counts", data["expected"] == expected)
    check("maximum_count_and_grid", data["maximum_accepted_count"] == 4096
          and data["maximum_rejection_count"] == 4097 and data["grid"] == 65536)
    check("one_maximum_count_fixture", sum(row["method"] == "bernoulli_uniform_mixture_q16_hull"
          and row["expect"]["ok"] and row["args"][:2] == [2048,2048] for row in cases) == 1)
    check("author_constructed_not_samples", data["label_authentication"] is None
          and data["data_acquisition"] is None and data["frequency_coverage_experiment"] is False)
    check("two_unreachable_not_synthetic", len(data["unreachable_with_current_contract"]) == 2
          and data["no_synthetic_substitute_polynomial"] is True)
    def transport_check(value):
        if type(value) is int:
            check("safe_json_integer_transport", abs(value) <= 9007199254740991)
        elif type(value) is list:
            for child in value:
                transport_check(child)
        elif type(value) is dict:
            for child in value.values():
                transport_check(child)
    transport_check(data)
    output = ROOT / "first_run_v1"
    check("fresh_output_namespace", not os.path.lexists(output))
    interpreter = Path(sys.executable).resolve()
    interp = {"path": str(interpreter), **pin(interpreter), "version": sys.version}
    plan = {
        "schema":"a053.labeled-mixture.qualification-plan.v1",
        "attempt":"a053-labeled-bernoulli-mixture-finite-arithmetic-v1",
        "status_at_freeze":"SOURCE_ONLY_PENDING_SEPARATE_EXECUTION_APPROVAL",
        "input_root":str(ROOT),"output_root":str(output),"child_output":str(output/"child"),
        "inputs":pins,"interpreter":interp,"expected":expected,"case_ids":ids,
        "candidate_launches":1,"retries":0,
        "child_argv_without_plan_hash":[str(interpreter),"-I","-B",
            str(ROOT/"qualify_labeled_mixture_v1.py"),"--plan",str(ROOT/"RUN_PLAN_V1.json"),
            "--plan-sha256"],
        "child_environment":{"LANG":"C","LC_ALL":"C","TZ":"UTC"},
        "limits":{"child_as_bytes":536870912,"child_cpu_seconds":[30,35],
            "child_work_seconds":42,"child_wall_seconds":45,"supervisor_wall_seconds":60,
            "supervisor_as_bytes_after_spawn":134217728,
            "supervisor_cpu_seconds_after_spawn":[10,12],
            "file_bytes":1048576,"candidate_records_bytes":262144,
            "reference_records_bytes":1048576,"child_output_bytes":2097152,
            "collected_original_bytes":3145728,"total_output_bytes":4194304,
            "preparation_plus_output_bytes":5242880,"reference_integer_bits":262144,
            "one_shared_logical_cpu":True,"owned_cleanup_seconds":[2,5],
            "external_tool_observation_seconds":90,
            "memory_scope":"per-process RLIMIT_AS; child512MiB and parent128MiB, no aggregate cgroup claim"},
        "child_outputs":["INPUT_SEAL.json","CANDIDATE_RECORDS.original.jsonl","CANDIDATE_SEAL.json",
                         "REFERENCE_RECORDS.original.jsonl","REFERENCE_SUMMARY.json",
                         "RESULT.json","FINAL_EVENT.json"],
        "controller_outputs":["INTENT.json","CHILD.stdout","CHILD.stderr","RESULT.json","FINAL_EVENT.json"],
        "source_order":"input seals -> all 56 candidate calls -> full original seal -> independent reference import",
        "reference_method":"factorial/Fraction endpoints and monotonicity; never repeats candidate search",
        "domain_unreachable_cases":data["unreachable_with_current_contract"],
        "candidate_maximum_count":4096,"number_of_maximum_count_positive_records":1,
        "actual_labeled_samples":None,"frequency_coverage_experiment":False,
        "label_or_sampling_authentication":False,"coverage_verified_from_data":False,
        "MIB1_state_constructions":0,"owner_calls":0,"H_calls":0,"model_calls":0,
        "statistical_premises":"proof V1R1; authentic labels, predictable choices in the full pre-outcome filtration, fixed rates",
        "qualifies_only":["finite authored exact arithmetic","minimal Q16 hull",
                         "declared input rejection","format versus provenance flags"],
        "does_not_qualify":["real parameter calibration","frequency coverage",
                           "data acquisition","label authenticity","prediction/model gain",
                           "MIB1/Owner integration","B05 or consensus completion"],
        "on_failure":"preserve first unexpected outcome and all partial originals, no automatic retry"}
    check("preparation_within_1MiB", sum(row["bytes"] for row in pins.values()) < 1048576)
    write("RUN_PLAN_V1.json",plan)
    plan_pin=pin(ROOT/"RUN_PLAN_V1.json")
    argv=[str(interpreter),"-I","-B",str(ROOT/"run_labeled_qualification_supervised_v1.py"),
          "--plan",str(ROOT/"RUN_PLAN_V1.json"),"--plan-sha256",plan_pin["sha256"]]
    write("EXECUTION_ARGUMENTS_V1.json",
          {"argv":argv,"cwd":str(ROOT),"external_observation_seconds":90,
           "execute_only_after_parent_static_review":True})
    write("METADATA_FREEZE_REVIEW_V1.json",
          {"schema":"a053.labeled-mixture.metadata-freeze.v1","checks":checks,
           "all_passed":all(x["pass"] for x in checks),"plan_pin":plan_pin,
           "interpreter":interp,"candidate_imports":0,"reference_imports":0,
           "candidate_calls":0,"reference_polynomial_evaluations":0,
           "metadata_only":True})
    print(json.dumps({"plan_pin":plan_pin,"metadata_checks":len(checks),
                      "candidate_calls":0,"reference_polynomial_evaluations":0}))

if __name__ == "__main__":
    main()
