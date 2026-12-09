"""Jointly select and bound the continuous text decoder gain and all causal controls."""
import heapq
import json
import math
from pathlib import Path
import sys

from model import Model

CAPS=(.65,.70,.75,1.,2.)
EPS=5e-7

def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')


def joint(m,word=None,*,allow_initial_stop=True):
    seen={};table=None;upper=1e99;gain=None
    def point(v):
        nonlocal table,upper,gain
        if v in seen:return
        w,pi=m.bellman(m.stopped(v,v,True),True,word=word,allow_initial_stop=allow_initial_stop)
        seen[v]=w
        if w<upper:upper,table,gain=w,pi,v
    def low(x,y):return m.bellman(m.stopped(x,y,False),False,word=word,allow_initial_stop=allow_initial_stop)[0]
    for x in (.5,1.,1.25,2.):point(x)
    queue=[(low(.5,2.),.5,2.)]
    while upper-queue[0][0]>EPS and len(queue)<4096:
        _,a,b=heapq.heappop(queue);c=(a+b)/2
        point(c)
        for x,y in [(a,c),(c,b)]:heapq.heappush(queue,(low(x,y),x,y))
    lower=queue[0][0]
    return dict(gain=gain,W_upper=upper,W_lower=lower,complete=upper-lower<=EPS,boxes=len(queue),
                inverse_gap=upper-lower,gain_grid=dict(sorted(seen.items())),partition=sorted(queue)),table


def profile(m,s,p):
    wlo=m.bellman(m.stopped(s,s,False),False,table=p)[0]
    whi=m.bellman(m.stopped(s,s,True),True,table=p)[0]
    r,ids=m.risk(s,p)
    words=[m.words[i] for i in ids]
    return dict(gain=s,W_interval=[wlo,whi],U_interval=[math.nextafter(1/whi,-math.inf),math.nextafter(1/wlo,math.inf)],R_interval=r,terminals=ids,
                costs=[65+sum(40 if a=='shared' else 25 for a in word) for word in words],
                feasible_caps=[b for b in CAPS if r[1]<=b])


def run(t,dest):
    dest.mkdir(exist_ok=False)
    parent=t/'joint-head-control-v1/decoder-coordinates-v2'
    fit=Model(t/'run',parent,'fit')
    solve,p=joint(fit)
    save(dest/'FIT-POLICY.json',p)
    fixed_result,pt=joint(fit,('text',)*3)
    solve['text_text_text_joint']=fixed_result
    gain=solve['gain']
    c=fit.stopped(gain,gain,True)
    all_static=[fit.bellman(c,True,word=w)[0] for w in fit.words]
    si=min(range(len(all_static)),key=all_static.__getitem__)
    _,ps=fit.bellman(c,True,word=fit.words[si])
    _,p1=fit.bellman(fit.stopped(1.,1.,True),True)
    policies={'joint':(gain,p),'original-head-best-feedback':(1.,p1),'best-static-at-joint-gain':(gain,ps),
              'best-head-on-text-text-text':(fixed_result['gain'],pt)}
    solve['best_static_word_at_selected_gain']=fit.words[si]
    solve['all_static_inverse_upper_at_selected_gain']=all_static
    solve['fit']={k:profile(fit,s,pi) for k,(s,pi) in policies.items()}
    solve['global_caps_certified']=solve['fit']['joint']['feasible_caps'] if solve['complete'] else []
    save(dest/'FIT.json',solve)
    print('FIT',gain,solve['inverse_gap'],solve['fit']['joint'],flush=True)
    test=Model(t/'run',parent,'test')
    frozen={k:profile(test,s,pi) for k,(s,pi) in policies.items()}
    save(dest/'FROZEN-TEST.json',frozen)
    print('TEST',frozen['joint'],flush=True)


if __name__=='__main__':run(*(Path(v) for v in sys.argv[1:]))
