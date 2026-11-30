"""Source-only Gauss–Newton gains on top of exact analytic forward sensitivities."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.special import logsumexp,softmax
from threadpoolctl import threadpool_limits

def original(data,curve,gains):
    from stack import initial,basis,cell,WALL_GAIN
    # Reuse comparison code unchanged. Pass a drift-equivalent input into the
    # no-feedback switch to reproduce any three-gain tuple in the original cell.
    be,bq=basis(curve,"price_two");u=np.tanh(data);ans=[]
    def act(state,drive,wall):
        p,r,old=state
        pm=(p@be)*np.exp(old);qm=(p@bq)*np.exp(old)
        d=gains[0]*drive-gains[1]*(pm-be[3])-gains[2]*(qm-bq[3])
        st,h,checks=cell(state,d/.20,wall,be,bq,"no_feedback")
        return st,h
    for lo in range(0,len(u),32):
        a=u[lo:lo+32];shape=a[:,0].shape;one=initial(shape);two=initial(shape);ports=[]
        for t in range(20):
            if shape[1]==1:s=a[:,t-1] if t else np.zeros(shape)
            else:s=np.roll(a[:,t],-1,axis=1)
            one,h=act(one,a[:,t],WALL_GAIN*s)
            drive=np.tanh(2*(h[...,0]-.10)+(h[...,1]-.45)+h[...,3]-h[...,4])
            wall=WALL_GAIN*np.tanh(.75*(2*h[...,2]-1)+(h[...,0]-.10))
            two,h=act(two,drive,wall);ports.append(h)
        pack=np.stack(ports,axis=1).reshape(shape[0],4,5,shape[1],5).mean(axis=2)
        ans.append(pack.reshape(shape[0],-1))
    return np.concatenate(ans)

def ce(z,y):return float(np.mean(logsumexp(z,axis=1)-z[np.arange(len(y)),y]))

def run(a):
    for d in [a.stack,a.convex,a.dual]:sys.path.insert(0,str(d.resolve()))
    from sensitivity import propagate,BASE
    from run import read_ts,train
    from compare import calibration
    from dual import load,Equity
    from stack import encode
    curve=Equity(load(a.pricing),load(a.put).common_wall_put)
    paths=[a.data/(a.dataset+"_"+p+".ts") for p in ("TRAIN","TEST")]
    (x,yl),(t,tl)=map(read_ts,paths)
    names=sorted(set(yl));y=np.array([names.index(q) for q in yl]);v=np.array([names.index(q) for q in tl])
    mu=x.mean(axis=(0,1));sd=np.maximum(x.std(axis=(0,1)),1e-8);x=(x-mu)/sd;t=(t-mu)/sd
    start=perf_counter()
    hx=original(x,curve,BASE);ht=original(t,curve,BASE)
    stats,w,b,p0=train(hx,y,ht,v,calibration);beta=stats['inverse_temperature'];timer=perf_counter()-start
    z=beta*(hx@w+b);prob=softmax(z,axis=1);err=prob-np.eye(len(names))[y]
    js=[];contacts=[];errs=[];fd=[];rng=np.random.default_rng(6521);h=1e-5
    start=perf_counter()
    for d in np.eye(3):
        f,df,contact=propagate(x,curve,BASE,d)
        errs.append(float(np.max(abs(f-hx))));contacts.append(contact)
        js.append(beta*df@w)
        check=(original(x[:5],curve,BASE+h*d)-original(x[:5],curve,BASE-h*d))/(2*h)
        fd.append(float(np.max(abs(check-df[:5]))))
    direction=rng.normal(0,.1,x[:5].shape)
    _,directional,_=propagate(x[:5],curve,BASE,direction=direction)
    ref=(original(x[:5]+h*direction,curve,BASE)-original(x[:5]-h*direction,curve,BASE))/(2*h)
    input_err=float(np.max(np.abs(ref-directional)))
    assert max(errs)<1e-12 and max(fd)<2e-6 and input_err<2e-6
    quant,checks=encode(x[:5],"price_two",curve)
    assert np.array_equal(quant,np.rint(hx[:5]*255)/255)
    j=np.stack(js,axis=-1);avg=np.einsum('nc,nci->ni',prob,j)
    cov=j-avg[:,None,:]
    grad=np.einsum('nc,nci->i',err,j)/len(x)
    fisher=np.einsum('nc,nci,ncj->ij',prob,cov,cov)/len(x)
    step=-np.linalg.solve(fisher+.05*np.eye(3),grad);step*=min(1.,.12/max(1e-30,np.linalg.norm(step)))
    obj0=ce(z,y);history=[]
    for m in [1.,.5,.25,.125,.0625,.03125,.015625,0.]:
        g=BASE+m*step
        obj=ce(beta*(original(x,curve,g)@w+b),y);history.append([m,obj])
        if obj<=obj0+1e-4*m*float(grad@step)+1e-12:break
    seconds=perf_counter()-start
    new=beta*(original(t,curve,g)@w+b);pred=new.argmax(axis=1)
    result=dict(dataset=a.dataset,source_hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
        train=len(y),test=len(v),minimum_source_contact_distance=float(min(contacts)),
        forward_error=max(errs),gain_direction_fd_errors=fd,input_direction_fd_error=input_err,
        gain_gradient=grad.tolist(),gauss_newton=fisher.tolist(),new_gains=g.tolist(),line_search=history,
        train_ce_before=obj0,train_ce_after=obj,held_ce_before=stats['ce'],held_ce_after=ce(new,v),
        held_correct_before=stats['correct'],held_correct_after=int((pred==v).sum()),
        held_fixed=int(((p0!=v)&(pred==v)).sum()),held_lost=int(((p0==v)&(pred!=v)).sum()),
        original_encode_and_fit_seconds=timer,differentiate_and_update_seconds=seconds)
    a.out.mkdir(parents=True,exist_ok=True);npz=a.out/(a.dataset+".npz")
    np.savez_compressed(npz,w=w,b=b,scale=beta,gains=g,pre=p0,post=pred,truth=v,mean=mu,sd=sd)
    result["weights_sha256"]=sha256(npz.read_bytes()).hexdigest()
    (a.out/(a.dataset+".json")).write_text(json.dumps(result,indent=2)+"\n")
    print(a.dataset,max(fd),input_err,obj-obj0,(pred==v).sum()-stats['correct'],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ["data","stack","convex","dual","pricing","put"]:p.add_argument(name,type=Path)
    p.add_argument("dataset");p.add_argument("--out",type=Path,default=Path("results"))
    with threadpool_limits(limits=1):run(p.parse_args())
