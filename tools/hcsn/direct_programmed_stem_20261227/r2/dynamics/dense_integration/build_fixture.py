"""Freeze actual v2 provider histories before any dense/GPU evaluation."""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def build(provider_repo, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(Path(provider_repo).resolve()))
    from tools.hcsn.direct_programmed_stem_20261227.r2 import provider as p
    contract = p.source_contract()
    if contract["contract"]["feature_fields"] != ["posterior_ready", "hold_endpoint_ready", "emit_endpoint_ready",
            "hold_value_div4", "emit_value_div4", "value_div4", "observed_cost_div4", "budget_margin_div256", "stop_value_div4"]:
        raise ValueError("unexpected provider feature contract")
    db = p.Provider(output/"provider.sqlite")
    episodes=[]
    def mutate(reply, scope, name, op, payload):
        return db.mutate(dict(op=op,request_id=name,expected_revision=reply["revision"],
                             expected_generation=reply["generation"],payload=payload),scope)
    for i,prior in enumerate((.03,.5,.97)):
        for j,budget in enumerate((0.,.02,.5,8.)):
            scope=dict(principal="dense-integration",run=f"prior-{i}-budget-{j}",cell="shared")
            budget_q24=round(budget*p.Q)
            reply=db.initialize(scope,prior_ready=prior,budget_q24=budget_q24)
            original_identity=reply["model_identity"]
            records=[]
            for t in range(8):
                if t==3:
                    old=reply
                    proposal=mutate(reply,scope,f"proposal:{t}","propose_cost",{"coefficients":[0.,.2,.1,.4]})
                    reply=mutate(proposal,scope,f"adopt:{t}","adopt",{"candidate_id":proposal["candidate_id"]})
                    assert reply["posterior"]==old["posterior"] and reply["spent_utility_exact"]==old["spent_utility_exact"]
                if t==6:
                    old=reply
                    reply=mutate(reply,scope,f"rollback:{t}","rollback",{"target_revision":0})
                    assert reply["posterior"]==old["posterior"] and reply["spent_utility_exact"]==old["spent_utility_exact"]
                    assert reply["model_identity"]==original_identity
                action=(t//2+i)%2
                observation=((t*t+t//3+j)%3)!=0
                profile=p.bf.action_profile(p.CONTRACT["action_profiles"][action])
                x=[action*p.Q,int(observation)*p.Q,*(round(v*p.Q) for v in profile),budget_q24]
                name=f"event:{t}"
                payload=dict(input_features_q24=x,input_digest=p.input_digest(x),
                    encoder_digest=reply["model_identity"],bridge_request_id=name)
                reply=mutate(reply,scope,name,"encode",payload)
                q=reply["feature_vector_q24"]
                assert len(q)==9 and all(type(v) is int and -8*p.Q<=v<=8*p.Q for v in q)
                assert q[8]==0
                for k in (3,4):
                    if reply["root_values"][("hold","emit")[k-3]] is None:assert q[k]==-2*p.Q
                records.append(dict(step=t,action=action,observation=int(observation),
                    input_features_q24=x,feature_vector_q24=q,decoded_features=reply["decoded_features"],
                    selected_action_q24=reply["selected_action_q24"],selected_action=reply["selected_action"],
                    root_values=reply["root_values"],q24_action_ambiguous=reply["q24_action_ambiguous"],
                    q24_utility_regret=reply["q24_utility_regret"],generation=reply["generation"],
                    revision=reply["revision"],posterior=reply["posterior"],
                    spent_utility_exact=reply["spent_utility_exact"],remaining_budget_exact=reply["remaining_budget_exact"],
                    already_overspent=reply["budget_decision"]["already_overspent"],
                    provider_model_identity=reply["model_identity"]))
            episodes.append(dict(scope=scope,prior=prior,budget_q24=budget_q24,records=records))
    db.close()
    if p.source_contract()!=contract:
        raise ValueError("provider source changed during fixture construction")
    body=dict(schema="hcsn.dense-budget-fixture.v1",source_contract=contract,
        fixture_generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scale=p.Q,feature_fields=p.CONTRACT["feature_fields"],action_order=["stop","hold","emit"],
        action_columns=[8,3,4],semantic_input_columns=list(range(9)),input_dimension=32,
        forced_observed_histories=True,
        observation_scope="Actual recorded events may exceed a proposed budget; no external actions are executed.",
        generation_sequence=[1,2,3],episodes=episodes,episodes_count=len(episodes),steps=8,
        cases=sum(len(e["records"]) for e in episodes),used_for_fitting=False,
        preregistered_hypothesis="E^T(I-EE^T)=0: protected semantic readout has no exact-arithmetic body contribution.",
        coupling_probe="DCT column 32 in the orthogonal hidden subspace; diagnostic only, not a task utility estimator.",
        tests=dict(semantic_atol=2e-4,body_ablation_atol=2e-4,stream_atol=2e-4,
                   decision_policy="compare exactly and retain all mismatches, including ties",
                   require_body_gain=False,require_scaling_gain=False))
    raw=json.dumps(body,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    (output/"fixture.json").write_bytes(raw+b"\n")
    print(json.dumps(dict(cases=body["cases"],episodes=len(episodes),fixture_sha256=hashlib.sha256(raw+b"\n").hexdigest())))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider-repo",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args();build(args.provider_repo,args.output)
