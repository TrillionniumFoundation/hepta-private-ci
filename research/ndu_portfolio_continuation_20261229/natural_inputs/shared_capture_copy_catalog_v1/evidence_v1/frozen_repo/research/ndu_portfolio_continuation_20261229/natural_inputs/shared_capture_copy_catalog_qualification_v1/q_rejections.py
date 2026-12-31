"""Post-seal pure interface mutants; no model or native calls are made here."""
import copy
from dataclasses import asdict
from pathlib import Path

from durable_state_v1.budget_types import Binding
from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator
from shared_capture_conditional_selector_v1.portfolio_catalog import PaidQuery
from shared_capture_conditional_selector_v1.conditional_values import parse_group
from shared_capture_copy_catalog_v1.copy_selector import next_plan_step
from shared_capture_copy_catalog_v1.copy_decision import CopyPaidDecisionAdapter
from shared_capture_conditional_selector_v1.return_contract import digest, canonical
from .q_io import write, decoded
from .q_contract import CORE_SOURCE_SHA

def run_rejections(bank_value, bank_pins, actual, saved_value, group, raw_output, observe, directory):
    directory=Path(directory);directory.mkdir(mode=0o700)
    records=[]
    def reject(name, candidate, call, expected_error=None):
        before=decoded(canonical(observe()));write(directory/(name+".input"),candidate if type(candidate) is bytes else canonical(candidate),raw=True)
        error=None
        try: call()
        except (ValueError,TypeError,StopIteration) as caught:
            error={"type":type(caught).__name__,"message":str(caught)[:1024]}
        after=decoded(canonical(observe()))
        row=dict(name=name,error=error,before=before,after=after,
            unchanged=canonical(before)==canonical(after),passed=error is not None and canonical(before)==canonical(after)
                and (expected_error is None or error["message"]==expected_error))
        records.append(row);write(directory/(str(len(records)).zfill(2)+"_"+name+".json"),row)
        if not row["passed"]: raise ValueError("rejection failed: "+name)

    params=[bank_pins[k] for k in ("model_generation","collector_sha","scorer_sha","contract_sha")]
    for name,edit in (
        ("bank_split",lambda b:b["rows"][0].__setitem__("split","validation")),
        ("bank_duplicate",lambda b:b["rows"].__setitem__(1,copy.deepcopy(b["rows"][0]))),
        ("bank_model",lambda b:b.__setitem__("model_family_generation","0"*64)),
        ("bank_dataset",lambda b:b.__setitem__("dataset_manifest_sha256","0"*64)),
        ("bank_collector",lambda b:b.__setitem__("collector_source_freeze_sha256","0"*64)),
        ("bank_scorer",lambda b:b.__setitem__("scorer_source_freeze_sha256","0"*64)),
        ("bank_contract",lambda b:b.__setitem__("contract_source_sha256","0"*64))):
        b=copy.deepcopy(bank_value);edit(b)
        reject(name,b,lambda b=b:EmpiricalCellEstimator(b,*params))
    # Explicit pure synthetic-metadata fixture, never submitted as an actual bank or paid query.
    empty_fixture=copy.deepcopy(bank_value)
    for row in empty_fixture["rows"]:
        row["features"]={"last_rgb_sum":0,"temporal_abs_sum":0,"cell":0}
    query_features={"last_rgb_sum":0,"temporal_abs_sum":73728,"cell":1}
    reject("unsupported_empty_cell",dict(fixture_type="synthetic_metadata_only",
        not_actual_capture_evidence=True,bank=empty_fixture,query_features=query_features),
        lambda:EmpiricalCellEstimator(empty_fixture,*params).condition("outside-capture",query_features),
        expected_error="unsupported condition: no train capture after self-exclusion")
    original=dict(saved_value["query"]);original["remaining"]=tuple(original["remaining"])
    for name,field,value in (
        ("query_future","future_targets_exposed",True),
        ("query_remaining","remaining",(-1,*original["remaining"][1:])),
        ("query_operations","used_operations_post_admit",2),
        ("query_quota","maximum_operations",31),
        ("query_identity","owner_anchor_digest","bad")):
        q=copy.deepcopy(original);q[field]=value
        reject(name,q,lambda q=q:PaidQuery(**q))
    b=Binding(**actual["bindings"]["members"]["decision"])
    adapter=CopyPaidDecisionAdapter(b,original["capture_id"],original["past_rgb_sha256"],
        original["model_family_generation"],CORE_SOURCE_SHA,None,None)
    for name,edit in (
        ("value_authority",lambda v:v.__setitem__("authority","ALLOW")),
        ("value_setup",lambda v:v.__setitem__("setup_fee_ticks",v["setup_fee_ticks"]+1)),
        ("value_work",lambda v:v.__setitem__("native_completed_work",v["native_completed_work"]+1)),
        ("value_plan",lambda v:v["selected_plan"].__setitem__("video",(v["selected_plan"]["video"]+1)%5)),
        ("value_past",lambda v:v["query"].__setitem__("past_rgb_sha256","0"*64))):
        value=copy.deepcopy(saved_value);edit(value)
        payload=adapter.initial_payload();payload.update(phase="READY",action_index=1,
            value_json=canonical(value).decode(),value_digest=digest(value))
        reject(name,payload,lambda payload=payload:adapter.validate(payload))
    for name,slot,progress,remaining,used in (
        ("step_slot",8,(0,0),original["remaining"],3),
        ("step_progress",0,(1,0),original["remaining"],3),
        ("step_budget",0,(0,0),(original["remaining"][0]-1,*original["remaining"][1:]),3)):
        row=dict(slot=slot,progress=progress,remaining=remaining,used=used)
        reject(name,row,lambda slot=slot,progress=progress,remaining=remaining,used=used:
               next_plan_step(saved_value,slot,progress,remaining,used))
    reject("step_operations",{"used":4},lambda:next_plan_step(saved_value,0,(0,0),original["remaining"],4))
    lines=raw_output.decode("ascii").splitlines()
    def altered(tag,column,replacement,which=0):
        rows=[line.split("\t") for line in lines]
        targets=[r for r in rows if r[0]==tag]
        targets[which][column]=replacement
        return ("\n".join("\t".join(r) for r in rows)+"\n").encode()
    leaves=[i for i,line in enumerate(lines) if line.startswith("STATE\t") and line.split("\t")[3]=="-"]
    leaf_rows=[line.split("\t") for line in lines]
    if not leaves: raise ValueError("real group terminal required")
    for c in (4,5,6,7):leaf_rows[leaves[0]][c]="0.00000000000000000e+00"
    invalids={
        "native_magic":raw_output.replace(b"HEPTA_STOCHASTIC_FINITE_NDU_RESULT_V1",b"WRONG_RESULT",1),
        "native_bind":altered("BIND",1,"0"*64),
        "native_input":altered("INPUT",1,"0"*64),
        "native_profile":altered("PROFILE",1,"4000000000000000"),
        "native_count":altered("COUNTS",1,"10"),
        "native_authority":altered("AUTHORITY",1,"ALLOW"),
        "native_state_order":altered("STATE",1,"1"),
        "native_state_domain":altered("STATE",5,"1.00000000000000000e+00"),
        "native_action_order":altered("ACTION",2,"99"),
        "native_action_interval":altered("ACTION",3,"1.00000000000000000e+00"),
        "native_terminal":"\n".join("\t".join(r) for r in leaf_rows).encode()+b"\n",
        "native_gap":altered("ROOT",6,"-1.00000000000000000e+00"),
        "native_work":altered("ROOT",7,"10000001"),
        "native_trailing":raw_output+b"EXTRA\n",
        "native_unterminated":raw_output[:-1]}
    for name,raw in invalids.items(): reject(name,raw,lambda raw=raw:parse_group(raw,group))
    report=dict(schema="hepta.copy-catalog-interface-rejections.v1",records=records,
        expected_count=37,passed=len(records)==37 and all(r["passed"] for r in records),
        model_calls_added=0,native_calls_added=0,native_or_model_calls_added=0)
    write(directory/"REJECTIONS.json",report)
    if not report["passed"]: raise ValueError("fixed interface rejection count")
    return report
