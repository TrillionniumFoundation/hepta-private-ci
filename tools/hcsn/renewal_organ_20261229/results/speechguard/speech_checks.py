"""Small exhaustive independent checks. All inputs synthetic."""
from itertools import product,combinations
from fractions import Fraction as F
from math import comb
from speech_policy import profile,check,action,score,NAMES,CHOICES,menu
from speech_guard import passage,stop_rule,adverse,certify_verified,drift_gate

def audit():
    networks=states=0
    for D in range(1,10):
        for W in range(D+1):
            n=max(D,97)
            model=passage(n,D,W)
            events=[0]*(D+1)
            for wins in combinations(range(D),W):
                bits=[i in wins for i in range(D)]
                x=0
                for q,v in enumerate(bits,1):
                    x+=v
                    if 100*x>n+10*q:events[q]+=1;break
                z=stop_rule(n,D,bits,D)
                if 100*x>n+10*q:
                    check(z['q']==q and z['x']==x and z['status']=='FINITE_POSITIVE','stopping')
                else:check(z['status'] in ('REVERT','DO_NOT_START'),'failure')
                states+=1
            for t in (50,90,95,99,100):
                first=next((j for j in range(1,D+1)
                            if 100*sum(events[:j+1])>=t*comb(D,W)),None)
                check(model['first'].get(t,{}).get('cap')==first,'passage')
            networks+=1
    return dict(cases=networks,bitstreams=states)

def tilted():
    rows=[[-201,99,99,-1],[-1,-1,99],[-1,99]]
    r=profile(rows,-201)
    # Every extremal sign pattern. For odd group size one sign may be zero.
    local=[]
    for g in rows:
        local.append([sum((100+5*x)*y for x,y in zip(signs,g))
                      for signs in product([-1,0,1],repeat=len(g)) if sum(signs)==0])
    trials=0
    for equal in [False,True]:
        for eps in (0,1):
            q=r['signed']['5_'+str(eps)]
            for rho in (0,F(1,10),F(1,2),F(9,10)):
                low=None
                for perm in product(*local):
                    for weights in product([-rho,rho],repeat=len(rows)):
                        z=sum((1+w)*F((1000-eps)*m-eps*len(g)*100*201,
                                       len(g) if equal else 1) for m,g,w in zip(perm,rows,weights))
                        if low is None or z<low:low=z
                        trials+=1
                if equal:
                    a=q['equal_sum_q'][0]-rho*q['equal_abs_q'][1]
                    b=q['equal_sum_q'][1]-rho*q['equal_abs_q'][0]
                    check(a<=low<=b,'equal rounding')
                else:
                    check(q['item_sum']-rho*q['item_abs']==low,'item profile')
                outcome=drift_gate(r,5,eps,rho,'equal' if equal else 'item')
                check(not outcome.startswith('PASS') or low>0,'gate')
    return trials

def replies():
    tested=0
    for p in product(range(4),repeat=4):
        for y in range(5):
            for policy in CHOICES:
                asks=[]
                def callback(u):
                    asks.append(u)
                    return u==y
                j,q=action(p,policy,callback)
                check(q==len(set(asks))==len(asks) and p[0] not in asks,'duplicate question')
                check(j==(y if y in menu(p,policy) else p[0]),'fallback')
                tested+=1
    return tested

def noise():
    tests=0
    for D in range(1,8):
        for w in range(D+1):
            for l in range(D-w+1):
                p=adverse(40,D,w,l)
                bounds=[None]*(D+1)
                for v in product([0,1],repeat=D):
                    e=sum(t!=int(i<w) for i,t in enumerate(v))
                    net=100*(sum(v[:w])-2*sum(v[w:w+l]))-40-10*D
                    check(certify_verified(40,D,sum(v),e)['worst_net_hundredths']<=net,'partial guarantee')
                    for k in range(e,D+1):
                        bounds[k]=net if bounds[k] is None else min(net,bounds[k])
                    tests+=1
                check(max([i for i,x in enumerate(bounds) if x>0]+[-1])==p['max_profitable_flips'],'noise')
    return tests

def run():
    return dict(passage=audit(),adversarial_patterns=noise(),feedback_cases=replies(),tilt_assignments=tilted())
