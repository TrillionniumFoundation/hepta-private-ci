"""Exact free-cost frontier for all five second actions on the measured model."""
import json
from fractions import Fraction as F
from pathlib import Path
import sys

import numpy as np

from model import Portfolio, g, positive_definite


def slope(model,x,v):
    w,gw,_,_,_=model.evaluate(x,True)
    return -(gw@v)/(w*w)


def frontier(path):
    m=Portfolio(path)
    static=Portfolio(path,True)
    assert positive_definite(m.Qred)
    maxrisk=max(m.evaluate(np.asarray(x,dtype=object),True)[2] for x in m.pure)
    assert maxrisk<F(7,10)
    # All four modality actions cost the same. Text has least conditional
    # inverse payoff in each event stratum, so it dominates the other three.
    text=m.child[:,4]
    assert all(text[b]<m.child[b,a] for b in (0,1) for a in (1,2,3))
    displacement=m.child[:,0]-text
    beneficial=[b for b in (0,1) if displacement[b]<0]
    assert len(beneficial)<=1
    benefit=beneficial[0] if beneficial else None
    hprime0=sum(m.p[b]*displacement[b]/(1+text[b]/4)**2 for b in (0,1))
    if benefit is not None:
        assert hprime0<0
    else:
        assert min(displacement)>0
    region_breaks=[F(130),F(145)]
    if benefit is not None:
        region_breaks.insert(1,130+15*m.p[benefit])
    def weights(budget,role):
        delta=(budget-130)/15
        if role=="static":
            return np.array([delta if benefit is not None else F(0),F(0),F(0),F(0)],dtype=object)
        x=np.full(8,F(0),dtype=object)
        if benefit is not None:
            x[4*benefit]=delta if role=="robust_cost" else min(F(1),delta/m.p[benefit])
        return x
    def record(B,role,x):
        part=static if role=="static" else m
        w,_,r,_,c=part.evaluate(x,True)
        prob=list(part.weights(x)[:,0])
        assert c<=B and r<=maxrisk
        return {"shared_prob_by_bit":list(map(str,prob)),"expected_cost":float(c),"R":float(r),"U":float(1/w),
                "worst_event_frequency_expected_cost":float(130+15*max(prob))}
    rows=[]
    for B in sorted(set(region_breaks+list(map(F,(131,134,137,140,142,144))))):
        rows.append({"budget":str(B),**{k:record(B,k,weights(B,k)) for k in ("feedback","static","robust_cost")}})
    sim={}
    if benefit is not None:
        for B in [F(130),F(134),130+15*m.p[benefit]]:
            x=weights(B,"feedback")
            v=np.zeros(8,dtype=object)
            v[4*benefit]=1/(15*m.p[benefit])
            sim[str(B)]=float(slope(m,x,v))
    return {"maximum_R_over_full_five_action_product":float(maxrisk),"reference_R_cap":"7/10",
            "text_dominates_equal_cost_actions":True,"shared_improves_bits":beneficial,
            "static_inner_derivative_at_zero":str(hprime0),"budget_breaks":list(map(str,region_breaks)),
            "positive_slope_segment_dU_dB":sim,"table":rows}


if __name__=="__main__":
    fit,test,out=map(Path,sys.argv[1:])
    result={name:frontier(p) for name,p in [("fit",fit),("test_reoptimized_descriptive",test)]}
    out.write_text(json.dumps(result,indent=2)+"\n")
    for k,r in result.items(): print(k,r["budget_breaks"],r["shared_improves_bits"],r["positive_slope_segment_dU_dB"])
