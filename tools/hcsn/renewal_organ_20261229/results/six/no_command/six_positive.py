"""Replay admission decisions on previously decoded, pinned human speech. No actions sent."""
import json
import numpy as np
from six_blind import POOL,ROWS,read,frames_at
from six_pool import checked,speech
from six_seal import open_seal
from six_judge import targets
from six_front import accept_frames,accept_wave,agreement,ACTION
from six_devscore import save
def summarize(yes,truth,pred,hit):
    valid=(truth>=0).all(1)&(pred>=0).all(1)
    action=valid&(truth[:,ACTION]==pred[:,ACTION]).all(1)
    return dict(n=len(hit),passed=int(yes.sum()),refused=int((~yes).sum()),complete=int((hit&yes).sum()),
       wrong_complete=int((~hit&yes).sum()),missed_correct=int((~yes&hit).sum()),
       action=int((yes&action).sum()),wrong_action=int((yes&~action).sum()))
def run(jobs,pins,seal,lock,src,pool,d):
    checked(src,'audio','json')
    pred=open_seal(jobs,pins,seal,lock)
    catalog=json.loads(read(pool/'wave_pool.json',POOL))
    gates=[];counts={'integer_pcm':0,'normalized':0,'missing':0}
    for part in ('hold0','hold1'):
        f,offset=frames_at(pool/(part+'.npz'),catalog[part],ROWS[part])
        for i,(x,flag)in enumerate(speech(src,part)):
            a,b=offset[i:i+2]
            if x is None:
                if a!=b:raise ValueError('missing signal')
                counts['missing']+=1;gates.append((False,False));continue
            if np.all(np.equal(x,np.rint(x))) and -32768<=x.min() and x.max()<=32767:
                x=x.astype('<i2');counts['integer_pcm']+=1
            elif np.max(abs(x))<=1.:counts['normalized']+=1
            else:raise ValueError('unexpected amplitude scale')
            gates.append((accept_frames(f[a:b]),accept_wave(x)))
        print(part,len(gates),flush=True)
    f,w=np.array(gates).T
    def arm(k):return np.vstack([pred[p][k]for p in ('hold0','hold1')])
    h,duration,e=map(arm,('hdiff4','duration','ediff4'))
    masks={}
    for name,z in [('duration',duration),('ordinary',e)]:
        for mode,full in [('four',False),('six',True)]:
            match=np.array([agreement(y,p,full=full)for y,p in zip(h,z)])
            for suffix,ok in [('alone',match),('frames',match&f),('wave',match&w)]:
                masks[name+'_'+mode+'_'+suffix]=ok
    masks.update(frames=f,wave=w,unfiltered=(h>=0).all(1))
    targets_all=targets(src);truth=targets_all[:,2:]
    hit=(h>=0).all(1)&(truth==h).all(1)
    if len(hit)!=2040 or hit.sum()!=1805:raise ValueError('baseline drift')
    out={}
    for part,m in [('all',slice(None)),('hold0',slice(0,1100)),('hold1',slice(1100,None)),
                  ('lombard',targets_all[:,1]==1),('plain',targets_all[:,1]==0)]:
        out[part]={k:summarize(yes[m],truth[m],h[m],hit[m])for k,yes in masks.items()}
    save(d,'positive.json',dict(pool=POOL,seal=lock,amplitude=counts,results=out))
