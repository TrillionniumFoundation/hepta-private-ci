"""Stdlib readback of actual R5 artifacts; no model, evaluator or inverse imports."""
from copy import deepcopy
from decimal import Decimal
import math
from common import read,decoded,identity,canonical,exact_namespace,SPEC,SPEC_PIN,ENTRY,FREEZE_SHA,GENERATION

AXES = ("dense_macs","neural_calls","events","output_bytes")
CAPS = dict(dense_macs=7518720,neural_calls=30,events=1428,output_bytes=156864)


def finite_number(value):
    if type(value) not in (int,float) or not math.isfinite(value):
        raise ValueError("finite measured scalar")
    return value


def semantic_value(value):
    copy = deepcopy(value)
    copy["evaluation"].pop("host_seconds")
    copy["response"]["evaluation_digest"]=identity(canonical(copy["evaluation"]))["sha256"]
    return copy


def numeric(value):
    if (value["schema"]!="hepta.content-dominance-value.v1" or value["authority"]!="DENY_ALL"
            or value["setup_fee_ticks"]!=1302547 or value["uncomputed_plan_values_omitted"] is not True
            or value["generated_prefix_conditioning"] is not False
            or value["pending_survival_observation"] is not False):
        raise ValueError("new R5 response and fixed setup identity")
    ev=value["evaluation"]; n=ev["numerical"]
    if (ev["source_generation"]!=GENERATION or ev["owner_commit_eligible"] is not False
            or ev["authority"]!="DENY_ALL" or ev["future_target_access"] is not False
            or ev["production_adoption"] is not False
            or any(type(n[k]) is not int for k in ("precision","completed_roots","residual_evaluations"))
            or (n["precision"],n["completed_roots"],n["residual_evaluations"])!=(90,9,2547)
            or len(n["roots"])!=9 or ev["setup_fee_ticks"]!=1302547
            or n["numerical_certified_interval"] is not None):
        raise ValueError("retained nine-root contract; no inherited native certificate")
    for row in n["roots"]:
        if type(row["iterations"]) is not int or row["iterations"]!=280:
            raise ValueError("fixed 280 iterations")
        for key in ("value","argument","residual"):
            if type(row[key]) is not str or len(row[key])>256 or not Decimal(row[key]).is_finite():
                raise ValueError("finite retained Decimal word")
        if (not Decimal(-4)<=Decimal(row["value"])<=0
                or not Decimal(-4)<=Decimal(row["argument"])<=0
                or not 0<=Decimal(row["residual"])<=Decimal("1e-70")):
            raise ValueError("root domain or residual")
    if (value["selected_generation_value"]!=n["roots"][7]["value"]
            or value["full_setup_ndu_value"]!=n["roots"][8]["value"]
            or ev["selected_generation_value"]!=value["selected_generation_value"]
            or ev["full_setup_ndu_value"]!=value["full_setup_ndu_value"]
            or finite_number(ev["host_seconds"])<0):
        raise ValueError("complete stored response values and measured time")
    witness=value["law_witness"]
    if (witness["schema"]!="hepta.committed-paired-cell-witness.v1"
            or not 1<=len(witness["rows"])<=21
            or value["response"]["witness_digest"]!=identity(canonical(witness))["sha256"]
            or value["response"]["evaluation_digest"]!=identity(canonical(ev))["sha256"]):
        raise ValueError("original paired witness/evaluation response binding")
    return len(witness["rows"])


def output_bytes(path,record):
    raw=read(path,{k:record[k] for k in ("bytes","sha256")},maximum=52288)
    offset=0
    for entry in record["entries"]:
        size=3136 if entry["kind"]=="image" else 12288
        if (entry["kind"] not in ("image","video") or entry["offset"]!=offset or entry["bytes"]!=size
                or identity(raw[offset:offset+size])!={k:entry[k] for k in ("bytes","sha256")}):
            raise ValueError("actual retained output member bytes")
        offset+=size
    if offset!=len(raw):
        raise ValueError("complete outbox byte coverage")
    return identity(raw)


