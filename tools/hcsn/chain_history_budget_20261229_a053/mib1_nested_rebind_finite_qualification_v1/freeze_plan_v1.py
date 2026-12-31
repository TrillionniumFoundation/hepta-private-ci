"""Metadata-only final plan freeze. Does not import candidate/reference/runner."""
import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent

def pin(path):
    raw=path.read_bytes()
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def write(name,value):
    with (ROOT/name).open("x",encoding="utf-8") as stream:
        json.dump(value,stream,ensure_ascii=True,sort_keys=True,indent=2)
        stream.write("\n")

def main():
    old=(ROOT/"history/PROPOSED_ACCEPTANCE_PLAN_V1_ZH.md").read_text()
    new=(ROOT/"PROPOSED_ACCEPTANCE_PLAN_V1R1_ZH.md").read_text()
    with (ROOT/"ACCEPTANCE_PLAN_FROM_V1.diff").open("x") as stream:
        stream.write("".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
            fromfile="history/PROPOSED_ACCEPTANCE_PLAN_V1_ZH.md",
            tofile="PROPOSED_ACCEPTANCE_PLAN_V1R1_ZH.md")))
    names=[
        "candidate/mib1_rebind_v1/rebind.py","candidate/mib1_rebind_v1/fixed_mib1.py",
        "candidate/mib1_rebind_v1/__init__.py",
        "NESTED_REBIND_PROOF_AND_SCOPE_V1_ZH.md","CONSUMER_COMPARE_AND_COMMIT_BOUNDARY_V1_ZH.md",
        "history/PROPOSED_ACCEPTANCE_PLAN_V1_ZH.md","PROPOSED_ACCEPTANCE_PLAN_V1R1_ZH.md",
        "ACCEPTANCE_PLAN_FROM_V1.diff","history/STATIC_SOURCE_REVIEW_V1.json",
        "history/SOURCE_ONLY_MANIFEST_V1.json","history/SOURCE_ONLY_LIBRARY_CREATE.original.json",
        "independent_rebind_reference_v1.py","qualify_nested_rebind_v1.py",
        "run_rebind_qualification_supervised_v1.py","owned_children_v3.py",
        "history/run_labeled_qualification_supervised_v1.py","SUPERVISOR_FROM_LABELED_V1.diff",
        "freeze_inputs_v1.py","freeze_plan_v1.py","QUALIFICATION_INPUTS_V1.json",
        "EXACT_CALL_LEDGER_V1.json","fixtures/P08_MAX_HISTORY.bin",
        "fixtures/R21_TOO_LONG_HISTORY.bin","PREPARATION_SCOPE_V1.json","README_REVIEW_V1_ZH.md"]
    pins={name:pin(ROOT/name) for name in names}
    checks=[]
    def check(name,condition):
        checks.append({"name":name,"pass":condition is True})
        if condition is not True:
            raise AssertionError(name)
    check("original_rebind_9510B",pins[names[0]]=={"bytes":9510,
        "sha256":"b2120304ab6b821eaf72c2d1b3dc1a305d499a0354ad9782d5bb0ad128576b3d"})
    check("original_MIB1",pins[names[1]]=={"bytes":4387,
        "sha256":"20418e7606520fb0dfba994288b8578051c4669c6e20a67baaf26609df7551a5"})
    check("original_7700B_acceptance_preserved",
        pins["history/PROPOSED_ACCEPTANCE_PLAN_V1_ZH.md"]=={"bytes":7700,
        "sha256":"3bc45ad32c3ed4250fab258fdccf6e5cbef5308775f197cd80933c892211fdfc"})
    check("unchanged_owned_helper",pins["owned_children_v3.py"]=={"bytes":5498,
        "sha256":"caf326ebfb4934435a572a2e190b1e1c1117d5744ecd7fd59e8a14578839835c"})
    trees={}
    for name in names:
        if name.endswith(".py"):
            trees[name]=ast.parse((ROOT/name).read_bytes(),filename=name)
            check("syntax_only_"+name,True)
    reference=trees["independent_rebind_reference_v1.py"]
    imports=[n.module for n in ast.walk(reference) if isinstance(n,ast.ImportFrom)]
    check("reference_only_Fraction_import",imports==["fractions"]
          and not any(isinstance(n,ast.Import) for n in ast.walk(reference)))
    calls={n.func.id for n in ast.walk(reference) if isinstance(n,ast.Call)
           and isinstance(n.func,ast.Name)}
    check("reference_no_candidate_codec_or_ratio",
        not (calls&{"MarkovParameterBoxState","ratio_bounds",
                    "propose_nested_rebind_source_only_v1","validate_snapshot"}))
    check("reference_no_while_or_hidden_path_search",
          not any(isinstance(n,ast.While) for n in ast.walk(reference)))
    check("no_long_replay_source_literal",
          "range(65536)" not in (ROOT/"independent_rebind_reference_v1.py").read_text()
          and "range(65536)" not in (ROOT/"qualify_nested_rebind_v1.py").read_text())
    data=json.loads((ROOT/"QUALIFICATION_INPUTS_V1.json").read_bytes())
    ledger=json.loads((ROOT/"EXACT_CALL_LEDGER_V1.json").read_bytes())
    ids=(["P%02d"%i for i in range(9)]+["K00","S00"]+
         ["R%02d"%i for i in range(41)]+
         ["C%02d_%02d"%(i,j) for i in range(4) for j in range(1,5)])
    check("all_68_fixed_ids",data["record_ids"]==ids and len(set(ids))==68)
    check("value_order", [r["id"] for r in data["cases"]]==ids[:52])
    check("nine_positive_one_chain_one_semantic_41_negative",
          [r["expect"]["ok"] for r in data["cases"]]==[True]*11+[False]*41)
    check("19_constructor_22_entry_rejections",
          sum(not r["expect"]["ok"] and r["expect"]["phase"]!="entry" for r in data["cases"])==19
          and sum(not r["expect"]["ok"] and r["expect"]["phase"]=="entry" for r in data["cases"])==22)
    by_id={row["id"]:row for row in data["cases"]}
    for ident in ("R11","R12"):
        row=by_id[ident]
        a,b,c,d=row["current"]["box"]
        pl,pu,hl,hu=row["new_box"]["items"]
        check(ident+"_legal_domain_non_nested",
            1<=pl<=pu<65536 and 0<=hl<=hu<=65536
            and (c,d)==(4096,61440) and not (a<=pl<=pu<=b and c<=hl<=hu<=d))
    check("legal_max_history_full_bytes",
        (ROOT/"fixtures/P08_MAX_HISTORY.bin").read_bytes()==b"+-"*32768
        and by_id["P08"]["current"]["cursor"]==65536
        and by_id["P08"]["current"]["box"][:2]==[32768,32768])
    check("one_over_cap_history", (ROOT/"fixtures/R21_TOO_LONG_HISTORY.bin").read_bytes()==b"+"*65537)
    check("decimal_u64_transport",by_id["P06"]["current"]["generation"]==str((1<<64)-2)
          and by_id["R29"]["current"]["generation"]==str((1<<64)-1))
    expected_profile={"history_constructor":53,"history_validator":181,
        "snapshot_constructor":62,"snapshot_validator":128,"premises_constructor":38,
        "premises_validator":64,"proposal_constructor":11,"rebind_entry":33,
        "mib1_loads":135,"mib1_constructor":175,"mib1_post_init":175,"mib1_dumps":43,
        "mib1_initial":0,"mib1_step":32,"ratio_bounds":64,"decision":48,
        "choose_or_keep":32,"rejection_constructor":41}
    actual_sum={key:sum(r["calls"][key] for r in ledger["records"]) for key in expected_profile}
    check("complete_static_per_record_call_sum",
          actual_sum==ledger["totals"]==data["expected"]["candidate_profile"]==expected_profile
          and [r["id"] for r in ledger["records"]]==ids)
    check("21_reference_updates_from_authored_short_prefixes",
          1+sum(len(by_id[t["from"]]["current"]["prefix"]["ascii"])+len(t["suffix"])
                for t in data["continuations"])==21)
    check("four_fixed_non_grid_parameters",
        all((65536*t["true_p"][0])%t["true_p"][1]!=0
            and (65536*t["true_h"][0])%t["true_h"][1]!=0
            for t in data["continuations"]))
    for name,expected in data["fixtures"].items():
        check("prefix_pin_"+name,pins[name]==expected)
    check("no_output_namespace",not os.path.lexists(ROOT/"first_run_v1"))
    check("preparation_less_than_1MiB",sum(p["bytes"] for p in pins.values())<1048576)
    check("all_frozen_files_regular",all((ROOT/n).is_file() and not (ROOT/n).is_symlink() for n in names))
    interpreter=Path(sys.executable).resolve()
    interpreter_record={"path":str(interpreter),**pin(interpreter),"version":sys.version}
    output=ROOT/"first_run_v1"
    runtime={"value_records":52,"accepted_proposals":11,"expected_rejections":41,
        "constructor_rejections":19,"entry_rejections":22,"semantic_noncoverage_records":1,
        "continuation_records":16,"candidate_records":68,"candidate_imports":1,
        "reference_imports":1,"reference_records":68}
    plan={"schema":"a053.mib1-rebind.qualification-plan.v1",
        "attempt":"a053-mib1-nested-rebind-finite-qualification-v1",
        "status_at_freeze":"SOURCE_ONLY_REQUIRES_SEPARATE_EXECUTION_APPROVAL",
        "input_root":str(ROOT),"output_root":str(output),"child_output":str(output/"child"),
        "inputs":pins,"interpreter":interpreter_record,"expected":data["expected"],
        "expected_runtime_counts":runtime,"case_ids":ids,
        "candidate_launches":1,"retries":0,
        "child_argv_without_plan_hash":[str(interpreter),"-I","-B",
            str(ROOT/"qualify_nested_rebind_v1.py"),"--plan",str(ROOT/"RUN_PLAN_V1.json"),
            "--plan-sha256"],
        "child_environment":{"LANG":"C","LC_ALL":"C","TZ":"UTC"},
        "limits":{"child_as_bytes":536870912,"child_cpu_seconds":[30,35],
            "child_work_seconds":42,"child_wall_seconds":45,"supervisor_wall_seconds":60,
            "supervisor_as_bytes_after_spawn":134217728,"supervisor_cpu_seconds_after_spawn":[10,12],
            "file_bytes":1048576,"candidate_records_bytes":262144,"reference_records_bytes":1048576,
            "child_output_bytes":2097152,"collected_original_bytes":3145728,
            "total_output_bytes":4194304,"preparation_plus_output_bytes":5242880,
            "reference_integer_bits":4096,"one_shared_logical_cpu":True,
            "owned_cleanup_seconds":[2,5],"external_tool_observation_seconds":90,
            "memory_scope":"per-process RLIMIT_AS; child512MiB and parent128MiB, not aggregate cgroup quota"},
        "child_outputs":["INPUT_SEAL.json","CANDIDATE_RECORDS.original.jsonl","CANDIDATE_SEAL.json",
            "REFERENCE_RECORDS.original.jsonl","REFERENCE_SUMMARY.json","RESULT.json","FINAL_EVENT.json"],
        "controller_outputs":["INTENT.json","CHILD.stdout","CHILD.stderr","RESULT.json","FINAL_EVENT.json"],
        "source_order":"input seals -> candidate value/step originals -> full seal -> independent reference import",
        "reference_method":"two-state unnormalized Fraction law from original authored prefixes; independent byte codec",
        "actual_labeled_samples":None,"external_calibration_data":None,
        "external_premises_authenticated":False,"parameter_coverage_verified":False,
        "ordinary_consumer_calls":0,"consumer_commit_performed":False,"old_panel_reruns":0,
        "long_history_filter_updates":0,"H_calls":0,"model_calls":0,
        "qualifies_only":["fixed conditional value interface","specific authored all-model inclusion lemmas",
                         "same-history nested replacement","finite declared rejection and exact call accounting"],
        "does_not_qualify":["real parameter calibration","label authenticity","real consumed history",
            "ordinary consumer atomic commit","prediction gain","B05/Owner/consensus completion"],
        "on_failure":"preserve first unexpected outcome and partial originals; no retries or budget changes"}
    write("RUN_PLAN_V1.json",plan)
    plan_pin=pin(ROOT/"RUN_PLAN_V1.json")
    argv=[str(interpreter),"-I","-B",str(ROOT/"run_rebind_qualification_supervised_v1.py"),
          "--plan",str(ROOT/"RUN_PLAN_V1.json"),"--plan-sha256",plan_pin["sha256"]]
    write("EXECUTION_ARGUMENTS_V1.json",{"argv":argv,"cwd":str(ROOT),
        "external_observation_seconds":90,"execute_only_after_separate_parent_approval":True})
    write("METADATA_FREEZE_REVIEW_V1.json",{"schema":"a053.mib1-rebind.metadata-freeze.v1",
        "checks":checks,"all_passed":all(x["pass"] for x in checks),"plan_pin":plan_pin,
        "interpreter":interpreter_record,"candidate_imports":0,"candidate_calls":0,
        "reference_imports":0,"reference_weight_updates":0,"metadata_only":True})
    write("FROZEN_MANIFEST_V1.json",{"schema":"a053.mib1-rebind.frozen-manifest.v1",
        "status":"SOURCE_ONLY_NO_EXECUTION","inputs":pins,"plan_pin":plan_pin,
        "execution_arguments_pin":pin(ROOT/"EXECUTION_ARGUMENTS_V1.json"),
        "metadata_review_pin":pin(ROOT/"METADATA_FREEZE_REVIEW_V1.json")})
    print(json.dumps({"metadata_only":True,"checks":len(checks),"plan_pin":plan_pin,
        "candidate_calls":0,"reference_weight_updates":0}))

if __name__=="__main__":
    main()

