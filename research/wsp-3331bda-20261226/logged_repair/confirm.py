"""Confirmation on new tasks. Exact common random numbers for terminal drift."""
import os
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
import json
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import editor
import run
import sim
from sim import require,pack,sha

SEED,BOOT,BLOCKS=390754607620,212529021,8
ARMS=('original','primary','analytic','bp_one','bp_long','adapter','only','empirical')
RATES=(0,2,5,10,20)

def plan(task):
    block,case=task
    packet=run.anonymous_packet(SEED,block,case)
    direct=json.loads(subprocess.check_output(
        [sys.executable,'-B','-I',str(run.HERE/'direct_only.py')],input=packet,
        env={k:'1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')}))
    bp=run.worker(packet)
    require(bp['primary']==direct['primary'],'matched diagnosis')
    s=bp['primary']//2
    inp=json.loads(packet)
    replay=editor.Replay(inp['policy'])
    _,_,X,y=replay.features(inp['target'])
    z=(X[s]@replay.w)[:,None]
    _,g=editor.logistic(z,y,np.zeros(1),np.zeros(1),0.)
    first=2*s+int(g[0]>0)
    code=bp['plans']['bp_sign']
    long=2*code['emission']+code['terminal']
    require(code==editor.wire(long),'BP encoding')
    arms=dict(original=0,primary=direct['primary'],analytic=direct['analytic'],
              bp_one=first,bp_long=long,adapter=direct['analytic'],
              only=direct['only'],empirical=direct['empirical'])
    return block,case,sha(packet),arms,direct['min_abs'],bp['residual'][2]

def freeze():
    with ProcessPoolExecutor(max_workers=run.WORKERS) as pool:
        records=list(pool.map(plan,[(b,j) for b in range(BLOCKS) for j in range(8)]))
    require(len({r[2] for r in records})==8*BLOCKS,'separate packets')
    scripts=(*run.SCRIPTS,'CONFIRM.md','confirm.py','direct_only.py')
    seal=dict(seed=SEED,blocks=BLOCKS,proposals=sha(pack(records)),policy=sim.PIN,
              programs={k:sha((run.HERE/k).read_bytes()) for k in scripts},
              min_contrast=min(r[4] for r in records),max_bp_residual=max(r[5] for r in records))
    return seal,records

def drift(rows):
    """For each episode, put weight 20-k on factual and k on inverted execution."""
    a=np.array(rows)
    require(a.shape==(500,5),'500')
    r,n,b,submit,fee=a.T
    both=np.r_[r,-r-2*fee]
    order=np.argsort(both)
    result=[]
    for k in RATES:
        weights=np.repeat([20-k,k],500)
        cumulative=np.cumsum(weights[order])
        taken=np.diff(np.r_[0,np.minimum(500,cumulative)])
        require(sum(taken)==500,'tail')
        mean=both@weights/10000
        tail=-(both[order]@taken)/500
        wins=((20-k)*b+k*(submit-b)).mean()/20
        result.append([mean-.25*tail-.01*n.mean(),mean,tail,n.mean(),wins,submit.mean(),fee.mean()])
    require(np.allclose(result[0],sim.metric(a),atol=1.e-12,rtol=0),'same initial J')
    return np.array(result)

def eval_task(rec):
    block,case,_,arms,_,_=rec
    t=time.process_time()
    actors={}
    keys={}
    for name,z in arms.items():
        if name=='adapter':
            actor,mode=sim.BASE,z
            key=('adapter',z)
        elif name=='empirical':
            actor,mode=sim.BASE,4*z
            key=('final_swap',z)
        else:
            actor,proof=run.materialize(pack(editor.wire(z)))
            mode=0
            key=('saved',proof['after'])
        actors[key]=(actor,mode)
        keys[name]=key
    identical=keys['analytic']==keys['bp_one']==keys['bp_long']
    arrays={k:[] for k in actors}
    mismatch=0
    for ep in sim.episodes(SEED,block,case,2,500):
        records={k:sim.play(ep,a,m)[0] for k,(a,m) in actors.items()}
        for k,r in records.items():
            arrays[k].append(sim.returns(r))
        if not run.same_execution(records[keys['analytic']],records[keys['adapter']]):
            mismatch+=1
    scores={k:drift(v) for k,v in arrays.items()}
    tab=np.array([scores[keys[name]] for name in ARMS])
    d=tab[-1,:,0]-tab[0,:,0]
    require(abs(d[-1]+d[0])<1.e-12 and abs(d[-2])<1.e-12,'orientation exchange')
    return tab,int(identical),mismatch,time.process_time()-t

def summarize(frozen,records):
    with ProcessPoolExecutor(max_workers=run.WORKERS) as pool:
        judged=list(pool.map(eval_task,records))
    table=np.array([r[0] for r in judged])
    boot=np.random.default_rng(BOOT).integers(0,BLOCKS,size=(4096,BLOCKS))
    def pair(i,j):
        d=table[:,i,0,0]-table[:,j,0,0]
        z=d.reshape(BLOCKS,8).mean(1)[boot].mean(1)
        return [float(d.mean()),*np.quantile(z,[.025,.975]).tolist(),
                int(sum(d>1.e-12)),int(sum(d< -1.e-12))]
    items={}
    for j,k in enumerate(ARMS):
        items[k]=dict(no_drift=table[:,j,0].mean(0).tolist(),vs_original=pair(j,0),
             vs_analytic=pair(j,2),drift_gain=(table[:,j,:,0]-table[:,0,:,0]).mean(0).tolist(),
             stratum_gain=(table[:,j,0,0]-table[:,0,0,0]).reshape(BLOCKS,8).mean(0).tolist(),
             nonidentity=sum(row[3][k]!=0 for row in records))
    return dict(seal=frozen,columns=run.STATS,drift_rates=[x/20 for x in RATES],strata=run.NAMES,
                identical_reloaded=sum(x[1] for x in judged),adapter_mismatches=sum(x[2] for x in judged),
                evaluation_episodes=len(records)*500,metrics=items,cpu=sum(x[3] for x in judged))

def main(mode):
    require(__debug__ and mode in ('seal','score'),'mode')
    sealed,records=freeze()
    if mode=='seal':
        return sealed
    require(json.loads((run.HERE/'confirm_seal.json').read_bytes())==sealed,'replay')
    return summarize(sealed,records)

if __name__=='__main__':
    print(json.dumps(main(sys.argv[1]),sort_keys=True,indent=2,allow_nan=False))
