"""Bound the unavoidable two-preference regret in the same observed Hepta generator."""
import argparse
from fractions import Fraction as Q
import json
from pathlib import Path
import sys
import tempfile

from replay_joint_portfolio import read, unpack


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    project=Path(__file__).resolve().parent
    head, all_data=project/"joint-head-control", project/"full-action-tree"
    sys.path.insert(0,str(head))
    from model import Model
    cert = read(head/"CONTINUATION-ROOT-CERTIFICATE.json")
    endpoints = [cert[0],cert[-1]]
    penalty=[Q(c["opposite_initial_decision"]["lower_inverse_penalty"]) for c in endpoints]
    lower=penalty[0]*penalty[1]/sum(penalty)
    grid=2**48
    with tempfile.TemporaryDirectory(prefix="hepta-robust-pref-") as d:
        root=Path(d)
        unpack(root,all_data,{r["file"]: r for r in read(all_data/"PORTABLE-MANIFEST.json")})
        m=[Model(root/"run",head/"portable","fit",continuation_utility=c["continuation_utility"]) for c in endpoints]
        stop=[model.stopped(2.,2.,True) for model in m]
        opt_lower=[Q(c["global_inverse_bounds"][0]) for c in endpoints]
        tables=[model.bellman(z,True,word=())[1] for model,z in zip(m,stop)]
        stop_value=[Q(model.bellman(z,True,word=())[0]) for model,z in zip(m,stop)]
        r0=m[0].risk(2.,tables[0])[0][1]
        assert r0 < .75
        rows=[]
        for word in m[0].words[1:]:
            terminal=[model.bellman(z,True,word=word) for model,z in zip(m,stop)]
            intercept=[s-o for s,o in zip(stop_value,opt_lower)]
            slope=[Q(v[0])-s for v,s in zip(terminal,stop_value)]
            weights={0,grid}
            if slope[0]!=slope[1]:
                crossing=(intercept[1]-intercept[0])/(slope[0]-slope[1])
                near=(grid*crossing).__floor__()
                weights.update(k for k in (near,near+1) if 0<k<grid)
            best=min((max(b+Q(k,grid)*a for b,a in zip(intercept,slope)),k) for k in weights)
            rows.append((*best,word,terminal[0][1],intercept,slope))
        for ub,k,word,table,intercept,slope in sorted(rows,key=lambda v:v[0]):
            p=Q(k,grid)
            r1=m[0].risk(2.,table)[0][1]
            risk_upper=(1-p)*Q(r0)+p*Q(r1)
            if risk_upper <= Q(3,4):
                break
        else:
            raise ArithmeticError("No feasible mixture")
        assert lower <= ub
        pack=lambda x: {"rational":str(x),"approx":float(x)}
        result={"scope":"FIT 16 observed opportunities, common unknown continuation preference in {0,1/16}, same policy and one same gain in [.5,2] across both preferences, conditional squared MMD cap 3/4. Root lottery STOP versus a single known word gives observable first actions. Regret is in inverse-utility units.",
                "forced_opposite_lower_penalties":list(map(pack,penalty)),"all_causal_minimax_regret_lower":pack(lower),
                "feasible_minimax_regret_upper":pack(ub),"one_feasible_gain":2.,"continue_word":word,
                "probability_of_continue":pack(p),"risk_upper_from_convexity":pack(risk_upper),
                "endpoint_regret_uppers":[pack(b+p*a) for b,a in zip(intercept,slope)],
                "eligible_initial_words":len(rows),"deterministic_first_action_minimax_lower":pack(min(penalty))}
    with args.output.open("x") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
    print(json.dumps(result))


if __name__=="__main__":
    main()
