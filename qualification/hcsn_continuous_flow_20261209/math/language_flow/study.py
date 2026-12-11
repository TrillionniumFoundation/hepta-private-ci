"""Byte prediction with a conditional refractory hidden Markov model."""
import json,sys,time
import numpy as np
from checks import BASE,setup,load,run,sha,hazard
from pathlib import Path
LOW,HIGH=map(float,[hazard(.146),hazard(.034)])
def em(data,arm):
    pi=np.full(5,.2);f=np.full(6,.25)
    if arm=='iid':f.fill(1)
    if arm=='static':f.fill(0)
    if arm=='uniform':f.fill(0)
    wait=arm in ('constant','physical','relaxed')
    trajectory=[]
    start=time.perf_counter()
    for it in range(13):
        ls,s=run(*data,pi,f,wait)
        ll=float(ls.sum())
        if trajectory:assert ll<trajectory[-1]+1e-5
        trajectory.append(ll)
        if it==12 or arm=='uniform':break
        pi=s[:5]/s[:5].sum()
        if arm not in ('iid','static'):
            switch,stay=s[5:11],s[11:17]
            den=switch+stay
            if arm=='constant':f.fill(switch.sum()/den.sum())
            else:f=np.divide(switch,den,out=f.copy(),where=den>0)
            lo,hi=(.0001,.9999) if arm=='relaxed' else (LOW,HIGH)
            f=np.clip(f,lo,hi)
    return pi,f,wait,dict(train_s=time.perf_counter()-start,nll=trajectory,pi=pi.tolist(),hazards=f.tolist(),refractory=wait,active=int(sum((f==LOW)|(f==HIGH))))
def main(root,out):
    setup()
    data,info=load(root)
    print('inputs',info,flush=True)
    report=dict(source={k:sha((BASE/k).read_bytes()) for k in ['PROTOCOL.md','INPUTS.json','study.py','checks.py','lm.cpp']},
                inputs=info,bounds=[LOW,HIGH],fit={},metrics={})
    scorebank={k:{} for k in ['valid','test']}
    for k in scorebank:
        e,_=data[k]
        for j,name in enumerate(['Add8_2','Add8_3','Add8_4','WB_3','WB_4']):
            scorebank[k][name]=-np.log(e[:,j]).reshape(-1,64).sum(1)
    for arm in ('uniform','iid','static','no_wait','constant','physical','relaxed'):
        pi,f,w,r=em(data['cal'],arm)
        report['fit'][arm]=r
        for k in scorebank:
            t=time.perf_counter()
            z,s=run(*data[k],pi,f,w)
            r[k+'_filter_and_stats_s']=time.perf_counter()-t
            r[k+'_posterior_switch_per_eligible']=float(s[5:11].sum()/s[5:].sum())
            scorebank[k][arm]=z
        print(arm,r['train_s'],float(z.mean()/np.log(2)/64),flush=True)
    for k,panels in scorebank.items():
        score={}
        for name,q in panels.items():
            b=q/(np.log(2)*64)
            score[name]=dict(bits_per_byte=float(b.mean()),regions=[float(u.mean()) for u in np.array_split(b,40)])
        report['metrics'][k]=score
    with out.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
