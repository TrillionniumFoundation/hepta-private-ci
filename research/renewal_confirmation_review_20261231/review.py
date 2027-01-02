"""Reaggregate retained records without importing an actor or evaluator."""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path
import statistics


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def load_records(path):
    with gzip.open(path,"rt") as stream:
        return [json.loads(line) for line in stream]


def review(run,frozen,source_root,baseline_root):
    protocol_raw=(run/"PROTOCOL.json").read_bytes()
    assert digest(protocol_raw)=="bc68d080305f247e65aa8f72bfb23fc6bdd5fef19b7da4c7c35662cee67c788d"
    p=json.loads(protocol_raw)
    result_raw=(run/"RESULT.json").read_bytes()
    result=json.loads(result_raw)
    records_raw=(run/"RECORDS.jsonl.gz").read_bytes()
    assert digest(records_raw)=="ec38721b4a5d839b7d1118d09ac94b4af108039ec41801085086b859afa1065f"
    assert result["records_sha256"]==digest(records_raw)
    assert p["looks"]==[128,512,2048] and result["pairs_per_family"]==128
    assert p["alpha_total"]==.05 and p["bounds_per_look"]==13
    delta=.05/(13*3)
    assert p["delta_per_bound"]==delta
    look=128
    families=[entry[0] for entry in p["scenarios"]]
    assert len(families)==10 and len(set(families))==10
    actors=p["actors"]
    assert actors==["base","renewal","hcsn_fast"]
    for path,expected in p["source_hashes"].items():
        assert digest((source_root/path).read_bytes())==expected,path
    baseline_checked=0
    for path,expected in p["baseline_manifest"]["files"].items():
        file=baseline_root/path
        if file.exists():
            assert digest(file.read_bytes())==expected,path
            baseline_checked+=1
    assert baseline_checked==len(p["baseline_manifest"]["files"]),"incomplete frozen baseline source tree"
    frozen_inputs={}
    input_files_checked=0
    for family,entry in p["inputs"].items():
        assert len(entry["segments"])==3 and entry["records"]==4096
        for segment,(left,right) in zip(entry["segments"],((0,128),(128,512),(512,2048))):
            assert (segment["start"],segment["stop"],segment["records"])==(left,right,2*(right-left))
            file=frozen/segment["file"]
            assert digest(file.read_bytes())==segment["sha256"]
            input_files_checked+=1
            if left>=look:
                continue
            for row in load_records(file):
                assert left<=row["pair"]<right
                key=(family,row["pair"],row["mirror"])
                assert key not in frozen_inputs
                frozen_inputs[key]=row
    assert len(frozen_inputs)==2560
    for entry in p["artifacts"].values():
        assert digest((frozen/entry["file"]).read_bytes())==entry["sha256"]
    rows=load_records(run/"RECORDS.jsonl.gz")
    assert len(rows)==2560
    groups=defaultdict(dict)
    counts={f:{a:0 for a in actors} for f in families}
    per_observation_nll={f:{a:[] for a in actors} for f in families}
    zero_scores={a:0 for a in actors}
    call_counts=defaultdict(int)
    keys=("family","label","mirror","observations","pair","seed")
    for row in rows:
        f,j,m=row["family"],row["pair"],row["mirror"]
        expected=frozen_inputs[(f,j,m)]
        assert {k:row[k] for k in keys}==expected
        assert row["input_sha256"]==digest(canonical(expected))
        assert row["observation_sha256"]==digest(row["observations"].encode())
        assert row["seed"]==111231000+families.index(f)*100000+j
        assert row["model_ids"]==p["model_ids"] and row["runtime_ids"]==p["runtime_ids"]
        assert m in (-1,1) and m not in groups[(f,j)]
        groups[(f,j)][m]=row
        n=len(row["observations"])
        assert n==p["scenarios"][families.index(f)][1][-1][0]
        expected_calls={"base_forward":n,"base_forecast":n,"renewal_forward":n,"renewal_forecast":n,
            "renewal_embedded_base_forward":n,"renewal_embedded_base_forecast":n,
            "renewal_component_forward":n,"renewal_component_forecast":n,"hcsn_fast_forward":n+1}
        assert row["base_port_state_matches"] is True
        assert set(row["terminal_checkpoint_sha256"])=={"base","renewal"}
        assert all(len(value)==64 and all(c in "0123456789abcdef" for c in value)
                   for value in row["terminal_checkpoint_sha256"].values())
        assert row["calls"]==expected_calls
        for key,value in expected_calls.items():call_counts[key]+=value
        assert set(row["scores"])==set(actors) and set(row["prequential_log_loss"])==set(actors)
        for actor in actors:
            score=row["scores"][actor]
            loss=row["prequential_log_loss"][actor]/n
            assert math.isfinite(score) and 0<=loss<=p["per_observation_nll_upper"][actor]
            counts[f][actor]+=int((1 if score>0 else -1)==row["label"])
            zero_scores[actor]+=int(score==0)
            per_observation_nll[f][actor].append(loss)
    assert len(groups)==1280
    differences={"family:"+f:[] for f in families}
    differences.update(overall_accuracy=[],new_four_accuracy=[],new_four_nll=[])
    for f in families:
        for j in range(look):
            pair=groups[(f,j)]
            assert set(pair)=={-1,1}
            assert pair[-1]["label"]==-pair[1]["label"]
            assert pair[-1]["observations"]==pair[1]["observations"].translate(str.maketrans("+-","-+"))
            comparator=p["family_thresholds"][f]["comparator"]
            def correct(row,a):return int((1 if row["scores"][a]>0 else -1)==row["label"])
            diff=sum(correct(row,"renewal")-correct(row,comparator) for row in pair.values())/2
            base_diff=sum(correct(row,"renewal")-correct(row,"base") for row in pair.values())/2
            differences["family:"+f].append(diff)
            differences["overall_accuracy"].append(base_diff)
            if families.index(f)>=6:
                differences["new_four_accuracy"].append(base_diff)
                differences["new_four_nll"].append(sum((row["prequential_log_loss"]["base"]-row["prequential_log_loss"]["renewal"])/len(row["observations"]) for row in pair.values())/2)
    assert counts==result["counts_by_family"]
    bounds={};finite={};statistical={}
    for key,values in differences.items():
        specification=p["family_thresholds"][key.split(":",1)[1]] if key.startswith("family:") else p["additional_thresholds"][key]
        lo,hi=p["nll_difference_support"] if key=="new_four_nll" else (-1.,1.)
        assert all(lo<=x<=hi for x in values)
        n=len(values);mean=math.fsum(values)/n;variance=statistics.variance(values)
        stochastic=math.sqrt(2*variance*math.log(2/delta)/n)
        finite_term=7*(hi-lo)*math.log(2/delta)/(3*(n-1))
        lower=max(lo,mean-stochastic-finite_term)
        expected=result["bounds"][key]
        assert n==expected["n"] and delta==expected["delta"]
        for field,value in dict(mean=mean,sample_variance=variance,stochastic_term=stochastic,finite_sample_term=finite_term,lower=lower).items():
            assert math.isclose(value,expected[field],rel_tol=1e-12,abs_tol=1e-14),(key,field,value,expected[field])
        strict=specification["strict"];threshold=specification["threshold"]
        finite[key]=mean>threshold if strict else mean>=threshold
        statistical[key]=lower>threshold if strict else lower>=threshold
        bounds[key]=dict(mean=mean,lower=lower,n=n,sample_variance=variance,threshold=threshold,strict=strict)
    assert finite==result["finite_checks"] and statistical==result["statistical_checks"]
    assert not all(finite.values()) and result["next_action"]=="stop_finite_failure"
    assert result["promotion_eligible"] is False and result["production_adoption"] is False
    for family in families:
        for actor in actors:
            mean=math.fsum(per_observation_nll[family][actor])/256
            assert math.isclose(mean,result["mean_per_observation_nll_by_family"][family][actor],abs_tol=1e-14)
    assert result["numeric_forward_calls"]==call_counts["base_forward"]+call_counts["renewal_forward"]
    assert result["numeric_forecast_calls"]==call_counts["base_forecast"]+call_counts["renewal_forecast"]
    assert result["direct_fast_core_calls"]==call_counts["hcsn_fast_forward"]
    assert result["numeric_component_forward_calls"]==sum(call_counts[k] for k in
        ("base_forward","renewal_embedded_base_forward","renewal_component_forward"))
    assert result["numeric_component_forecast_calls"]==sum(call_counts[k] for k in
        ("base_forecast","renewal_embedded_base_forecast","renewal_component_forecast"))
    maximum_nll_excess=max(row["prequential_log_loss"]["renewal"]-row["prequential_log_loss"]["base"] for row in rows)
    assert maximum_nll_excess<math.log(2)

    return dict(schema="hepta.renewal-independent-aggregate-review.v1",status="passed",
        original_protocol_sha256=digest(protocol_raw),original_result_sha256=digest(result_raw),original_records_sha256=digest(records_raw),
        complete_records=len(rows),independent_mirror_pairs=len(groups),actor_scores_reviewed=3*len(rows),
        frozen_input_files_verified=input_files_checked,base_port_match_records=len(rows),
        maximum_retained_sequence_nll_excess=maximum_nll_excess,current_source_files_verified=len(p["source_hashes"]),baseline_files_verified=baseline_checked,
        exact_counts=counts,zero_scores=zero_scores,recomputed_bounds=bounds,failed_finite_gates=[k for k,v in finite.items() if not v],
        passed_statistical_gates=[k for k,v in statistical.items() if v],decision="stop_finite_failure",new_actor_calls=0,new_scientific_samples=0,
        new_native_calls=0,promotion_eligible=False,review_scope="complete frozen input/identity/count/variance/bound reaggregation; not a new actor replay")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("run","frozen","source-root","baseline-root","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    result=review(args.run,args.frozen,args.source_root,args.baseline_root)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("status","complete_records","independent_mirror_pairs","failed_finite_gates","passed_statistical_gates")},indent=2))
