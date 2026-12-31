"""Metadata-only freezer: parse source AST and hash bytes, never import candidate."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT=Path("/tmp/a053-conditional-baseline-guard-finite-v1")
ATTEMPT="a053-conditional-baseline-guard-finite-v1-20261231-01"
CANDIDATE="source/conditional_baseline_guard_source_only_v1.py"
REFERENCE="source/reference_loss_enumeration_v1.py"
QUALIFIER="source/qualify_conditional_guard_v1.py"
SUPERVISOR="source/supervise_conditional_guard_v1.py"
FILES=[CANDIDATE,REFERENCE,QUALIFIER,SUPERVISOR,
 "control/build_fixed_inputs_v1.py","control/FIXED_INPUTS_V1.json",
 "control/CALL_ROSTER_V1.json","control/PROTOCOL_V1_ZH.md",
 "control/ROOT_AUTHORIZATION_V1.json","control/freeze_preparation_v1.py",
 "proof/SOURCE_ONLY_ORIGINAL_ARGUMENT_V1_ZH.md",
 "proof/FINITE_T_COVERAGE_COST_ARGUMENT_V1_ZH.md"]
CHECKS=[]
def check(name,value):
    CHECKS.append({"name":name,"pass":value is True})
    if value is not True:raise ValueError("metadata preflight: "+name)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(name,value):
    raw=(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    with (ROOT/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {"path":name,"bytes":len(raw),"sha256":sha(raw)}
def main():
    check("output_absent",not (ROOT/"first_run_v1").exists())
    check("plan_absent",not (ROOT/"control/PLAN_V1.json").exists())
    raw=(ROOT/CANDIDATE).read_bytes()
    check("original_candidate_5021_bytes",len(raw)==5021)
    check("original_candidate_sha",sha(raw)=="31bc481cf5331ce8bb4f4ba4cd5c46387164d5091629738c1cc269d739f6527e")
    frozen=[]
    for name in FILES:
        raw=(ROOT/name).read_bytes()
        frozen.append({"path":name,"bytes":len(raw),"sha256":sha(raw)})
        check("file_under_1MiB:"+name,len(raw)<=1048576)
        if name.endswith(".py"):
            tree=ast.parse(raw,filename=name)
            check("AST_parsed:"+name,isinstance(tree,ast.Module))
    inputs=json.loads((ROOT/"control/FIXED_INPUTS_V1.json").read_bytes())
    roster=json.loads((ROOT/"control/CALL_ROSTER_V1.json").read_bytes())
    rows=inputs["cases"]
    check("exact_112_under_128",len(rows)==112 and len(rows)<=128)
    check("positive_68",sum(x["expect"]["ok"] for x in rows)==68)
    check("negative_44",sum(not x["expect"]["ok"] for x in rows)==44)
    check("unique_id",len({x["id"] for x in rows})==112)
    check("roster_exact_order",[(r["ordinal"],r["id"],r["expect"]) for r in roster["order"]]
        ==[(i+1,r["id"],r["expect"]) for i,r in enumerate(rows)])
    check("fixed_id_order",[r["id"] for r in rows]
        ==["P%03d"%i for i in range(1,69)]+["N%03d"%i for i in range(1,45)])
    positives=rows[:68]
    check("both_baselines_34_each",sum(r["arguments"]["baseline"]==0 for r in positives)==34
        and sum(r["arguments"]["baseline"]==1 for r in positives)==34)
    both_costs=sum(all(r["arguments"][k]["wire_type"]=="tuple"
        for k in ("screen_cost_upper","switch_cost_upper")) for r in positives)
    check("42_cost_26_missing",both_costs==42 and len(positives)-both_costs==26)
    for row in positives:
        for k in ("screen_cost_upper","switch_cost_upper"):
            wire=row["arguments"][k]
            if wire["wire_type"]=="tuple":
                n,d=wire["items"]
                check(row["id"]+":"+k+":legal_256bit",type(n) is int and type(d) is int
                    and n>=0 and d>0 and n.bit_length()<=256 and d.bit_length()<=256)
    check("reference_340_positions_1360_terms",68*5==340 and 68*5*2*2==1360)
    reference_ast=ast.parse((ROOT/REFERENCE).read_bytes())
    check("reference_no_candidate_import",all(not isinstance(n,(ast.Import,ast.ImportFrom))
        or "conditional_baseline_guard" not in ast.dump(n) for n in ast.walk(reference_ast)))
    check("reference_no_candidate_entry_name",b"propose_override_source_only" not in (ROOT/REFERENCE).read_bytes())
    check("single_CPU_available",0 in os.sched_getaffinity(0))
    python=Path(sys.executable).resolve()
    python_raw=python.read_bytes()
    interpreter={"path":str(python),"bytes":len(python_raw),"sha256":sha(python_raw)}
    check("frozen_interpreter",interpreter=={
      "path":"/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12",
      "bytes":13363368,"sha256":"ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796"})
    limits={"address_space_per_process_bytes":536870912,"child_cpu_soft_seconds":10,
      "child_cpu_hard_seconds":12,"controller_cpu_soft_seconds":10,
      "controller_cpu_hard_seconds":12,"aggregate_cpu_postcheck_seconds":10,
      "child_wall_seconds":20,"outer_wall_seconds":30,"termination_grace_seconds":1,
      "kill_reap_grace_seconds":2,"single_file_bytes":16777216,
      "directory_postwrite_acceptance_bytes":16777216}
    child_outputs=["SEALED_INPUTS.json","CANDIDATE_OUTPUTS.jsonl","CANDIDATE_SEAL.json",
                   "REFERENCE_RECORDS.jsonl","QUALIFICATION_RESULT.json"]
    parent_outputs=["INTENT.json","INPUTS_BEFORE.json","STDOUT.txt","STDERR.txt",
      "INPUTS_AFTER.json","SUPERVISOR_RESULT.json","FINAL_EVENT.json","POST_FINAL_OBSERVATION.json"]
    plan_path=str(ROOT/"control/PLAN_V1.json")
    prefix=[str(python),"-I","-B",str(ROOT/QUALIFIER),"--plan",plan_path,"--plan-sha256"]
    plan={"schema":"a053.conditional-guard.finite-plan.v1","attempt":ATTEMPT,
      "status_at_freeze":"SOURCE_ONLY_NOT_IMPORTED_OR_EXECUTED",
      "root":str(ROOT),"candidate":CANDIDATE,"reference":REFERENCE,
      "qualifier":QUALIFIER,"supervisor":SUPERVISOR,
      "inputs":"control/FIXED_INPUTS_V1.json","roster":"control/CALL_ROSTER_V1.json",
      "output_namespace":"first_run_v1","candidate_initializations":1,
      "candidate_public_calls":112,"positive_cases":68,"negative_cases":44,
      "reference_initializations":1,"reference_calls_to_candidate":0,
      "reference_expected":{"records":112,"positive_records":68,"negative_records":44,
        "probability_points":340,"state_loss_terms":1360,"candidate_calls":0,
        "cost_records":42,"missing_cost_records":26},
      "reference_fraction_bits_cap":4096,"candidate_valid_cost_integer_bits_cap":256,
      "reference_point_positions":["lo","hi","(2lo+hi)/3","(lo+2hi)/3","(lo+hi)/2"],
      "point_positions_are_not_statistical_samples":True,
      "frozen_files":frozen,"interpreter":interpreter,
      "cpu_affinity":[0],"limits":limits,
      "child_argv_prefix":prefix,
      "child_argv_last_argument":"actual plan SHA256 supplied externally; avoids self-referential hash",
      "child_outputs":child_outputs,"normal_outputs":parent_outputs+child_outputs,
      "optional_failure_outputs":["CHILD_FAILURE.json"],
      "normal_output_file_count":13,
      "run_order":["seal exact inputs","one candidate initialization and at most112 calls",
                   "seal original candidate outputs","one independent reference initialization",
                   "verify sealed outputs once","source identities after","owned reap and terminal gates"],
      "failure_policy":"Stop at first unexpected candidate or reference fact; preserve partial output; no retry/new identity",
      "new_labels":0,"new_scientific_samples":0,"old_heldout_rows":0,"old_panel_calls":0,
      "MIB1_calls":0,"rebind_calls":0,"model_calls":0,"network_calls":0,"native_git_calls":0,
      "ordinary_actions":0,"external_truth_authenticated":False,
      "candidate_SOURCE_ONLY_bytes_and_flags_preserved":True,
      "library_before_execution_required":True}
    plan_pin=save("control/PLAN_V1.json",plan)
    argv=[str(python),"-I","-B",str(ROOT/SUPERVISOR),"--plan",plan_path,
          "--plan-sha256",plan_pin["sha256"]]
    arguments={"schema":"a053.conditional-guard.exact-execution-arguments.v1",
        "attempt":ATTEMPT,"argv":argv,"cwd":str(ROOT),"one_execution":True,
        "plan_pin":plan_pin,"yield_time_ms":1000,"max_output_tokens":6000}
    args_pin=save("control/EXECUTION_ARGUMENTS_V1.json",arguments)
    receipt={"schema":"a053.conditional-guard.metadata-freeze.v1",
        "passed":all(x["pass"] for x in CHECKS),"checks":CHECKS,
        "candidate_imports":0,"candidate_calls":0,"reference_imports":0,
        "reference_probability_evaluations":0,"source_AST_only":True,
        "plan_pin":plan_pin,"arguments_pin":args_pin,"frozen_input_count":len(frozen),
        "frozen_input_bytes":sum(x["bytes"] for x in frozen),
        "output_namespace_absent":not (ROOT/"first_run_v1").exists()}
    receipt_pin=save("control/METADATA_FREEZE_RECEIPT_V1.json",receipt)
    print(json.dumps({"plan":plan_pin,"arguments":args_pin,"receipt":receipt_pin,
        "checks":len(CHECKS),"failed":sum(not x["pass"] for x in CHECKS),
        "candidate_calls":0,"reference_calls":0,"frozen_inputs":len(frozen)}))
if __name__=="__main__":main()
