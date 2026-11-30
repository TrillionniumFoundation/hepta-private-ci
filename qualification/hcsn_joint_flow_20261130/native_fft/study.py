import argparse,json,platform,sys
from pathlib import Path
from hashlib import sha256
from time import perf_counter
import numpy as np
from scipy.special import softmax,logsumexp
from threadpoolctl import threadpool_limits
BASE=np.array([.20,.14,.14])
def ce(z,y):return float(np.mean(logsumexp(z,axis=1)-z[np.arange(len(y)),y]))
def timed(op,x,y,t,v,train,cal):
    t0=perf_counter();hx=op(x,BASE);tt=perf_counter();ht=op(t,BASE);before_head=perf_counter()
    r,w,b,prev=train(hx,y,ht,v,cal);beta=r['inverse_temperature'];z=beta*(hx@w+b)
    prob=softmax(z,axis=1);err=prob-np.eye(z.shape[1])[y]
    td=perf_counter();j=[]
    for e in np.eye(3):
        f=op(x,BASE+e*1e-4);j.append(beta*((f-hx)/1e-4)@w)
    j=np.stack(j,axis=-1);pavg=np.einsum('nc,nci->ni',prob,j);cov=j-pavg[:,None,:]
    grad=np.einsum('nc,nci->i',err,j)/len(x);fisher=np.einsum('nc,nci,ncj->ij',prob,cov,cov)/len(x)
    step=-np.linalg.solve(fisher+.05*np.eye(3),grad);step*=min(1.,.12/max(1e-24,np.linalg.norm(step)))
    t_probe=perf_counter();obj0=ce(z,y);accepted=0;evals=0
    for s in [1.,.5,.25,.125,.0625,.03125,.015625,0.]:
        gain=BASE+s*step;f=op(x,gain);evals+=1;obj=ce(beta*(f@w+b),y)
        if obj<=obj0+1e-4*s*grad@step+1e-12:accepted=s;break
    tv=perf_counter();terminal=op(t,gain);zz=beta*(terminal@w+b);pred=zz.argmax(axis=1);end=perf_counter()
    stats=dict(total_seconds=end-t0,source_initial_s=tt-t0,held_initial_s=before_head-tt,
        ridge_calibration_s=td-before_head,physical_probe_fisher_s=t_probe-td,
        line_search_s=tv-t_probe,held_after_s=end-tv,source_encoder_calls=4+evals,held_encoder_calls=2,
        gain=gain.tolist(),gradient=grad.tolist(),step=accepted,source_ce=[obj0,obj],
        held_ce=[r["ce"],ce(zz,v)],held_correct=[r["correct"],int((pred==v).sum())])
    return stats,dict(w=w,b=b,scale=beta,gain=gain,prev=prev,pred=pred),hx,terminal
def main():
    p=argparse.ArgumentParser()
    for k in ['data','fft','resolution','stack','convex','dual','pricing','put','so']:p.add_argument(k,type=Path)
    p.add_argument("dataset");p.add_argument("--out",type=Path,default=Path('results'));p.add_argument("--repeat",type=int,default=1);a=p.parse_args()
    for d in [a.fft,a.resolution,a.stack,a.convex,a.dual]:sys.path.insert(0,str(d.resolve()))
    from backend import Native,Python
    from resolution import Basis
    from run import read_ts,train
    from compare import calibration
    from dual import Equity,load
    bs=Basis(Equity(load(a.pricing),load(a.put).common_wall_put))
    paths=[a.data/(a.dataset+"_"+s+".ts") for s in ['TRAIN','TEST']]
    (x,yl),(t,tl)=map(read_ts,paths);classes=sorted(set(yl));y=np.array([classes.index(s) for s in yl]);v=np.array([classes.index(s) for s in tl])
    mu=x.mean(axis=(0,1));sd=np.maximum(x.std(axis=(0,1)),1e-8);x=(x-mu)/sd;t=(t-mu)/sd
    arrays=dict(truth=v,mean=mu,sd=sd);runs=[];py=Python(bs)
    with Native(a.so,bs) as native:
        probe=np.array([.31,.09,.21,.16,.22,.07]);f1=native(x[:2],probe);f2=py(x[:2],probe)
        distinct_gain_parity=float(abs(f1-f2).max());assert distinct_gain_parity<1e-10
        for k in range(a.repeat):
            order=['native','python'] if k%2==0 else ['python','native'];row={};outs={}
            for engine in order:
                stats,m,h,u=timed(native if engine=='native' else py,x,y,t,v,train,calibration)
                row[engine]=stats;outs[engine]=(h,u)
                if k==0:
                    arrays.update({engine+'_'+key:q for key,q in m.items()})
            row['initial_feature_max_difference']=float(abs(outs['python'][0]-outs['native'][0]).max())
            row['updated_feature_max_difference']=float(abs(outs['python'][1]-outs['native'][1]).max())
            row['identical_prediction']=bool(np.array_equal(arrays['native_pred'],arrays['python_pred']))
            assert row['initial_feature_max_difference']<1e-10 and row['updated_feature_max_difference']<2e-8 and row['identical_prediction']
            runs.append(row)
    a.out.mkdir(parents=True,exist_ok=True);name=a.dataset+('_repeat' if a.repeat>1 else '')
    fp=a.out/(name+'.npz');np.savez_compressed(fp,**arrays)
    summary=dict(dataset=a.dataset,source=len(x),held=len(t),channels=x.shape[2],distinct_gain_parity=distinct_gain_parity,
        source_sha256={q.name:sha256(q.read_bytes()).hexdigest() for q in paths},so_sha256=sha256(a.so.read_bytes()).hexdigest(),
        weights_sha256=sha256(fp.read_bytes()).hexdigest(),runs=runs)
    (a.out/(name+'.json')).write_text(json.dumps(summary,indent=2)+"\n")
    print(name,[(round(r['native']['total_seconds'],3),round(r['python']['total_seconds'],3),r['native']['held_correct']) for r in runs],flush=True)
if __name__=="__main__":
    with threadpool_limits(limits=1):main()
