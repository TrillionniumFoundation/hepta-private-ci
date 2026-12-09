"""Combine three confidence families to cover every public root mixture at once."""
import json,sys
from decimal import Decimal as D,localcontext
from pathlib import Path
def read(p):return json.loads(p.read_text())
def run(relative,absolute,bridge,curve):
    a,b,n,s=map(read,(relative,absolute,bridge,curve))
    assert a['clusters']==s['clusters']==3186 and b['groups']==n['verified_public_inputs']==560
    # Moving a .05 family to .02 adds log(2.5)/lambda to every already fixed endpoint.
    guard=D('1e-24')
    def radius(w):
        return min(D(v['radius'])+D('2.5').ln()/D(v['lambda']) for v in w)+guard
    r=a['all_registered_wagers']
    def endpoint(name,sgn):
        return D(r[name]['estimate'])+sgn*(radius(r[name]['lambda_witnesses'])+D(a['numeric_reporting_guard']))
    l,h=endpoint('R',-1),endpoint('R',1)
    wl,wh=endpoint('inverse_lower',-1),endpoint('inverse_upper',1)
    H=radius(b['witnesses'])+max(D(b['rounding_guard']),D(n['external_numerical_bound_inflation_upper']))
    A=D(b['risk_RB'])-H;B=D(b['risk_RB'])+H;d=D(s['D_one_sided_99_upper']);assert d>=0 and l<=h
    u=min(D(1),max(D(0),(d-h)/(2*d))) if d else (D(1) if h<0 else D(0))
    lower=A-(1-u)*h-u*(1-u)*d-guard
    # Every lambda above this threshold obeys cap since R(lambda) <= B-(1-lambda)l.
    out={}
    for cap in (D('.65'),D('.70')):
        t=None
        if l<0 and B+guard<=cap:t=max(D(0),D(1)-(cap-B-guard)/(-l))
        out[str(cap)]={'outcome':'all mixtures violate' if lower>cap else 'candidate meets' if B+guard<=cap else 'inconclusive',
            'certified_feasible_lambda_from_sufficient_linear_bound':str(t+guard) if t is not None and t>0 else str(t) if t is not None else None,
            'greatest_utility_feasible_lambda':'1' if B+guard<=cap and wh<0 else None}
    return {'coverage':'at least 0.95 simultaneously, under the seed independence and fixed target law assumptions',
        'alpha_relative_absolute_curvature':['.02','.02','.01'],'relative_risk':[str(l),str(h)],'relative_inverse':[str(wl),str(wh)],
        'absolute_candidate_risk':[str(A),str(B)],'absolute_baseline_risk':[str(A-h-guard),str(B-l+guard)],
        'D_upper':str(d),'D_estimate_interval':s['D_estimate_interval'],'lower_envelope_minimizer':str(u),
        'uniform_lower_bound_all_mixtures':str(lower),'caps':out}
if __name__=='__main__':
    with localcontext() as c:
        c.prec=75
        result=run(*(Path(v) for v in sys.argv[1:5]))
        with Path(sys.argv[5]).open('x') as f:json.dump(result,f,indent=2);f.write('\n')
        print(json.dumps(result))
