"""Bellman targets in the original E6 score system, with fixed legal terminals."""
from fractions import Fraction as F
import numpy as np
import risk_graph as risk


def original_scores(output,sigmoid):
    p=float(sigmoid(output[3]))
    return [0.,*map(float,output[:3]),1-2*p,2*p-1]


def compile_teacher(world,sigmoid,eta,shadow_price):
    assert shadow_price>=0
    cost=F(1,100)+shadow_price
    law,posterior,aug=world['law'],world['posterior'],world['augmented']
    base=[original_scores(o,sigmoid) for o in world['out']]
    terminal=[]
    for i,scores in enumerate(base):
        mask=[law['masks'][i][a] and a in (0,4,5) for a in range(6)]
        assert any(mask),'this interface requires at least one legal terminal'
        terminal.append(int(np.argmax(np.where(mask,scores,-np.inf))))
    size=len(aug['keys']);values=[F(0)]*size;targets=[[None]*3 for _ in range(size)];actions=bytearray(size)
    for n in range(size-1,-1,-1):
        i,fee=aug['keys'][n];p=posterior[i]
        scale,_,baseline=risk.terms(fee,eta);assert scale>0
        plus=1-fee-5*max(fee-1-eta,F(0));minus=-1-fee-5*max(fee+1-eta,F(0))
        utilities={0:baseline,4:(1-p)*plus+p*minus,5:p*plus+(1-p)*minus}
        t=terminal[i];anchor=F(float(base[i][t]));terminal_utility=utilities[t]
        chosen,best=t,terminal_utility-cost
        scores=[F(float(v)) for v in base[i]]
        for a in (1,2,3):
            if law['masks'][i][a]:
                expected=sum((probability*values[child] for probability,child,_ in aug['edges'][n][a]),F(0))
                targets[n][a-1]=anchor+(expected-terminal_utility)/scale
                scores[a]=targets[n][a-1]
                value=expected-cost
                if value>best or value==best and a<chosen:chosen,best=a,value
        available=[a for a in range(6) if law['masks'][i][a]]
        exact_argmax=max(available,key=lambda a:(scores[a],-a))
        assert exact_argmax==chosen,'exact score mapping must preserve masked first-argmax'
        values[n],actions[n]=best,chosen
    return {'actions':bytes(actions),'targets':targets,'root':values[0],
            'terminal_actions':terminal,'exact_argmax_checks':size,'cost':cost}
