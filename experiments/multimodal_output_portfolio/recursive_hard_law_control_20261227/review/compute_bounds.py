"""Independent deterministic review of frozen finite-support saved candidates.

No optimizer, new candidate, sampler, encoder forward, native call or model run.
Only saved features/laws/parameters are used to check projection error bounds.
"""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import math

import sys
HERE=Path(sys.argv[2]).resolve()
if HERE.exists():
    raise FileExistsError('Use a fresh review output directory')
HERE.mkdir(parents=True)
BASE=Path(sys.argv[1]).resolve()
STUDY=BASE/'recursive_hard_law_control_20261227'
PARENT=BASE/'hard_output_gradient_20261227'
result=json.loads((STUDY/'RESULT.json').read_text())
fixture=json.loads((PARENT/'fixture.json').read_text())
parent=json.loads((PARENT/'RESULT.json').read_text())
for name,expected in result['source_sha256'].items():
    assert hashlib.sha256((BASE/name).read_bytes()).hexdigest()==expected
eta=fixture['eta'];theta=result['candidates']['shared_head_projection']['theta']
old_theta=parent['baseline_parameters'];nodes=result['nodes']

def sigmoid(x):
    return 1/(1+math.exp(-x))

def product(bits,p):
    return [math.prod(prob if b else 1-prob for b,prob in zip(row,p)) for row in bits]

def certainty(values,logits):
    s=max(logits);w=[math.exp(x-s) for x in logits];z=math.fsum(w)
    return -math.log(math.fsum(a*math.exp(-eta*v) for a,v in zip(w,values))/z)/eta

def fee(item):
    return float(Fraction(int(item['numerator']),int(item['denominator'])))

def c0(values,law):
    a,b=law['weights'];q=a/(a+b);p=b/(a+b)
    rho,kappa,amplitude=law['coefficients'];d=law['increments'][1]-law['increments'][0]
    m=q*values[0]+p*values[1];z=(values[1]-values[0])/d
    rhs=m-amplitude*math.tanh(z)**2
    low,high=-4.,4.
    def residual(y):return (1+rho)*y+kappa*y**3-rhs
    assert residual(low)<0<residual(high)
    for _ in range(100):
        mid=(low+high)/2
        if residual(mid)<0:low=mid
        else:high=mid
    return (low+high)/2

def graph(terminals):
    rows=[]
    for c,row in enumerate(fixture['rows']):
        fees=row['fees'];start=9*c
        values=[terminals[start]-fee(fees['static_total'][15])]
        for m,law in enumerate(row['laws']):
            pair=[terminals[start+1+2*m+k]-fee(fees['terminal'][m]) for k in (0,1)]
            assert all(-.35<=v<=1. for v in pair)
            values.append(c0(pair,law)-fee(fees['current'][m])-fee(fees['dynamic_root']))
        features=nodes[start]['features'][:3]
        logs=[4*sigmoid(old_theta[49+a]+math.fsum(old_theta[34+3*a+j]*features[j] for j in range(3))) for a in range(5)]
        rows.append(certainty(values,logs)-fee(fees['critic']))
    return certainty(rows,[0.,0.])

records=[];target=[];projected=[];tv_lower=[];logit_lower=[];one_sided_lower=[]
for i,node in enumerate(nodes):
    features=node['features'];bits=node['bits'];risks=node['risks']
    logits=[theta[30+m]+math.fsum(theta[18+3*m+j]*features[j] for j in range(3)) for m in range(4)]
    p_hat=[sigmoid(x) for x in logits];q_hat=product(bits,p_hat)
    q_star=node['product_q'];p_star=node['product_p']
    target_logits=[math.log(p/(1-p)) for p in p_star]
    residual=[a-b for a,b in zip(logits,target_logits)]
    m_star=math.fsum(q*r for q,r in zip(q_star,risks));m_hat=math.fsum(q*r for q,r in zip(q_hat,risks))
    h_star=-math.log(m_star)/eta;h_hat=-math.log(m_hat)/eta
    total_variation=.5*math.fsum(abs(a-b) for a,b in zip(q_star,q_hat))
    coupling=1-math.prod(1-abs(a-b) for a,b in zip(p_star,p_hat))
    assert total_variation<=coupling+1e-14
    range_r=max(risks)-min(risks)
    eps_tv=math.log1p(range_r*total_variation/m_star)/eta
    # |d CE/d logit_m| <= tanh(eta*score_range/4)/eta.
    score_range=math.log(max(risks)/min(risks))/eta
    eps_logit=math.tanh(eta*score_range/4)/eta*math.fsum(abs(x) for x in residual)
    assert h_hat>=h_star-eps_tv-1e-14 and abs(h_hat-h_star)<=eps_logit+1e-14
    loss=max(0.,h_star-h_hat)
    target.append(h_star);projected.append(h_hat);tv_lower.append(h_star-eps_tv)
    logit_lower.append(h_star-eps_logit);one_sided_lower.append(h_star-loss)
    records.append(dict(index=i,context=node['context'],name=node['name'],target_ce=h_star,projected_ce=h_hat,
        signed_error=h_hat-h_star,negative_error=loss,logit_residual=residual,
        tv=total_variation,tv_coupling_bound=coupling,ce_loss_tv_bound=eps_tv,ce_abs_logit_bound=eps_logit))
