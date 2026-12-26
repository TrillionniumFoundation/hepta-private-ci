"""Pure synthetic block/ablation/bootstrap checks; no checkpoint or optimizer."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import importlib.util
import json
from fractions import Fraction as F
from pathlib import Path
import resource
import signal
import time
import numpy as np
import baseline_certificate as cert
import fixed_eta_certificate as fixed
import safety_envelope as envelope
import research_io as iohelper

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('qualification_statistics',HERE/'statistics.py')
stats=importlib.util.module_from_spec(spec);spec.loader.exec_module(stats)


def toy(p,q):
    return {'keys':[(0,F(0)),(1,F(0))],
        'masks':[[True,True,False,False,True,True],[True,False,False,False,True,True]],
        'edges':[[None,[(F(1),1,F(0))],None,None,None,None],[None]*6],
        'posterior':[p,q],'baseline':bytes([5,5])}


def exact_metrics(pmfs,weights):
    pooled=cert.pool(pmfs,[F(float(w)) for w in weights])
    answer=cert.metrics(pooled)
    return np.array([float(answer[k]) for k in ('mean','cvar','calls','J')])


def main():
    cpu=time.process_time();resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30));signal.alarm(60)
    worlds=[toy(F(99,100),F(1)),toy(F(1,10),F(19,20))]
    for world in worlds:cert.validate_world(world)
    before=[cert.distribution(w,w['baseline']) for w in worlds]
    eta=cert.eta_optimizer(cert.pool(before)['payoff'])
    assert eta==1 and cert.eta_optimizer(before[0]['payoff'])==-1
    base=[cert.baseline_values(w,eta) for w in worlds]
    actions=[bytes([1,5])]*2
    blocks=[fixed.check([w],[a],[b],eta) for w,a,b in zip(worlds,actions,base)]
    whole=cert.certify(worlds,actions,base,require_all_states=True)
    assert sum((r['support_gain'] for r in blocks),F(0))/2==whole['support_gain']
    rejected=False
    try:cert.certify(worlds[:1],actions[:1],base[:1])
    except AssertionError as exc:rejected='pooled baseline eta' in str(exc)
    assert rejected
    assert all('candidate' not in r and 'actual_J_gain' not in r for r in blocks)
    feature=np.zeros(49);feature[-1]=1
    group={'nodes':[(0,0),(0,1)],'feature':feature,'scores':[0,.3,0,0,-.2,.2],
        'effective':{1,5},'safe':{1},'unsafe':{5},'baseline':1}
    old_baseline=[{'advantage':[[None,F(0),None,None,None,F(1)],
                              [None,F(0),None,None,None,F(-1)]]}]
    full=envelope.safety_rows([group])
    old=envelope.occupancy_safety_rows([group],old_baseline,[[F(1),F(0)]])
    assert len(full)==1 and full[0]['loser']==5 and not old
    pmfs=[{'payoff':{F(-1):F(1,100),F(1):F(99,100)},'calls':F(1)},
          {'payoff':{F(-2):F(1,2),F(1):F(1,2)},'calls':F(2)},
          {'payoff':{F(0):F(1)},'calls':F(3)},
          {'payoff':{F(1):F(1)},'calls':F(4)}]
    other=[{'payoff':{r-F(1,8):p for r,p in d['payoff'].items()},'calls':d['calls']} for d in pmfs]
    rows=[{'laws':{'learned':{'a':iohelper.pmf_record(a),'b':iohelper.pmf_record(b)}}} for a,b in zip(pmfs,other)]
    weights=np.array([[.25,.25,.25,.25],[1.,0.,0.,0.],[0.,1.,0.,0.],
                      [.5,0.,.5,0.],[0.,0.,.25,.75]])
    arrays={key:stats.bootstrap_draws(rows,'learned',key,weights,2) for key in ('a','b')}
    exact_a=np.stack([exact_metrics(pmfs,w) for w in weights])
    exact_b=np.stack([exact_metrics(other,w) for w in weights])
    error=max(float(np.max(np.abs(arrays['a']-exact_a))),float(np.max(np.abs(arrays['b']-exact_b))))
    assert error<1e-14
    assert np.max(np.abs((arrays['a']-arrays['b'])-(exact_a-exact_b)))<1e-14
    conditional_risk=sum((cert.metrics(d)['cvar'] for d in pmfs),F(0))/4
    assert cert.metrics(cert.pool(pmfs))['cvar']==2 and conditional_risk!=2
    radii={}
    for width in (8,12):
        radius,evidence=stats.hoeffding_radius(width,1024,36)
        assert radius*radius>=F(width*width*evidence['log_upper_integer'],2048)
        assert F(evidence['exp_lower_partial_sum'])>=F(evidence['required_exp_threshold'])
        radii[str(width)]=evidence
    paths=('baseline_certificate.py','fixed_eta_certificate.py','safety_envelope.py','statistics.py',
           'aggregate_test.py','research_io.py','qualify_protocol_components.py')
    result={'schema':'hepta-safe-margin-protocol-components-qualification-v6','status':'PASS',
        'fixed_global_eta':str(eta),'block_support_gains':[str(r['support_gain']) for r in blocks],
        'pooled_support_gain':str(whole['support_gain']),
        'per_block_eta_reselection_negative_control_rejected':rejected,
        'old_occupancy_ablation_excludes_unvisited_alias_constraint':True,
        'bootstrap_hand_chosen_count_vectors':weights.tolist(),'bootstrap_metric_rows':10,
        'bootstrap_max_abs_error':error,'pooled_CVaR':'2','mean_conditional_CVaR':str(conditional_risk),
        'Hoeffding_exact_outward_checks':radii,'real_checkpoints':0,'real_worlds':0,
        'Actor_calls':0,'scientific_fits':0,'fresh_selection_test_worlds':0,
        'sources':{name:iohelper.pin((HERE/name).read_bytes()) for name in paths},
        'CPU_seconds':time.process_time()-cpu}
    iohelper.save(HERE/'PROTOCOL_COMPONENTS_FUNCTIONAL_QUALIFICATION.json',result)
    signal.alarm(0)
    print(json.dumps({k:v for k,v in result.items() if k not in ('sources','bootstrap_hand_chosen_count_vectors','Hoeffding_exact_outward_checks')}))


if __name__=='__main__':main()
