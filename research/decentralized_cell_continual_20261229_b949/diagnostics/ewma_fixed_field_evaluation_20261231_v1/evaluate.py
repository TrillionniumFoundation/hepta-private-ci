"""Evaluate one already frozen F32 field on saved historical rows exactly once."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import json
import math
from pathlib import Path
import platform
import re
import sys
import time

import numpy as np

from input_contract import bind_inputs, decode_split, require, SPLITS
from paired_metrics import predict, summarize, task_budget
from test_contract_controls import run_controls

FIELD_ORDER=("prior","candidate")
U64=Fraction(1,2**53)
GAMMA=51*U64/(1-51*U64)
TAU=Fraction(100,2**1074)

def write_json(path,value):
    with path.open("x",encoding="utf-8") as handle:
        json.dump(value,handle,indent=2,ensure_ascii=False,allow_nan=False)
        handle.write("\n")

def append_json(path,value):
    with path.open("a",encoding="utf-8") as handle:
        handle.write(json.dumps(value,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n")
        handle.flush()

def save_npy(path,value):
    with path.open("xb") as handle:
        np.save(handle,value,allow_pickle=False)

def fp_environment():
    checks=dict(
        binary64_layout=np.finfo(np.float64).bits==64 and np.finfo(np.float64).nmant==52,
        binary32_layout=np.finfo(np.float32).bits==32 and np.finfo(np.float32).nmant==23,
        rn_even_one=float(np.add(np.float64(1.),np.float64(2.**-53)))==1.,
        rn_even_next=float(np.add(np.float64(1.),np.float64(3*2.**-53)))==1.+2.**-51,
        gradual_underflow64=float(np.multiply(np.float64(2.**-1022),np.float64(.5)))==2.**-1023,
        gradual_underflow32=float(np.multiply(np.float32(2.**-126),np.float32(.5)))==2.**-127,
        smallest_binary64=float(np.nextafter(np.float64(0.),np.float64(1.)))==2.**-1074,
        little_endian=sys.byteorder=="little")
    require(all(checks.values()),"Required actual floating-point controls failed")
    return checks

def evaluate_one(h,field,label,identity,counts,events):
    reference_started=time.monotonic()
    counts["exact_reference_rows_started"]+=1
    hf=[Fraction.from_float(float(v)) for v in h]
    wf=[[Fraction.from_float(float(v)) for v in row] for row in field]
    exact=sum((hf[j]*(wf[1][j]-wf[0][j]) for j in range(24)),Fraction())
    magnitude=sum((abs(hf[j]*wf[k][j]) for j in range(24) for k in (0,1)),Fraction())
    require(magnitude<Fraction.from_float(float(np.finfo(np.float64).max))/4,
            "Nonoverflow domain must hold before actual readout")
    error=GAMMA*magnitude+TAU
    counts["exact_reference_rows_completed"]+=1
    counts["exact_reference_seconds"]+=time.monotonic()-reference_started
    counts["head_readout_attempts"]+=1
    counts["dot_product_output_slots_attempted"]+=2
    append_json(events,dict(event="before_actual_readout",**identity,
        head_readout_attempts=counts["head_readout_attempts"],
        completed=counts["head_readouts_completed"]))
    started=time.monotonic()
    try:
        # The original model.score row expression, on the complete saved EWMA feature.
        values=np.asarray(h,dtype=np.float64) @ np.asarray(field,dtype=np.float64).T
        score=float(values[1]-values[0])
    finally:
        counts["actual_readout_seconds"]+=time.monotonic()-started
    counts["head_readouts_completed"]+=1
    counts["dot_product_outputs_completed"]+=2
    require(values.shape==(2,) and bool(np.isfinite(values).all()) and math.isfinite(score),
            "Actual original-form readout must be finite")
    observed=Fraction.from_float(score)
    require(abs(observed-exact)<=error,"Actual F64 readout exceeds its exact stored-row enclosure")
    counts["score_enclosures_passed"]+=1
    prediction=predict(score)
    record=dict(values=[float(v) for v in values],score=score,prediction=prediction,
        correct=prediction==label,exact_real_score=str(exact),absolute_error_bound=str(error),
        actual_absolute_error_exact=str(abs(observed-exact)),
        exact_signed_margin_lower=str(label*exact-error),
        certified_margin_at_least_original_mu=label*exact-error>=Fraction(1,10000))
    append_json(events,dict(event="actual_readout_completed",**identity,
        head_readouts_completed=counts["head_readouts_completed"],
        score_enclosures_passed=counts["score_enclosures_passed"]))
    return record

def evaluate_split(name,rows,matrix,fields,out,counts):
    records=[]
    values=np.empty((len(rows),2,2),dtype="<f8")
    scores=np.empty((len(rows),2),dtype="<f8")
    for index,(row,h) in enumerate(zip(rows,matrix,strict=True)):
        result={k:row[k] for k in ("split","scenario","kind","scenario_index","pair","seed",
            "mirror","row_id","label","observation_input_f64le_sha256","distractor_f64le_sha256")}
        result["fields"]={}
        for slot,field_name in enumerate(FIELD_ORDER):
            identity=dict(split=name,row_id=row["row_id"],field=field_name)
            record=evaluate_one(h,fields[field_name],row["label"],identity,counts,out/"EVENTS.jsonl")
            values[index,slot]=record["values"]
            scores[index,slot]=record["score"]
            result["fields"][field_name]=record
        append_json(out/(name.upper()+"_ROWS.jsonl"),result)
        records.append(result)
    save_npy(out/(name.upper()+"_ACTUAL_VALUES.npy"),values)
    save_npy(out/(name.upper()+"_SCORES.npy"),scores)
    scenario_names=list(dict.fromkeys(r["scenario"] for r in records))
    by_scenario={s:summarize([r for r in records if r["scenario"]==s]) for s in scenario_names}
    by_kind={k:summarize([r for r in records if r["kind"]==k]) for k in ("static","markov","forced")}
    return dict(overall=summarize(records),by_scenario=by_scenario,by_kind=by_kind,
        historical_finite_budget=task_budget(by_scenario),
        actual_score_rows=len(rows)*2,actual_dot_product_outputs=len(rows)*4)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--r2-archive",type=Path,required=True)
    parser.add_argument("--candidate",type=Path,required=True)
    parser.add_argument("--output-directory",type=Path,required=True)
    args=parser.parse_args()
    require(re.fullmatch("[0-9a-f]{40}",args.source_commit) is not None,"Frozen source commit required")
    out=args.output_directory.resolve()
    out.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    counts=dict(lp_calls=0,optimizer_calls=0,core_feature_forward_calls=0,
        hia_calls=0,feature_rows_recomputed=0,original_rows_decoded=0,
        exact_reference_rows_started=0,exact_reference_rows_completed=0,exact_reference_seconds=0.,
        head_readout_attempts=0,head_readouts_completed=0,
        dot_product_output_slots_attempted=0,dot_product_outputs_completed=0,
        score_enclosures_passed=0,actual_readout_seconds=0.)
    result=dict(schema="hepta.ewma-fixed-field-historical-evaluation.v1",
        source_commit=args.source_commit,started_at_utc=datetime.now(timezone.utc).isoformat(),
        status="started",counts=counts,split_results={},
        candidate_selected_before_this_evaluation=True,candidate_selection_performed=False,
        historical_dataset_previously_observed=True,
        statistical_population_claim=False,confidence_intervals_computed=False,
        probability_mapping=None,production_adoption=False,
        versions=dict(python=platform.python_version(),numpy=np.__version__),
        field_order=list(FIELD_ORDER),class_order=[-1,1],
        scope="One fixed TRAIN-qualified field versus original prior on saved historical calibration and heldout rows; no feature replay, fitting, selection, probability scores, or deployment.")
    try:
        result["floating_environment"]=fp_environment()
        result["hand_controls"]=run_controls()
        require(result["hand_controls"]["passed"]==4,"All four independent hand controls required")
        fields,members,identity=bind_inputs(args.r2_archive,args.candidate)
        result["input_identity"]=identity
        write_json(out/"INPUT_IDENTITY.json",identity)
        result["split_input_identity"]={}
        seen=set()
        for name in ("calibration","heldout"):
            append_json(out/"EVENTS.jsonl",dict(event="before_split_decode",split=name,counts=dict(counts)))
            rows,matrix,split_identity=decode_split(name,members[name])
            counts["original_rows_decoded"]+=len(rows)
            require(not seen.intersection(split_identity["row_ids"]),"Source splits must remain disjoint")
            seen.update(split_identity["row_ids"])
            result["split_input_identity"][name]=split_identity
            # Always evaluate both splits, regardless of calibration comparison.
            result["split_results"][name]=evaluate_split(name,rows,matrix,fields,out,counts)
            write_json(out/(name.upper()+"_SUMMARY.json"),result["split_results"][name])
            append_json(out/"EVENTS.jsonl",dict(event="split_completed",split=name,counts=dict(counts)))
        expected_rows=sum(v["rows"] for v in SPLITS.values())
        require(expected_rows==1920 and len(seen)==1920,"Original evaluation source set changed")
        require(counts["head_readout_attempts"]==counts["head_readouts_completed"]==
            counts["score_enclosures_passed"]==counts["exact_reference_rows_started"]==
            counts["exact_reference_rows_completed"]==3840,"Complete two-field comparison required")
        require(counts["dot_product_output_slots_attempted"]==counts["dot_product_outputs_completed"]==7680,
            "Actual two-output readout accounting changed")
        result["all_original_splits_complete"]=True
        result["historical_finite_panel_budget_pass"]=all(
            s["historical_finite_budget"]["all_scenarios_pass"] for s in result["split_results"].values())
        result["status"]="completed"
    except BaseException as error:
        result["status"]="failed_preserved"
        result["error"]=dict(type=type(error).__name__,message=str(error))
    result["elapsed_seconds"]=time.monotonic()-started
    result["finished_at_utc"]=datetime.now(timezone.utc).isoformat()
    write_json(out/"RESULT.json",result)
    print(json.dumps(dict(status=result["status"],counts=counts,
        historical_finite_panel_budget_pass=result.get("historical_finite_panel_budget_pass"),
        elapsed_seconds=result["elapsed_seconds"]),allow_nan=False),flush=True)
    return 0 if result["status"]=="completed" else 1

if __name__=="__main__":
    raise SystemExit(main())
