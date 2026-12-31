"""Audit frozen acoustic-order gate on both previously opened folds; no threshold search."""
import numpy as np,json
from six_positive import summarize
from six_blind import POOL,ROWS,read,frames_at
from six_seal import open_seal
from six_judge import targets
from six_devscore import save
from six_front import agreement
import six_local
def run(folder,jobs,pins,seal,lock,src,pool,d):
    model=six_local.load(folder)
    header=json.loads(read(pool/'wave_pool.json',POOL))
    records=[]
    for part in ('hold0','hold1'):
        f,o=frames_at(pool/(part+'.npz'),header[part],ROWS[part])
        res=six_local.score_batch(model,f,o)
        records.append({k:res[k]for k in ('valid','pass','broad','physical_combo','no_arrow','no_order','local_pass','tight','ordered','unique','physical_local')})
        print(part,'complete',flush=True)
    masks={k:np.concatenate([r[k]for r in records])for k in records[0]}
    pred=open_seal(jobs,pins,seal,lock)
    def arm(k):return np.vstack([pred[p][k]for p in ('hold0','hold1')])
    h,duration=map(arm,('hdiff4','duration'))
    for full in (False,True):
        match=np.array([agreement(y,p,full=full)for y,p in zip(h,duration)])
        masks['plus_duration_'+('six'if full else 'four')]=masks['physical_local']&match
    t=targets(src);truth=t[:,2:]
    hit=(h>=0).all(1)&(truth==h).all(1)
    if len(hit)!=2040 or hit.sum()!=1805:raise ValueError('baseline')
    out={}
    for part,m in [('all',slice(None)),('hold0',slice(0,1100)),('hold1',slice(1100,None)),
                  ('lombard',t[:,1]==1),('plain',t[:,1]==0)]:
        out[part]={k:summarize(yes[m],truth[m],h[m],hit[m])for k,yes in masks.items()}
    save(d,'positive_local.json',dict(pool=POOL,seal=lock,results=out))
