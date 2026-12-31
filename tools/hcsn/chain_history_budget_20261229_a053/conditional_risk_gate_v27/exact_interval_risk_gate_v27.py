#!/usr/bin/env python3
"""Exact conditional-risk gate checks; no neural execution or task samples."""
import json,math,pathlib,platform,resource,signal,time
from fractions import Fraction as F
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CPU,(20,21))
signal.alarm(30)
started=time.monotonic()
base=pathlib.Path('/tmp/a053-interval-risk-v27')
low,mid,high=F(.6),F(.8),F(.9)

def posterior(q,p,y):
    return p*q/(p*q+(1-p)*(1-q)) if y>0 else (1-p)*q/((1-p)*q+p*(1-q))

def envelope(interval,ps,hs,y):
    corners=[h+(1-2*h)*q for h in hs for q in interval]
    a,b=min(corners),max(corners)
    return (posterior(a,ps[0],y),posterior(b,ps[1],y)) if y>0 else (posterior(a,ps[1],y),posterior(b,ps[0],y))

def reference(ab,p,h,y):
    a,b=ab;hn,hd=h.numerator,h.denominator;pn,pd=p.numerator,p.denominator
    a,b=(hd-hn)*a+hn*b,hn*a+(hd-hn)*b
    a,b=(pn*a,(pd-pn)*b) if y>0 else ((pd-pn)*a,pn*b)
    g=math.gcd(a,b)
    return a//g,b//g

def accepts(a,b,c):
    return c==1 and a>=0 or c==-1 and b<=0

profiles=[
    ('known_high_hazard',(mid,mid),(F(1,4),F(1,4)),[(mid,F(1,4))]),
    ('bounded_markov',(low,high),(F(0),F(1,4)),[(p,h) for p in [low,mid,high] for h in [F(0),F(1,8),F(1,4)]]),
    ('unrestricted_flip',(low,high),(F(0),F(1)),[(p,h) for p in [low,mid,high] for h in [F(0),F(1,4),F(1)]]+['forced_3_7','varying'])
]
results=[]
for name,ps,hs,specs in profiles:
    frontier=[((F(1,2),F(1,2)),[(1,1)]*len(specs))]
    bydepth=[]
    for depth in range(1,11):
        new=[];count={'depth':depth,'prefixes':0,'containment_checks':0,'admitted_changes':0,'rejected_changes':0,'accepted_risk_checks':0}
        for old,states in frontier:
            for y in [-1,1]:
                interval=envelope(old,ps,hs,y);assert 0<=interval[0]<=interval[1]<=1
                a,b=2*interval[0]-1,2*interval[1]-1
                nextstates=[]
                for spec,state in zip(specs,states):
                    if spec=='forced_3_7':p,h=mid,F(int(depth in [3,7]))
                    elif spec=='varying':p,h=(low if depth%2 else high),F(int(depth%3==0))
                    else:p,h=spec
                    assert ps[0]<=p<=ps[1] and hs[0]<=h<=hs[1]
                    ab=reference(state,p,h,y);nextstates.append(ab)
                    q=F(ab[0],sum(ab));assert interval[0]<=q<=interval[1]
                    count['containment_checks']+=1
                if name=='known_high_hazard':
                    assert a==b and (a>0 if y>0 else a<0)
                for c in [-1,1]:
                    if accepts(a,b,c):
                        count['admitted_changes']+=1
                        for u,v in nextstates:
                            assert -c*F(u-v,u+v)<=0
                            count['accepted_risk_checks']+=1
                    else:count['rejected_changes']+=1
                count['prefixes']+=1;new.append((interval,nextstates))
        frontier=new;bydepth.append(count)
    totals={k:sum(x[k] for x in bydepth) for k in bydepth[0] if k!='depth'}
    assert totals['prefixes']==2046
    results.append({'profile':name,'p_bounds':[str(x) for x in ps],'h_bounds':[str(x) for x in hs],'reference_parameter_paths':len(specs),'totals':totals,'by_depth':bydepth})
interval=(F(1,2),F(1,2));truth=(1,1)
for y in [1,1,-1]:
    interval=envelope(interval,(F(4,5),)*2,(F(1,4),)*2,y)
    truth=reference(truth,F(3,5),F(0),y)
assumed=2*interval[0]-1;actual=F(truth[0]-truth[1],sum(truth))
assert interval[0]==interval[1] and accepts(assumed,assumed,-1) and actual==F(1,5)
counter={'observations':'++-','assumed_p':'4/5','assumed_h':'1/4','actual_p':'3/5','actual_h':'0','assumed_margin':str(assumed),'actual_margin':str(actual),'parent':1,'candidate':-1,'wrong_profile_accepts':True,'actual_risk_increase':'1/5','prerequisite_violated':'Actual process is outside the declared parameter box.'}
result={'schema':'a053.interval-risk-gate.exact.v27','status':'completed','profiles':results,'total_prefixes':6138,'out_of_profile_counterexample':counter,'python':platform.python_version(),'seconds':time.monotonic()-started,'new_task_samples':0,'model_calls':0,'training':False,'candidate_adoption':False,'Owner_integration':False,'scope':'Analytic conditional guarantee and exact finite arithmetic checks; no evidence that a real production process belongs to a chosen box.'}
with (base/'EXACT_INTERVAL_GATE_RESULT_V27.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps({'status':'completed','profiles':[{k:v for k,v in x.items() if k!='by_depth'} for x in results],'counterexample':counter,'seconds':result['seconds']}))
