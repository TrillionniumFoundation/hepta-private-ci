"""Compile a specific finite-law policy into the unmodified 1,111-row inference ABI."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
from history_only_controller_v1.policy import FrozenHistoryPolicy,POLICY_DENOMINATOR,all_histories


def compile_policy(certificate, public_sha, *, comparator=False):
    report=json.loads(certificate.read_bytes())["fit"]
    budget=F(161,250)
    trained=report["budgets"][str(budget)]
    if comparator:
        rule=report["risk_boundaries"]["static"]
        assert F(rule["minimum_true_error_interval"][0])>budget
        weights=list(map(F,rule["point"]))
        assert weights[0]==weights[1]
        name="static_fit_minimum_joint_risk"
    else:
        rule=trained["feedback"]
        assert rule["status"]=="certified_feasible" and F(rule["risk_upper"])<=budget and rule["gap"]<=1e-9
        assert trained["static"]["status"]=="infeasible"
        weights=list(map(F,rule["point"]))
        name="maximum_recursive_utility_under_fit_risk_cap"
    assert len(weights)==2 and all(0<=w<=1 and (w*POLICY_DENOMINATOR).denominator==1 for w in weights)
    rows={}
    for h in all_histories():
        legal=h.legal_actions()
        if not h.word:
            mass={"shared":POLICY_DENOMINATOR}
        elif len(h.word)==1 and h.word[0][0]=="shared":
            bit=h.word[0][1];audio=int(weights[bit]*POLICY_DENOMINATOR)
            mass={"audio":audio,"text":POLICY_DENOMINATOR-audio}
        else:
            mass={"stop":POLICY_DENOMINATOR}
        assert set(mass).issubset(set(legal))
        rows[h.key]={"actions":list(legal),"numerators":[mass.get(a,0) for a in legal]}
    table={"schema":"hepta.general-history-law.integer-policy.v1","bits":48,"denominator":str(POLICY_DENOMINATOR),"rows":rows}
    policy=FrozenHistoryPolicy.from_solver_table(public_sha,table,{"study":"hepta.direct-deployed-harmonic.v1","role":name,
        "source_certificate_sha256":hashlib.sha256(certificate.read_bytes()).hexdigest(),"conditional_fit_cap":str(budget),"trained_audio_probabilities_by_bit":list(map(str,weights))})
    assert policy.solver_table()==table
    return policy


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--certificate",required=True,type=Path)
    cli.add_argument("--public-tensor-sha",required=True)
    cli.add_argument("--output",required=True,type=Path)
    cli.add_argument("--comparator",action="store_true")
    args=cli.parse_args()
    obj=compile_policy(args.certificate,args.public_tensor_sha,comparator=args.comparator)
    with args.output.open("x") as handle:json.dump(obj.payload(),handle,sort_keys=True,indent=2)
