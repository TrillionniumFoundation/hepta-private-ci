"""Off-support witness: exactly one static READ bias has opposite effects."""
import copy
from fractions import Fraction as F
import gzip
from itertools import product
import json
from math import comb

import numpy as np
import sim

def public():
    return dict(schema='joint-current-at-due-fixed-deadline-v1',id='anonymous',
                packets=[f'packet{i}.json' for i in range(6)],packet_sha256=['0'*64]*6,
                initial_budget=3,deadline=6,target_tick=6,duration=[.25]*6,drive=[-1]*6,
                prior_distance=.125,reliability=[.6]*5+[.9],read_price=[.12]*6,
                read_delay=[1]*6,repair_price=.08,latency_price=.005,failure_probability=0.)

def probability_one():
    """Use simulator's binary64 transition rows renormalized as exact fractions."""
    t=[[F(float(v)) for v in row] for row in sim.transition(0,.25,-1)]
    t=[[v/sum(row) for v in row] for row in t]
    z=[F(float(x)) for x in sim.PRIOR(31,.125)]
    for _ in range(6):
        z=[sum(a*b for a,b in zip(z,col,strict=True)) for col in zip(*t)]
    sim.require(sum(z)==1 and min(z)>=0,'hidden probability')
    return sum(a for a,b in zip(z,sim.ENV,strict=True) if b)

def probe():
    # Only the one-word off-support witness uses the legacy continuation codec.
    import checkpoint_edit
    delta=np.zeros((3,49))
    delta[1,48]=1/16
    data,rec=checkpoint_edit.apply(sim.CLEAN,delta,F(5,8))
    sim.require(rec['changed_saved_coordinates']==1 and
                checkpoint_edit.restore(data,sim.CLEAN,rec)==sim.CLEAN,'single word')
    return sim.ACTOR(checkpoint_edit.decode(data)),rec

def quality(correct,fee):
    # Here both terminal outcomes have at least 5% probability.
    sim.require(F(1,20)<correct<F(19,20),'tail support')
    mean=2*correct-1-fee
    cv=1+fee
    return [correct,mean,cv,mean-cv/4-F(7,100)]

def fixed_counterexample():
    w=public()
    actor,rec=probe()
    checks=0
    for bits,y in product(product((0,1),repeat=6),range(2)):
        orig=[]
        for s in (0,1):
            ep=w,bits,y,2*s
            old,base=sim.play(ep,sim.BASE)
            after,new=sim.play(ep,actor)
            orig.append(old)
            sim.require(old['actions']==[1]*6+[4] and old['events']==[None]*6,'original')
            sim.require(after['actions']==[1]*5+[2,4+(bits[-1]^s)] and
                        after['success']==int(y==bits[-1]^s),'probe')
            checks+=1
        sim.require(orig[0]==orig[1],'same full log')
    p=probability_one()
    E=sim.channel(.9)
    E=[[F(float(v)) for v in row] for row in E]
    # The generator uses a Bernoulli draw with the last-column entry.
    q=(1-p)*(1-E[0][1])+p*E[1][1]
    b=quality(1-p,F(base['charges']))
    a=quality(q,F(new['charges']))
    c=quality(1-q,F(new['charges']))
    sim.require(a[-1]>b[-1]>c[-1],'opposite signs')
    law_lower=min(a[-1]-b[-1],b[-1]-c[-1])
    t=F(361,800)
    tail=lambda k:sum(comb(20,i)*t**i*(1-t)**(20-i) for i in range(k+1))
    sim.require(tail(4)<F(1,20)<tail(5),'decision')
    return dict(code=sim.sha(open_bytes()),original=rec['base']['sha256'],
                modified=rec['edited']['sha256'],depth_checks=checks,
                coordinate='b2[1]',delta='1/16',true_p1=float(p),
                fields=['success','mean','CVaR95','J'],
                cases={key:list(map(float,row)) for key,row in
                       [('observed',b),('normal',a),('inverted',c)]},
                minimum_gap=float(law_lower),safe_error=[float(tail(k)) for k in (4,5)])

def open_bytes():
    from pathlib import Path
    return Path(__file__).read_bytes()

if __name__=='__main__':
    print(json.dumps(fixed_counterexample(),sort_keys=True,indent=2,allow_nan=False))
