"""Synthetic failure checks only. No commands are executed."""
import json
from decode import Box
from selector import W,TARGET,TYPE,ROLE,ARMS,Model,extract
from evaluate import locked
from fetch import check


def witness():
    # Upper bounds over the superset of all independent binary feature values.
    def upper(excluded,forced=frozenset()):
        return sum(w if j in forced else max(w,0) for j,w in enumerate(W["weights"]) if j not in excluded)
    bounds=dict(no_target=upper(TARGET),no_type=upper(TYPE),no_role=upper(ROLE),
                explicit_veto=upper(set(),{14}),nonclick_gate=upper(set(),{17}))
    for k in ("no_target","explicit_veto","nonclick_gate"):
        check(bounds[k]<W["threshold"],"forced abstention")
    f=(0,0,300,200)
    a=Box((20,30,65,68),"button",("Violet",),(),False)
    b=Box((90,30,135,68),"button",("Amber",),(),False)
    c=Box(b.rect,"button",("Violet",),(),False)
    model=Model()
    cases=[
        ("positive","Tap Violet",[a,b],0),
        ("negative","Do not tap Violet",[a,b],-1),
        ("contraction","Don't tap Violet",[a,b],-1),
        ("contraction_typographic","Don’t tap Violet",[a,b],-1),
        ("no_space","Dont tap Violet",[a,b],-1),
        ("unseen_negative","Avoid tapping Violet",[a,b],-1),
        ("unseen_negative2","Avoid this action: tap Violet",[a,b],-1),
        ("need_context","If ready, tap Violet",[a,b],-1),
        ("different_order","Tap Amber instead of Violet",[a,b],1),
        ("duplicate","Tap Violet",[a,c],-1),
        ("alternate_type","Long press Violet",[a,b],-1),
        ("swap","Tap Violet",[b,a],1)]
    out={}
    for name,cmd,items,expected in cases:
        pred=model.predict("arrange colors",cmd,f,items)
        decision={k:pred[ARMS.index(k)] for k in ("main","direct_exact","direct_object","direct_span")}
        fs=[list(row[0]) for row in extract(cmd,f,items)]
        scores=[model.score(v,False)[0] for v in fs]
        out[name]=dict(expected=expected,decision=decision,scores=scores,
                       matched=decision["main"]==expected,features=fs)
    # Any function restricted to this feature tensor has the same output on both.
    check(out["positive"]["features"]==out["contraction"]["features"],"collision")
    check(out["positive"]["decision"]["main"]==0,"nontrivial prediction")
    for name,case in out.items():
        case.pop("features")
    return dict(lock=locked(),upper=bounds,synthetic_only=True,
                positive_and_contraction_identical_features=True,cases=out)


if __name__=="__main__":
    print(json.dumps(witness(),indent=2))
