"""Write a sparse centered F32 readout in the frozen 24-feature API, then reopen."""
from pathlib import Path
import sys,hashlib,json,importlib.util
import numpy as np
from clock_draw import sha,save
from hcsn.clock_organ_20261230.model import load_cells,ARTIFACT_SHA256
from r2_vec import trace,initial,draw,families

MODEL='5271d78e737546038f73feb27693d1cd2df09102d45fa79e86ee27894ab2a599'
TASKS='6cd2d355c6d5da21ca315413d9822a61ca8506686eb26dca902d3a18a2f51db4'
HERE=Path(__file__).resolve().parent
def need(ok,msg):
    if not ok:raise ValueError(msg)
def source():
    path=HERE/'r2_model.py'
    need(sha(path.read_bytes())==MODEL and sha((HERE/'r2_tasks.py').read_bytes())==TASKS,'source')
    spec=importlib.util.spec_from_file_location('hcsn.task_edit_20261230_r2.model',path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m
m=source()
ROW={'ready':(0,-1,0,0),'mixture':(0,-1,3/8,0),'coupled':(0,-1,-3/8,-3/4)}
BIND=dict(parent=ARTIFACT_SHA256,model=MODEL,tasks=TASKS,version=1)
def fields():
    bank=m.ObservationBank(load_cells())
    out={'prior_'+k:m.frozen_field(bank.prior(k)) for k in ('hcsn','ewma')}
    for name,w in ROW.items():
        a=np.zeros(24)
        a[:4]=w
        out[name]=m.frozen_field(np.stack([-a/2,a/2]))
    return out
def write(d):
    f=fields()
    dump=m.dumps_fields(f,BIND)
    with (d/'direct24.npz').open('xb')as g:g.write(dump)
    save(d,'direct24.json',dict(binding=BIND,package=sha(dump),bytes=len(dump),
         hashes={k:m.field_hash(a)for k,a in f.items()},nonzero={k:int((a!=0).sum())for k,a in f.items()},
         margin={k:[float(r)for r in (v[1]-v[0])[:4]]for k,v in f.items()}))
def open_fields(d):
    b=(d/'direct24.npz').read_bytes()
    pin=json.loads((d/'direct24.json').read_bytes())
    need(sha(b)==pin['package'],'package')
    f=m.loads_fields(b,BIND)
    need({k:m.field_hash(a)for k,a in f.items()}==pin['hashes']=={k:m.field_hash(a)for k,a in fields().items()},'fields')
    return f
def validate(d,root,seed,n):
    f=open_fields(root);cells=load_cells()
    rng=np.random.default_rng(seed)
    bank,decays=initial()
    total=0;gap=0.;lowest=100.;ties=0
    score={}
    for j,law in enumerate(families):
        x,y=draw(rng,n,law)
        x=np.concatenate([x,-x]);y=np.concatenate([y,-y])
        h,e=trace(x,bank,decays)
        need(np.array_equal(h[n:],-h[:n])and np.array_equal(e[n:],-e[:n]),'antisymmetry')
        for i,xx in enumerate(x):
            obj=m.ObservationBank(cells)
            v=rng.uniform(-1,1,size=(law.length,32));v[:,0]=xx
            for row in v:obj.observe(row)
            end=obj.terminal(ablate=True);total+=end['core_calls']
            for k,u in [('hcsn',h[i]),('ewma',e[i])]:
                err=float(np.abs(end[k]-m.features(u)).max())
                gap=max(gap,err)
                need(err<=5e-14,'feature')
                prior='prior_'+k
                for key in (prior,*ROW):
                    old=m.score(f[key],end[k]);new=m.score(f[key],m.features(u))
                    if key==prior:need((old>0)==(end['baselines'][k+'_fast']>0),'parent')
                    need((old>0)==(new>0),'vote')
                    lowest=min(lowest,abs(float(old)))
                    ties+=int(old==0)
                    v=score.setdefault(k+'_'+key,[0,0])
                    v[0]+=int((old>0)==(y[i]>0));v[1]+=1
            need(not m.score(f['coupled'],end['ablations']['erase_both']),'erase')
    save(d,'consumption.json',dict(seed=seed,pairs_per_family=n,pairs=n*6,step_calls=total,
        max_feature_drift=gap,min_score=lowest,zero_scores=ties,diagnostic_only=score,ref='ObservationBank'))
