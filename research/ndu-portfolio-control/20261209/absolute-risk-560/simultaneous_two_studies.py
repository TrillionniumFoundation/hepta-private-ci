"""A union bound over the relative and absolute pre-specified families with an equal error allocation."""
from decimal import Decimal as D,localcontext
from pathlib import Path
import json,sys
def read(p):return json.loads(p.read_bytes())
def rebudget(witnesses):
    # Same observations, centers, lambda family and numerical guards; halve the old family's alpha.
    return min(D(v['radius'])+D(2).ln()/D(v['lambda']) for v in witnesses)
def main(relative,absolute,bridge,output):
    reg,abs0,num=read(relative),read(absolute),read(bridge)
    assert reg['clusters']==3186 and abs0['groups']==560 and num['verified_public_inputs']==560
    r=reg['all_registered_wagers'];guard=D(reg['numeric_reporting_guard'])
    def rel(k,direction):
        return D(r[k]['estimate'])+direction*(rebudget(r[k]['lambda_witnesses'])+guard+D('1e-24'))
    rlo,rhi=rel('R',-1),rel('R',1);wlo,whi=rel('inverse_lower',-1),rel('inverse_upper',1)
    h=rebudget(abs0['witnesses'])+max(D(abs0['rounding_guard']),D(num['external_numerical_bound_inflation_upper']))+D('1e-24')
    c=D(abs0['risk_RB']);alo,ahi=c-h,c+h
    res={'relative_family_alpha':'0.025','absolute_family_alpha':'0.025','familywise_coverage_at_least':'0.95',
        'new_absolute_candidate_risk':[str(alo),str(ahi)],'implied_absolute_baseline_risk':[str(alo-rhi),str(ahi-rlo)],
        'candidate_minus_baseline_risk':[str(rlo),str(rhi)],'candidate_minus_baseline_recursive_inverse':[str(wlo),str(whi)],
        'exact_candidate_cost':abs0['exact_average_cost'],'absolute_caps':{str(x):'feasible' if ahi<=x else 'infeasible' if alo>x else 'inconclusive' for x in (D('.65'),D('.70'))},
        'interpretation':'A single supplementary union over four relative endpoints and two absolute endpoints, five fixed wagers per endpoint. No new lambda, no model refit, no additional observation look.'}
    with output.open('x') as f:json.dump(res,f,indent=2);f.write('\n')
    print(json.dumps(res))
if __name__=='__main__':
    with localcontext() as ctx:
        ctx.prec=80
        main(*(Path(v) for v in sys.argv[1:]))
