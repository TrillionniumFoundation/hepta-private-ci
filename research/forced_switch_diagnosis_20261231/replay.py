"""Posthoc replay of the complete frozen forced_iid records; never candidate fitting."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import gzip
import hashlib
import json
import math
import time

import numpy as np

from tools.hcsn.dyadic_belief_evaluation_20261231.panel import validate, expected_map

RECORDS_SHA = "76aa50e74f7032eb14037b2b24c9c3e064f7a1049526ae8b2a1a04fe28a2cacf"
PROTOCOL_SHA = "24efbcfe199a1bcfcfe696ba0b788e8f2d2f499d25fe63c5ed3d2297648cdfa3"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def correct(score, label):
    return int((score >= 0) == (label == 1))


def snapshot(model, state):
    joint = state.joint
    weights = joint.sum(axis=1)
    p = model.emission[:, 1, 0].astype(np.float64)
    h = model.transition[:, 1, 0].astype(np.float64)
    contribution = joint[:, 0] - joint[:, 1]
    latent = float(contribution.sum())
    forecast_score = float((contribution * (2*p-1) * (1-2*h)).sum())
    static = h == 0
    mean_p, mean_h = float(weights @ p), float(weights @ h)
    return dict(cursor=state.cursor, latent_score=latent,
        next_observation_score=forecast_score,
        hypothesis_weights=weights.tolist(), latent_contributions=contribution.tolist(),
        conditional_latent_scores=(contribution/weights).tolist(),
        p_marginal={str(float(x)):float(weights[p == x].sum()) for x in np.unique(p)},
        h_marginal={str(float(x)):float(weights[h == x].sum()) for x in np.unique(h)},
        static_weight=float(weights[static].sum()),
        static_latent_contribution=float(contribution[static].sum()),
        nonstatic_latent_contribution=float(contribution[~static].sum()),
        mean_p=mean_p, mean_h=mean_h,
        posterior_p_h_covariance=float(weights @ ((p-mean_p)*(h-mean_h))),
        log_joint=state.log_joint.tolist())


def run(panel, baseline, records, output):
    panel, records, output = Path(panel), Path(records), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    protocol, protocol_sha, models = validate(panel, baseline)
    if protocol_sha != PROTOCOL_SHA or sha(records.read_bytes()) != RECORDS_SHA:
        raise ValueError("the complete frozen scientific result must be identified exactly")
    with gzip.open(records, "rt") as stream:
        all_rows = [json.loads(line) for line in stream]
    rows = [r for r in all_rows if r["family"] == "forced_iid"]
    if len(all_rows) != 10240 or len(rows) != 1024:
        raise ValueError("complete-look and forced-family coverage required")
    expected = expected_map(panel, protocol, 512)
    # The frozen aggregator already checks seed/input binding; validate it again
    # through its exact expected-map representation, without running actors.
    from tools.hcsn.dyadic_belief_evaluation_20261231.reaggregate import aggregate
    result = aggregate(all_rows, protocol, 512, expected)
    assert result["next_action"] == "stop_finite_failure"
    def group(r):
        a=correct(r["scores"]["dense64"],r["label"])
        b=correct(r["scores"]["hcsn_fast"],r["label"])
        return {(0,1):"lost_to_fast",(1,0):"repaired_vs_fast",(1,1):"both_correct",(0,0):"both_wrong"}[a,b]
    ordered=sorted(rows,key=lambda r:(r["pair"],-r["mirror"]))
    witness=next(r for r in ordered if r["mirror"]==1 and group(r)=="lost_to_fast"
                 and correct(r["scores"]["base"],r["label"]))
    (output/"WITNESS_INPUT.json").write_text(json.dumps(witness,indent=2,sort_keys=True)+"\n")
    started=datetime.now(timezone.utc).isoformat(); begin=time.monotonic()
    counts={k:0 for k in ("lost_to_fast","repaired_vs_fast","both_correct","both_wrong")}
    posterior_groups={}
    loss_relations={k:{"dense_nll_better_than_fast":0,"dense_nll_better_than_base":0,
                       "dense_nll_minus_fast_sum":0.,"dense_nll_minus_base_sum":0.} for k in counts}
    max_score_error=max_nll_error=0.;calls=0; witness_trace={}
    specs={name:{"identity":model.identity,"runtime":protocol["runtime_ids"][name],
        "p":model.emission[:,1,0].astype(float).tolist(),
        "h":model.transition[:,1,0].astype(float).tolist(),
        "normalized_prior":model.initial().joint.tolist()}
        for name,model in models.items()}
    with gzip.open(output/"FULL_FORCED_POSTERIORS.jsonl.gz","xt",encoding="utf-8") as stream:
        for row in ordered:
            category=group(row);counts[category]+=1
            relation=loss_relations[category]
            for comparison in ("fast","base"):
                key="hcsn_fast" if comparison=="fast" else "base"
                difference=row["prequential_log_loss"]["dense64"]-row["prequential_log_loss"][key]
                relation["dense_nll_better_than_"+comparison]+=int(difference < 0)
                relation["dense_nll_minus_"+comparison+"_sum"]+=difference
            replay={}
            is_witness=row["pair"]==witness["pair"] and row["mirror"]==witness["mirror"]
            for name,model in models.items():
                state=model.initial(); loss=0.; checkpoints={}; trace=[]
                if is_witness:trace.append(dict(snapshot(model,state),cumulative_nll=0.))
                for sign in row["observations"]:
                    state,evidence=model.step(1 if sign=="+" else -1,state);calls+=1
                    loss-=math.log(evidence)
                    if state.cursor in (48,56,64):
                        checkpoints[str(state.cursor)]=dict(snapshot(model,state),cumulative_nll=loss)
                    if is_witness:trace.append(dict(snapshot(model,state),cumulative_nll=loss))
                outputs=model.outputs(state);score=float(outputs[0]-outputs[1])
                max_score_error=max(max_score_error,abs(score-row["scores"][name]))
                max_nll_error=max(max_nll_error,abs(loss-row["prequential_log_loss"][name]))
                if abs(score-row["scores"][name])>1e-12 or abs(loss-row["prequential_log_loss"][name])>1e-10:
                    raise AssertionError("posthoc replay must match the already frozen score and loss")
                replay[name]=dict(score=score,nll=loss,checkpoints=checkpoints)
                if is_witness:witness_trace[name]=trace
                for cursor,s in checkpoints.items():
                    for metric in ("static_weight","mean_p","mean_h","posterior_p_h_covariance",
                                   "static_latent_contribution","nonstatic_latent_contribution","latent_score",
                                   "next_observation_score","cumulative_nll"):
                        value=s[metric]
                        if metric.endswith("contribution") or metric.endswith("score"):value*=row["label"]
                        key=(category,name,cursor,metric)
                        posterior_groups.setdefault(key,[]).append(value)
            out=dict(input=row,category=category,actors=replay)
            stream.write(json.dumps(out,sort_keys=True,allow_nan=False)+"\n")
    _,after_sha,_=validate(panel,baseline)
    if after_sha!=protocol_sha:raise AssertionError("frozen dependencies changed during diagnosis")
    groups={}
    for (category,name,cursor,metric),values in posterior_groups.items():
        groups.setdefault(category,{}).setdefault(name,{}).setdefault(cursor,{})[metric]=dict(
            mean=float(np.mean(values)),median=float(np.median(values)),minimum=float(min(values)),maximum=float(max(values)))
    summary=dict(schema="hepta.forced-switch-posthoc-diagnosis.v1",posthoc=True,
        new_independent_samples=0,new_candidate_scores=0,native_calls=0,
        diagnostic_numeric_forward_calls=calls,diagnostic_forecast_method_calls=0,
        original_records_sha256=RECORDS_SHA,protocol_sha256=protocol_sha,
        complete_records=10240,forced_records=1024,counts=counts,
        net_dense_loss_to_fast=counts["lost_to_fast"]-counts["repaired_vs_fast"],
        nll_relations=loss_relations,posterior_group_statistics=groups,
        max_replayed_score_error=max_score_error,max_replayed_nll_error=max_nll_error,
        model_hypotheses=specs,witness_selection="first ascending pair, mirror+1, dense wrong and base/fast correct",
        witness_pair=witness["pair"],witness_input_sha256=witness["input_sha256"],
        started_utc=started,elapsed_seconds=time.monotonic()-begin,
        diagnostic_source_sha256=sha(Path(__file__).read_bytes()),production_adoption=False)
    (output/"WITNESS_TRACE.json").write_text(json.dumps(dict(input=witness,model_hypotheses=specs,trace=witness_trace),indent=2,sort_keys=True)+"\n")
    (output/"SUMMARY.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in summary.items() if k not in ("posterior_group_statistics","model_hypotheses")},sort_keys=True))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for k in ("panel","baseline","records","output"):parser.add_argument("--"+k,required=True)
    args=parser.parse_args();run(args.panel,args.baseline,args.records,args.output)
