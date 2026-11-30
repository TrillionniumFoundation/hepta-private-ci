from pathlib import Path
import argparse,sys,json
from hashlib import sha256
from time import perf_counter
import numpy as np
from scipy.special import softmax,logsumexp
from threadpoolctl import threadpool_limits

def ce(z,y):return float(np.mean(logsumexp(z,axis=1)-z[np.arange(len(y)),y]))
def main():
    p=argparse.ArgumentParser()
    for k in ['data','native','fft','resolution','stack','convex','dual','pricing','put','so']:p.add_argument(k,type=Path)
    p.add_argument('dataset');p.add_argument('--out',default=Path('results'),type=Path);a=p.parse_args()
    for d in [a.native,a.fft,a.resolution,a.stack,a.convex,a.dual]:sys.path.insert(0,str(d.resolve()))
    from reverse import Reverse
    from run import train,read_ts
    from compare import calibration
    from dual import load,Equity
    from resolution import Basis
    bs=Basis(Equity(load(a.pricing),load(a.put).common_wall_put));g=np.array([.20,.14,.14,.20,.14,.14])
    paths=[a.data/(a.dataset+'_'+s+'.ts') for s in ['TRAIN','TEST']]
    (x,yl),(t,tl)=map(read_ts,paths);classes=sorted(set(yl));y=np.array([classes.index(s) for s in yl]);v=np.array([classes.index(s) for s in tl])
    mu=x.mean(axis=(0,1));sd=np.maximum(x.std(axis=(0,1)),1e-8);x=(x-mu)/sd;t=(t-mu)/sd
    with Reverse(a.so,bs) as op:
        tic=perf_counter();hx=op(x,g);ht=op(t,g);r,w,b,pr=train(hx,y,ht,v,calibration)
        beta=r['inverse_temperature'];z=beta*(hx@w+b);err=softmax(z,axis=1)-np.eye(len(classes))[y]
        dscores=beta*err@w.T;obj0=ce(z,y);base_time=perf_counter()-tic
        tic=perf_counter();dx,grad=op.vjp(x,g,dscores/len(x));fit_seconds=perf_counter()-tic
        tic=perf_counter();step=-.10*grad/max(np.linalg.norm(grad),1e-6);s0=0.;trace=[]
        for s in 2.**(-np.arange(8)):
            gg=g+s*step;new=ce(beta*(op(x,gg)@w+b),y);trace.append([float(s),new])
            if new<=obj0+1e-4*s*grad@step+1e-12:s0=float(s);break
        updated=g+s0*step
        znew=beta*(op(t,updated)@w+b);pred=znew.argmax(axis=1);evaltime=perf_counter()-tic
        m=min(12,len(x));xs=x[:m];cx=dscores[:m]/m;tic=perf_counter();_,gref=op.vjp(xs,g,cx);ref_seconds=perf_counter()-tic
        # The frozen linear cotangent gives the same CE derivative at this point.
        h=1e-5;fd=[];tic=perf_counter()
        for gn in np.eye(6):
            a0=op(xs,g+h*gn);a1=op(xs,g-h*gn);fd.append(np.sum((a0-a1)*cx)/(2*h))
        fd_seconds=perf_counter()-tic
        cdiff=float(abs(gref-fd).max())
        assert cdiff<3e-6
    j=dict(dataset=a.dataset,train=len(x),test=len(v),dims=x.shape[2],
        source_files={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
        initial_ce=obj0,source_step_trace=trace,step=s0,gradient=grad.tolist(),gains=updated.tolist(),
        held_correct=[r['correct'],int((pred==v).sum())],held_ce=[r['ce'],ce(znew,v)],
        baseline_and_head_s=base_time,source_full_vjp_s=fit_seconds,line_search_and_test_s=evaltime,
        subset_n=m,subset_vjp_s=ref_seconds,subset_12_probe_s=fd_seconds,subset_gain_gradient_max_abs_error=cdiff,
        source_input_gradient_l2=float(np.linalg.norm(dx)),tested_binary_sha256=sha256(a.so.read_bytes()).hexdigest())
    a.out.mkdir(parents=True,exist_ok=True);f=a.out/(a.dataset+'.npz')
    np.savez_compressed(f,w=w,b=b,scale=beta,initial=g,delta=updated-g,mean=mu,sd=sd,prev=pr,pred=pred,truth=v)
    j['weights_sha256']=sha256(f.read_bytes()).hexdigest()
    (a.out/(a.dataset+'.json')).write_text(json.dumps(j,indent=2)+"\n")
    print(a.dataset,j['held_correct'],cdiff,ref_seconds,fd_seconds,flush=True)
if __name__=="__main__":
    with threadpool_limits(limits=1):main()
