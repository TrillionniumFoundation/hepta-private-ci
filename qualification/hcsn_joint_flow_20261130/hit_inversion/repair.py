from pathlib import Path
import argparse,json,sys
from hashlib import sha256
from time import perf_counter
import numpy as np
from threadpoolctl import threadpool_limits
from identify import G,roll,BASE

def fit(k,z,d,w,b):
    if k in ('eight_bit','four_bit'):
        levels=255 if k=='eight_bit' else 15;lo=np.maximum(0,z-.5/levels);hi=np.minimum(1,z+.5/levels)
    else:lo=z;hi=z
    weight=np.ones(z.shape)
    if k=='binomial2048':
        p=(z*2048+.5)/2049;weight=1/np.sqrt(p*(1-p))
    def residual(y):
        return weight*(y-np.clip(y,lo,hi))
    g=BASE.copy();calls=0;records=[]
    def ev(g):
        nonlocal calls
        calls+=1
        return roll(d,w,b,g=g)[0]
    ref=ev(g)
    for it in range(6):
        r=residual(ref);active=(ref<lo)|(ref>hi)|(hi==lo)
        cols=[]
        for t in np.eye(6):
            perturb=t.reshape(2,3)*1e-4
            cols.append((weight*active*(ev(g+perturb)-ref)/1e-4).ravel())
        J=np.column_stack(cols);H=J.T@J/len(J)
        step=-np.linalg.solve(H+1e-6*np.eye(6),J.T@r.ravel()/len(J))
        step*=min(1.,.25/max(np.linalg.norm(step),1e-30));step=step.reshape(2,3)
        obj0=float((r*r).mean());best=obj0;accept=0.
        for scale in 2.**(-np.arange(7)):
            trial=g+scale*step;response=ev(trial);rr=residual(response);obj=float((rr*rr).mean())
            if obj<=best:
                g=trial;ref=response;best=obj;accept=float(scale);break
        records.append([obj0,best,accept,int(active.sum())])
        if abs(best-obj0)<1e-15:break
    return g,records,calls

def main():
    ap=argparse.ArgumentParser()
    for k in ['stack','dual','pricing','put','results']:ap.add_argument(k,type=Path)
    a=ap.parse_args()
    for dr in [a.stack,a.dual]:sys.path.insert(0,str(dr.resolve()))
    from stack import basis
    from dual import Equity,load
    b=basis(Equity(load(a.pricing),load(a.put).common_wall_put),"price_two")
    with np.load(a.results/'replication.npz') as ar:
        d=ar['source_drive'];w=ar['source_wall'];t=ar['held_drive'];v=ar['held_wall'];truth=ar['held_teacher_hits']
        out={}
        for k in ['float','eight_bit','four_bit','binomial2048']:
            tic=perf_counter();g,trace,calls=fit(k,ar[k+'_source_observed'],d,w,b);sec=perf_counter()-tic
            h,_,ports=roll(t,v,b,g=g);rmse=float(np.sqrt(np.mean((h-truth)**2)))
            out[k]=dict(gains=g.tolist(),max_gain_error=float(abs(g-G).max()),held_hit_rmse=rmse,
                held_full_port_rmse=float(np.sqrt(np.mean((ports-ar['held_reference_ports'])**2))),
                held_count_peak_error=float(abs((h-truth).sum(axis=1)).max()),source_trace=trace,
                training_network_evals=calls,source_fit_seconds=sec,
                held_prediction_sha256=sha256(h.astype('<f8').tobytes()).hexdigest())
        (a.results/'noisy_repair.json').write_text(json.dumps(out,indent=2)+"\n")
        print([(k,v['max_gain_error'],v['held_hit_rmse'],v['training_network_evals']) for k,v in out.items()])
if __name__=="__main__":
    with threadpool_limits(limits=1):main()
