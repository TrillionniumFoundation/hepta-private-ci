"""Read-only consistency review of fixed whole-law chunk-gradient public evidence.

No Torch import, private Tensor loading, scalar root or scientific rerun occurs.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import traceback

FREEZE = "69bb81e737a7f7594d0b0f18e44944671fad608f675df478d26417a08637768f"
EXPECTED = dict(full_forward_entries=8,full_forward_completed=8,stem_entries=8,
    decoder_entries=8,completed_block_events=1472,completed_dense_macs=9908224,
    completed_output_tensor_bytes=312320)
EXPECTED_KIND = {
    "image":dict(full_forward_entries=4,full_forward_completed=4,stem_entries=4,decoder_entries=4,
        completed_block_events=448,completed_dense_macs=2502656,completed_output_tensor_bytes=50176),
    "speech":dict(full_forward_entries=4,full_forward_completed=4,stem_entries=4,decoder_entries=4,
        completed_block_events=1024,completed_dense_macs=7405568,completed_output_tensor_bytes=262144)}
NEGATIVES = ("no_grad_rejects_surrogate","inference_mode_rejects_surrogate",
    "generation_mismatch","atom_order_mismatch","overlapping_partition","incomplete_partition")
ATOL,RTOL = 2e-12,2e-10


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def invalid_json_constant(value):
    raise ValueError("nonfinite public JSON constant: " + value)


class Review:
    def __init__(self,root):
        self.root=Path(root).resolve()
        self.identities={}
        self.rows=[]
    def read(self,name):
        path=self.root/name
        if path.is_symlink() or path.parent.resolve()!=self.root or not 0<path.stat().st_size<=8*1024*1024:
            raise ValueError("bounded named public result")
        raw=path.read_bytes()
        self.identities[name]=dict(bytes=len(raw),sha256=sha(raw))
        return json.loads(raw,parse_constant=invalid_json_constant)
    def check(self,name,condition,observed=None,category="consistency"):
        self.rows.append(dict(name=name,passed=bool(condition),observed=observed,category=category))
    def contract(self,name,condition,observed=None):
        self.check(name,condition,observed,category="original_scientific_contract")
    def numeric_pair(self,name,row):
        self.check(name+".declared_boolean",type(row.get("passed")) is bool)
        if "reason" in row:
            self.check(name+".invalid_tensor_contract_rejected",row["passed"] is False)
            return
        self.check(name+".fixed_tolerances",row["atol"]==ATOL and row["rtol"]==RTOL)
        error=row["max_absolute_error"]
        self.check(name+".finite_error",type(error) in (int,float) and math.isfinite(error) and error>=0,error)
        self.check(name+".bitwise_consistent",not row["bitwise"] or (row["passed"] is True and error==0))
        self.check(name+".absolute_sufficient_condition",error>ATOL or row["passed"] is True)
    def output(self,name,record,exact):
        self.check(name+".mode",record["requires_bitwise"] is exact)
        self.check(name+".seven_tensors",set(record["tensors"])=={"reconstruction","latent","encoded","state.0","state.1","state.2","state.3"})
        for key,value in record["tensors"].items():
            self.numeric_pair(name+"."+key,value)
        desired=all(v["passed"] and (v["bitwise"] or not exact) for v in record["tensors"].values())
        self.check(name+".pass_recomputed",record["passed"]==desired)


def hook_counts(rows):
    out={kind:{key:0 for key in EXPECTED} for kind in EXPECTED_KIND}
    simple={"model_enter":"full_forward_entries","model_complete":"full_forward_completed",
            "stem_enter":"stem_entries","decoder_enter":"decoder_entries"}
    for index,row in enumerate(rows):
        if row["index"]!=index or row["kind"] not in out:
            raise ValueError("actual hook sequence or modality")
        target=out[row["kind"]];event=row["event"]
        if event in simple:target[simple[event]]+=1
        elif event=="block_complete":target["completed_block_events"]+=row["events"]
        elif event=="linear_complete":target["completed_dense_macs"]+=row["macs"]
        else:raise ValueError("unknown actual hook event")
        if event=="model_complete":target["completed_output_tensor_bytes"]+=row["output_bytes"]
    total={key:sum(part[key] for part in out.values()) for key in EXPECTED}
    return out,total


def audit(review,q,freeze):
    r=review
    r.check("frozen_source_sha",q["source_freeze_sha256"]==FREEZE)
    r.contract("executed_fixed_schedule",q["execution_complete"] is True)
    if not q["execution_complete"]:
        return {"complete_public_gate_review":False,"reason":"Original qualification stopped before its complete schedule; preserve its failure and partial evidence."}
    meter=r.read("FORWARD_METER.json");trace=r.read("IMPLICIT_TRACE.json")["records"]
    by_kind,total=hook_counts(meter["rows"])
    r.check("hook_totals",total==meter["counts"]==q["actual_forward_counts"],total)
    r.check("frozen_count_declaration",q["expected_forward_counts"]==EXPECTED)
    r.contract("frozen_count_actual",total==EXPECTED,total)
    r.contract("per_modality_hook_totals",by_kind==EXPECTED_KIND,by_kind)
    r.check("same_snapshot_hook_rows",q["current_evidence"]["observed_meter"]==meter)
    r.check("same_snapshot_scalar_trace",q["current_evidence"]["implicit_trace"]==trace)
    forwards=[row for row in trace if row["phase"]=="forward"]
    backwards=[row for row in trace if row["phase"]=="backward"]
    r.contract("actual_scalar_counts",len(trace)==4 and len(forwards)==len(backwards)==2)
    r.contract("scalar_success",all(row["status"]=="SUCCEEDED" for row in trace))
    r.check("scalar_iterations",sum(row["scalar_iterations"] for row in forwards)==q["scalar_iterations"])
    r.contract("fixed_scalar_iterations",q["scalar_iterations"]==160)
    r.check("scalar_declared_counts",q["implicit_forward_calls"]==len(forwards) and q["implicit_backward_calls"]==len(backwards))
    reports={row["kind"]:row for row in q["reports"]}
    r.check("two_independent_modalities",len(q["reports"])==2 and set(reports)==set(EXPECTED_KIND))
    r.check("source_inventory",r.read("SOURCE_BEFORE.json")=={
        row["relative_path"]:{key:row[key] for key in ("bytes","sha256")} for row in freeze["files"]})
    priors=r.read("PRIOR_BEFORE.json")
    r.check("original_input_identity",priors["input_manifest_sha256"]==q["input_manifest_sha256"])
    for kind,record in reports.items():
        r.check(kind+".standalone_record",r.read(kind+".QUALIFICATION.json")==record)
        r.check(kind+".frozen_chunks",[(x["start"],x["stop"]) for x in record["first_pass"]]==[(0,2),(2,4)]
            and [(x["start"],x["stop"]) for x in record["replay"]]==[(0,2),(2,4)])
        for index,row in enumerate(record["first_pass"]):
            r.output(kind+".first."+str(index),row["output_vs_original"],False)
            r.numeric_pair(kind+".first_y."+str(index),row["continuation_vs_original"])
        for index,row in enumerate(record["replay"]):
            r.output(kind+".replay."+str(index),row["output_replay"],True)
            r.contract(kind+".gradient_present."+str(index),row["all_gradients_present_finite"] is True)
        r.numeric_pair(kind+".utility",record["utility_vs_original"])
        r.check(kind+".public_utility_difference",record["utility_vs_original"]["max_absolute_error"]==
            abs(record["global_value"]-priors["utility"][kind]))
        r.numeric_pair(kind+".input_gradient",record["input_gradient_vs_original"])
        r.check(kind+".active_gradient_count",len(record["parameter_gradient_vs_original"])==18)
        for name,row in record["parameter_gradient_vs_original"].items():
            r.numeric_pair(kind+".parameter."+name,row)
        r.check(kind+".all_gradient_summary",record["all_parameter_gradients_agree"]==
            all(row["passed"] for row in record["parameter_gradient_vs_original"].values()))
        r.contract(kind+".positive_finite_group_norms",len(record["parameter_gradient_squared_l2"])==3 and
            all(math.isfinite(x) and x>0 for x in record["parameter_gradient_squared_l2"].values()))
        r.contract(kind+".actual_backwards",record["model_backward_attempts"]==record["model_backward_completed"]==2)
        r.contract(kind+".no_updates",record["optimizer_steps"]==0)
        r.contract(kind+".generation_and_data_unchanged",record["original_grad_buffers_remain_empty"] and
            record["actual_generation_unchanged"] and record["input_target_mask_unchanged"])
        if kind=="speech":r.contract(kind+".padding_gradient_zero",record["padding_input_gradient_zero"] is True)
        r.contract(kind+".partition_coverage",record["partition"]["coverage_complete"] is True)
        expected_pass=(all(row["output_vs_original"]["passed"] and row["continuation_vs_original"]["passed"]
            for row in record["first_pass"]) and all(row["output_replay"]["passed"] for row in record["replay"])
            and record["utility_vs_original"]["passed"] and record["all_parameter_gradients_agree"]
            and record["input_gradient_vs_original"]["passed"] and record["partition"]["coverage_complete"]
            and record["model_backward_attempts"]==record["model_backward_completed"]==2
            and record["original_grad_buffers_remain_empty"] and record.get("padding_input_gradient_zero",True)
            and all(value>0 for value in record["parameter_gradient_squared_l2"].values())
            and (kind!="image" or (record["interface_rejections"]["passed"]
                and record["interface_rejections"]["original_scalar_trace_unchanged"])))
        r.check(kind+".modality_gate_recomputed",record["passed"]==expected_pass)
    rejects=reports["image"]["interface_rejections"]
    r.contract("six_ordered_rejections",tuple(x["name"] for x in rejects["records"])==NEGATIVES)
    for index,row in enumerate(rejects["records"]):
        before,after=row["observed_work_before"],row["observed_work_after"]
        same=canonical(before)==canonical(after)
        r.check("reject."+str(index)+".observed_work_unchanged_field",row["observed_work_unchanged"]==same)
        r.contract("reject."+str(index)+".observed_no_work",same)
        r.check("reject."+str(index)+".pass_recomputed",row["passed"]==(row["rejected"] and same))
        r.contract("reject."+str(index)+".actual_image_meter",before["model_meter"]==EXPECTED_KIND["image"])
        r.contract("reject."+str(index)+".actual_two_model_backwards",before["model_backward_attempts"]==before["model_backward_completed"]==2)
        r.contract("reject."+str(index)+".actual_scalar_prefix",len(before["scalar_trace"])==2 and before["scalar_trace"]==trace[:2])
    r.check("rejection_aggregate",rejects["passed"]==all(x["passed"] for x in rejects["records"]))
    r.contract("rejection_outer_snapshot",canonical(rejects["observed_work_before"])==canonical(rejects["observed_work_after"]))
    r.contract("all_private_identity_count",len(q["private_tensor_files"])==14)
    r.check("private_identity_snapshot",q["private_tensor_files"]==q["current_evidence"]["private_files"])
    cap=all(x["bytes"]<=4*1024*1024 for x in q["private_tensor_files"].values()) and sum(x["bytes"] for x in q["private_tensor_files"].values())<=32*1024*1024
    r.check("declared_private_size_gate",q["private_artifact_size_gate"]==cap)
    r.contract("zero_training_and_native",q["optimizer_steps"]==q["training_updates"]==q["native_calls"]==0)
    r.check("scope",q["first_order_only"] and q["separate_modality_laws"] and
        not q["same_semantic_multimodal_claim"] and not q["new_quality_or_generalization_claim"])
    r.contract("actual_model_backward_count",q["model_backward_attempts"]==q["model_backward_completed"]==
        sum(x["model_backward_completed"] for x in reports.values())==4)
    counts=(total==EXPECTED and len(forwards)==len(backwards)==2 and len(trace)==4
        and all(x["status"]=="SUCCEEDED" for x in trace) and q["scalar_iterations"]==160
        and q["model_backward_attempts"]==q["model_backward_completed"]==4
        and q["interface_rejection_cases"]==6 and len(q["private_tensor_files"])==14)
    r.check("counts_gate_recomputed",q["counts_match"]==counts)
    passed=counts and cap and all(row["passed"] for row in reports.values()) and len(q["guards"])==4 and all(q["guards"].values()) and not q["retention_errors"]
    r.check("final_pass_recomputed",q["passed"]==passed)
    return dict(complete_public_gate_review=True,reported_qualification_passed=q["passed"],
        observed_per_modality=by_kind,observed_total=total,scalar_forward_records=forwards,
        scalar_backward_records=backwards,private_tensor_value_audit_performed=False)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--results",required=True)
    parser.add_argument("--qualification-sha256",required=True)
    parser.add_argument("--source-freeze",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    r=Review(args.results)
    report=dict(schema="hepta.global-law-public-readonly-review.v1",passed=False,
        candidate_imports=0,model_calls=0,native_calls=0,scalar_solves=0,backwards=0,
        private_tensors_loaded=0,rows=r.rows,source_only_auditor=False)
    try:
        q=r.read("QUALIFICATION.json")
        if r.identities["QUALIFICATION.json"]["sha256"]!=args.qualification_sha256:
            raise ValueError("original qualification identity")
        raw=Path(args.source_freeze).read_bytes()
        if sha(raw)!=FREEZE:raise ValueError("original frozen source metadata")
        report["readout"]=audit(r,q,json.loads(raw))
        report["reported_scientific_passed"]=q["passed"]
        consistent=all(x["passed"] for x in r.rows if x["category"]=="consistency")
        contracts=all(x["passed"] for x in r.rows if x["category"]=="original_scientific_contract")
        report["passed"]=consistent and (not q["passed"] or contracts)
    except BaseException as error:
        report.update(error_type=type(error).__name__,error=str(error)[:1024],traceback=traceback.format_exc()[-4096:])
    finally:
        report["identities"]=r.identities
        report["checks"]=len(r.rows)
        report["public_summary_scope"]="Checks exact public identities, hooks, numerical summaries and declared aggregate gates. It does not independently recompute private Tensor allclose results, autograd, a scalar root or a training/generalization result."
        report["failed_consistency_checks"]=[x["name"] for x in r.rows if not x["passed"] and x["category"]=="consistency"]
        report["observed_original_contract_failures"]=[x["name"] for x in r.rows if not x["passed"] and x["category"]=="original_scientific_contract"]
        output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True)
        raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        with output.open("xb") as f:f.write(raw)
    print(json.dumps(dict(passed=report["passed"],checks=report["checks"],sha256=sha(raw),bytes=len(raw))))
    return 0 if report["passed"] else 1


if __name__=="__main__":raise SystemExit(main())