def case(directory):
    result=decoded(read(directory/"RESULT.json"))
    value=decoded(read(directory/"PAID_VALUE.json"))
    if (result["schema"]!="hepta.content-dominance-case.v1" or result["passed"] is not True
            or result["value"]!=value or result["model_parameters_and_flags_unchanged"] is not True
            or result["external_delivery_acknowledged"] is not False or result["replay_new_neural_calls"]!=0):
        raise ValueError("actual case result and its unmodified original paid value")
    support=numeric(value)
    owner=result["owner"]; operations=owner["operations"]
    total={a:sum(o["ticket"]["cost"][a] for o in operations) for a in AXES}
    if (any(o["outcome"] not in ("succeeded","stopped") for o in operations)
            or owner["run"]["used_operations"]!=len(operations) or total!=result["actual_physical"]
            or owner["run"]["remaining"]!={a:owner["run"]["initial"][a]-total[a] for a in AXES}
            or any(result["suffix_hooks"][a]+result["prefix_hooks"][a]!=total[a] for a in AXES[:3])):
        raise ValueError("paid operations, balances and actual hook conservation")
    prices=value["evaluation"]["evaluation_objective"]["original_prices"]
    fees=[]
    for slot,row in enumerate(result["cost_records"]):
        if row["slot"]!=slot:
            raise ValueError("ordered eight slot costs")
        cost={a:sum(o["ticket"]["cost"][a] for o in row["operations"]) for a in AXES}
        fee=sum(cost[a]*p for a,p in zip(AXES,prices["resource_ticks_per_unit"]))
        fee+=len(row["operations"])*prices["owner_operation_ticks"]
        fee+=len(row.get("cleanup_close_operations",[]))*prices["owner_operation_ticks"]
        if cost!=row["physical_cost"] or fee!=row["fee_rate_ticks"]:
            raise ValueError("actual per-slot declared fee")
        fees.append(fee)
    if (len(fees)!=8 or fees!=result["stage_fee_ticks"]
            or fees!=[s["fee_rate_ticks"] for s in value["selected_plan"]["steps"]]
            or any(r["results"]!=[True,False] for r in result["acknowledgements"])):
        raise ValueError("selected schedule, actual fees and local acknowledgement")
    output=result["output"]
    plan=value["selected_plan"]
    frames=([( "image",3)] if plan["image"] else [])+[("video",4+i) for i in range(plan["video"])]
    if [(r["kind"],r["frame"]) for r in output["entries"]]!=frames:
        raise ValueError("actual retained frames follow selected original target indices")
    output_bytes(directory/"private"/"outputs.bin",output)
    output_bytes(directory/"private"/"replay.bin",output)
    if output["bytes"]!=total["output_bytes"] or result["replay_bytes"]!=output["bytes"]:
        raise ValueError("physical output accounting")
    paid_raw=read(directory/"PAID_WORK_RECEIPT.json")
    paid=decoded(paid_raw); record=paid["record"]
    if (paid["record_digest"]!=identity(canonical(record))["sha256"]
            or result["committed_paid_work_receipt"]!=record
            or decoded(result["controller"]["paid_work_receipt_json"])!=record
            or result["controller"]["content_response_receipt"]!=paid["receipt"]
            or record["past_query_read_attempts"]!=2 or record["past_query_read_completions"]!=2
            or len(record["past_query_host_seconds"])!=2
            or any(finite_number(x)<0 for x in record["past_query_host_seconds"])):
        raise ValueError("same committed two-read receipt including original measured times")
    return result,dict(support_atoms=support,selected_key=value["selected_key"],
        selected_generation_value=value["selected_generation_value"],full_setup_ndu_value=value["full_setup_ndu_value"],
        actual_physical=total,paid_work_original_identity=identity(paid_raw),
        private_output_bytes_verified=True,private_original_response_preserved=True)