weighted_residual=0.;weighted_node_bounds=[]
for record,node in zip(records,nodes):
    weights=[node['seed']*p*(1-p)/(eta*node['risk_moment']) for p in node['p']]
    square=math.fsum(w*e*e for w,e in zip(weights,record['logit_residual']))
    coefficient=math.tanh(math.log(max(node['risks'])/min(node['risks']))/4)/eta
    weighted_bound=coefficient*math.sqrt(math.fsum(1/w for w in weights)*square)
    assert weighted_bound>=record['ce_abs_logit_bound']-1e-14
    record['weighted_residual_square']=square
    record['weighted_residual_ce_bound']=weighted_bound
    weighted_residual+=square
    weighted_node_bounds.append(record['target_ce']-weighted_bound)
saved_residual=math.fsum(x['weighted_residual'] for x in result['candidates']['shared_head_projection']['diagnostics'])
assert abs(weighted_residual-saved_residual)<1e-15
monotonicity=[]
for row in fixture['rows']:
    for law in row['laws']:
        w=[Fraction.from_float(x) for x in law['weights']]
        d=Fraction.from_float(law['increments'][1])-Fraction.from_float(law['increments'][0])
        rho,kappa,amplitude=[Fraction.from_float(x) for x in law['coefficients']]
        margin=min(w)/sum(w)*d*d-2*amplitude*Fraction(27,20)
        assert margin>0 and rho>=0 and kappa>=0 and amplitude>=0
        monotonicity.append(dict(exact_margin=str(margin),margin_float=float(margin),c0_supnorm_lipschitz=float(1/(1+rho))))
baseline=graph([n['old_value'] for n in nodes]);ideal=graph(target);actual=graph(projected)
assert abs(baseline-result['baseline_ndu'])<2e-14
assert abs(ideal-result['candidates']['product_coordinate_sweep']['global_ndu'])<2e-14
assert abs(actual-result['candidates']['shared_head_projection']['global_ndu'])<2e-14
max_tv=max(r['ce_loss_tv_bound'] for r in records)
max_logit=max(r['ce_abs_logit_bound'] for r in records)
bounds={
    'uniform_tv_loss_bound':dict(lower_ndu=ideal-max_tv),
    'uniform_logit_absolute_bound':dict(lower_ndu=ideal-max_logit),
    'monotone_graph_tv_bound':dict(lower_ndu=graph(tv_lower)),
    'monotone_graph_logit_bound':dict(lower_ndu=graph(logit_lower)),
    'monotone_graph_weighted_residual_bound':dict(lower_ndu=graph(weighted_node_bounds)),
    'monotone_graph_exact_negative_leaf_bound':dict(lower_ndu=graph(one_sided_lower))}
for name,record in bounds.items():
    record['lower_gain']=record['lower_ndu']-baseline
    record['certifies_positive_gain_in_real_arithmetic_with_exact_inputs']=record['lower_gain']>0
    record['numerical_lower_bound_holds']=record['lower_ndu']<=actual+2e-14
    assert record['numerical_lower_bound_holds']
out=dict(schema='hepta.proximal-projection-independent-review.v1',status='passed',
    scope='saved finite-support deterministic bound calculations; no retraining, new candidate, encoder, physical/native call, or frozen study rerun',
    arithmetic='ordinary binary64; analytic inequalities proven separately; these numeric bounds are not outward interval certificates',
    bound_scalar_inputs='saved JSON binary64 risks and parameters, with exact rational check of C0 box margins',
    sources={str(p.relative_to(BASE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [STUDY/'RESULT.json',STUDY/'probability_control.py',STUDY/'run_study.py',STUDY/'PROTOCOL.json',PARENT/'RESULT.json',PARENT/'fixture.json']},
    baseline_ndu=baseline,product_target_ndu=ideal,projected_ndu=actual,projected_gain=actual-baseline,
    product_to_projected_ndu_loss=ideal-actual,
    nodes_with_positive_projection_error=sum(r['signed_error']>0 for r in records),
    nodes_with_negative_projection_error=sum(r['signed_error']<0 for r in records),
    nodes_with_projected_ce_below_original=sum(r['projected_ce']<nodes[r['index']]['old_value'] for r in records),
    max_terminal_loss=max(r['negative_error'] for r in records),
    weighted_projection_residual=weighted_residual,
    monotonicity=monotonicity,bounds=bounds,terminal_records=records)
(HERE/'RESULT.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps({k:out[k] for k in ('status','baseline_ndu','product_target_ndu','projected_ndu','projected_gain','product_to_projected_ndu_loss','nodes_with_negative_projection_error','nodes_with_projected_ce_below_original','max_terminal_loss','bounds')},indent=2))
