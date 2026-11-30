from pathlib import Path
from hashlib import sha256
import argparse,sys,json
from time import perf_counter
import numpy as np
from threadpoolctl import threadpool_limits

def run():
    p=argparse.ArgumentParser()
    for key in ['data','resolution','stack','convex','dual','pricing','put']:p.add_argument(key,type=Path)
    p.add_argument("dataset");p.add_argument("--out",type=Path,default=Path("results"));a=p.parse_args()
    for d in [a.stack,a.resolution,a.convex,a.dual]:sys.path.insert(0,str(d.resolve()))
    from run import read_ts,train
    from compare import calibration
    from dual import Equity,load
    from resolution import VARIANTS,Basis
    from fast import encode
    curve=Equity(load(a.pricing),load(a.put).common_wall_put);basis=Basis(curve)
    paths=[a.data/(a.dataset+"_"+s+".ts") for s in ['TRAIN','TEST']]
    (x,yl),(t,tl)=map(read_ts,paths);classes=sorted(set(yl))
    y=np.array([classes.index(v) for v in yl]);v=np.array([classes.index(q) for q in tl])
    mu=x.mean(axis=(0,1));sd=np.maximum(x.std(axis=(0,1)),1e-8);x=(x-mu)/sd;t=(t-mu)/sd
    outputs=dict(mu=mu,sd=sd,truth=v);rows={}
    with np.load(a.resolution/'results'/(a.dataset+'.npz')) as ref:
        for name in ['native','half_wide','quarter_wide']:
            tic=perf_counter();hx,cx,u=encode(x,basis,VARIANTS[name],True);t_source=perf_counter()-tic
            dt=float(abs(u-ref[name]).max())
            assert dt<3e-10
            tic=perf_counter();ht,ct,_=encode(t,basis,VARIANTS[name]);t_held=perf_counter()-tic
            tic=perf_counter();res,w,b,pr=train(hx,y,ht,v,calibration);t_head=perf_counter()-tic
            assert cx['mass']<1e-9 and ct['mass']<1e-9
            rows[name]=dict(**res,first_trajectory_dense_error=dt,source_checks=cx,held_checks=ct,
                train_feature_minmax=[float(hx.min()),float(hx.max())],
                source_encode_s=t_source,held_encode_s=t_held,train_head_s=t_head)
            outputs.update({name+'_w':w,name+'_b':b,name+'_pred':pr,name+'_scale':res['inverse_temperature']})
    a.out.mkdir(parents=True,exist_ok=True);fp=a.out/(a.dataset+'.npz');np.savez_compressed(fp,**outputs)
    stat=dict(dataset=a.dataset,train=len(y),test=len(v),classes=classes,
        source_sha256={q.name:sha256(q.read_bytes()).hexdigest() for q in paths},
        weights_sha256=sha256(fp.read_bytes()).hexdigest(),variants=rows)
    (a.out/(a.dataset+'.json')).write_text(json.dumps(stat,indent=2)+"\n")
    print(a.dataset,[(k,v['correct'],v['source_encode_s']) for k,v in rows.items()],flush=True)
if __name__=="__main__":
    with threadpool_limits(limits=1):run()