def review(root,plan):
    environment=plan["environment"]
    qualification=decoded(read(root/"QUALIFICATION.json"))
    entry=decoded(read(root/"ENTRY_RECEIPT_full.json"))
    if (qualification["schema"]!="hepta.content-dominance-qualification.v1"
            or qualification["mode"]!="full" or qualification["passed"] is not True
            or qualification["execution_complete"] is not True
            or entry.get("passed") is not True or entry.get("execution_complete") is not True
            or any(entry.get(k)!=v for k,v in qualification.items())
            or not 0<=finite_number(entry["entry_seconds"])<=240):
        raise ValueError("completed original R5 full entry")
    observed=qualification["environment"]
    if (tuple(observed[k] for k in ("python","torch","numpy"))!=tuple(environment[k] for k in ("python","torch","numpy"))
            or (observed["threads"],observed["interop"],observed["affinity_count"])!=(1,1,1)
            or observed["as_bytes"]!=[16*1024**3]*2):
        raise ValueError("actual exact CPU scientific environment")
    cases=[]; summaries=[]
    for name in ("normal_0","normal_1","recovery"):
        result,summary=case(root/name); cases.append(result); summaries.append(dict(name=name,**summary))
        if name!="recovery":
            boundary_checks=decoded(read(root/name/"BOUNDARY_REJECTIONS.json"))
            if (boundary_checks["passed"] is not True or boundary_checks["cases"]!=27
                    or len(boundary_checks["rows"])!=27 or len({r["case"] for r in boundary_checks["rows"]})!=27
                    or any(r["rejected"] is not True for r in boundary_checks["rows"])
                    or boundary_checks["model_calls"]!=0 or boundary_checks["new_roots"]!=0
                    or boundary_checks["owner_unchanged"] is not True):
                raise ValueError("all 27 original boundary rejection cases")
    normal,second,restored=cases
    boundary=decoded(read(root/"recovery"/"CRASH_BOUNDARY.json"))
    gate=decoded(read(root/"recovery"/"RESTORE_GATE.json"))
    paid_pin=identity(read(root/"recovery"/"PAID_WORK_RECEIPT.json"))
    if (boundary["db_slot"]!=2 or boundary["local_slot"]!=1 or boundary["exit_code"]!=77
            or boundary["prefix_output"]["bytes"]!=15424
            or boundary["physical"]!=dict(dense_macs=1271296,neural_calls=4,events=284)
            or boundary["value"]!=restored["value"] or boundary["paid_work_artifact"]!=paid_pin
            or boundary["paid_work_receipt"]!=restored["committed_paid_work_receipt"]
            or boundary["prefix_output"]["entries"]!=normal["output"]["entries"][:2]):
        raise ValueError("first committed output boundary and original full response")
    for name in ("prefix_before_exit.bin","prefix_after_restore.bin"):
        output_bytes(root/"recovery"/"private"/name,boundary["prefix_output"])
    if (set(gate["before"])!={"controller","decision","image","video"} or set(gate["before"])!=set(gate["after"])
            or any(gate[k] is not True for k in ("all_four_epochs_incremented","semantic_state_unchanged",
                "committed_prefix_output_replayed","paid_work_receipt_preserved"))
            or gate["raw_files_supplied"] is not False or gate["predictor_available"] is not False
            or gate["prefix_replay_new_neural_calls"]!=0):
        raise ValueError("new-process restore gates")
    for name,before in gate["before"].items():
        after=gate["after"][name]
        if after["epoch"]!=before["epoch"]+1 or any(before[k]!=after[k] for k in
                ("revision","state_digest","status","binding","pending_operation")):
            raise ValueError("actual whole-portfolio epoch mapping")
    if (canonical(semantic_value(normal["value"]))!=canonical(semantic_value(restored["value"]))
            or any(normal[k]!=restored[k] for k in ("output","actual_physical","stage_fee_ticks"))
            or any(normal["member_state_digests"][k]!=restored["member_state_digests"][k] for k in ("image","video"))
            or any(normal["owner"]["run"][k]!=restored["owner"]["run"][k] for k in ("used_operations","remaining"))
            or restored["predictor_attempts_this_process"]!=0
            or any(restored["raw_attempts"].values()) or any(restored["raw_returns"].values())):
        raise ValueError("recovered semantics without repeated raw reads or prediction")
    histories=[normal["predictor_history"][0],second["predictor_history"][0],boundary["predictor_history"][0]]
    if any(h["completed"] is not True or h["completed_roots"]!=9 or h["residual_evaluations"]!=2547
            or h["automatic_retry"] is not False or h["full_scan_fallback"] is not False for h in histories):
        raise ValueError("three paid nine-root histories")
    total={a:sum(c["actual_physical"][a] for c in cases) for a in AXES}
    if (total!=qualification["actual_physical"] or qualification["physical_caps"]!=CAPS
            or any(total[a]>CAPS[a] for a in AXES) or qualification["completed_roots"]!=27
            or qualification["residual_evaluations"]!=7641
            or not all(v is True for v in qualification["recovery_checks"].values())):
        raise ValueError("aggregate original qualification work")
    children={}
    spec=decoded(read(root.parent/"source"/SPEC,SPEC_PIN))
    restore_expected={name[len("policy/"):]:pin for name,pin in spec["files"].items()
        if name=="policy/POLICY_MANIFEST.json" or name.startswith("policy/model_assets/")}
    fresh=root/"private"/"restore_policy"
    if not exact_namespace(fresh,restore_expected)["matches_expected"]:
        raise ValueError("restore input namespace excludes raw image/past/bank")
    for name,pin in restore_expected.items():
        read(fresh/name,pin)
    for name,returncode in (("crash",77),("resume",0)):
        receipt=decoded(read(root/"private"/(name+".receipt.json")))
        argv=[plan["python"],"-B",str(root.parent/"source"/ENTRY),"--mode",name,
            "--freeze-sha256",FREEZE_SHA,"--output",str(root/"recovery")]
        argv += ["--inputs",str(root.parent/"private_inputs")] if name=="crash" else ["--restore-policy",str(fresh)]
        if (receipt["returncode"]!=returncode or receipt["spawn_attempted"] is not True
                or receipt["timed_out"] is not False or receipt["retention_errors"]
                or receipt["argv"]!=argv or not 0<=finite_number(receipt["elapsed_seconds"])<=125):
            raise ValueError("actual bounded child receipt")
        for stream in ("stdout","stderr"):
            leaf=name+"."+stream+".log"
            read(root/"private"/leaf,receipt[leaf],maximum=4*1024**2,empty=True)
        children[name]=dict(pid=receipt["pid"],returncode=returncode,elapsed_seconds=receipt["elapsed_seconds"])
    if children["crash"]["pid"]==children["resume"]["pid"]:
        raise ValueError("independent OS recovery process")
    return dict(schema="hepta.r5.outer-readback.v1",passed=True,
        scientific_freeze_sha256=FREEZE_SHA,qualification_identity=identity(read(root/"QUALIFICATION.json")),
        cases=summaries,actual_physical=total,completed_roots=27,residual_evaluations=7641,
        children=children,first_output_crash_bytes=15424,
        original_full_own_value_and_receipts_preserved=True,private_output_bytes_checked_on_execution_host=True,
        public_projection_not_used_for_validation_or_authorization=True,
        same_cell_self_exclusion_does_not_demonstrate_cross_cell_feedback=True,
        selected_keys_differ=normal["value"]["selected_key"]!=second["value"]["selected_key"],
        model_quality_improvement_claim=False,wrapper_new_model_calls=0,wrapper_new_inverse_solves=0)
