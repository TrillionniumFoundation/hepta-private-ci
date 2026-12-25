"""Explicit reverse mode for the full conditional four-head network. NumPy only."""
import os
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key]="1"
import hashlib, json, sys
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent.parent/"v9"))
import media as m

WIDTH=(4,960,100,600)
SLICES=[slice(0,4),slice(4,964),slice(964,1064),slice(1064,1664)]
MODES=("linear","smooth","event")
SEEDS=(27,53,79,101,137)
ETA=1.5


def visible(words,audio,video):
    if audio.shape!=(len(words),20,40) or video.shape!=(len(words),5,10,10):
        raise ValueError("only the allowed prefix is accepted")
    x=m.encode((words,audio,video),False)
    for t,k in enumerate((1,3,5)):
        a=audio[:,:4*k]
        n=len(a)
        bands=a.reshape(n,4*k,10,4).mean(3)
        temporal=a.mean(2)
        motion=video[:,k-1]-video[:,0]
        z=np.column_stack([x[t][:,:4],bands.mean(1),bands.std(1),bands[:,-4:].mean(1),
                     np.abs(np.diff(bands,axis=1)).mean(1),temporal.mean(1),temporal.std(1),
                     temporal.min(1),temporal.max(1),temporal[:,-1]-temporal[:,0],
                     a.std((1,2)),video[:,k-1].mean((1,2)),video[:,k-1].std((1,2)),
                     motion.mean((1,2)),motion.std((1,2))])
        if k>1:
            z=np.c_[z,motion.reshape(n,5,2,5,2).mean((2,4)).reshape(n,25)]
        x.append(z)
    return x


def packet(split):
    actors,w,k,a,v=split
    x=visible(w,a[:,:20],v[:,:5])
    n=len(w)
    return actors,x,[np.eye(4)[k],a[:,24:].reshape(n,-1),v[:,12].reshape(n,-1),
                     v[:,6:12].reshape(n,-1)]


def side(x):
    first,last=x[0],x[2]
    def rms(z):
        return np.sqrt((z*z).mean(1))
    def stats(a,b):
        return (b.mean(1),b.std(1),a.mean(1),a.std(1),rms(b-a),np.mean(abs(a-b),1))
    z=np.column_stack([*stats(first[:,4:104],last[:,4:104]),
                       *stats(first[:,104:144],last[:,104:144])])
    return np.c_[z,z*z]


def drives(x,features):
    if features==0:
        return x[:3]
    if features==1:
        return [v[:,:54] for v in x[3:]]
    if features==2:
        return x[3:]
    raise ValueError("unknown projection")


def prepare(x,y,features=0):
    prep={}
    if features:
        prep["projection"]=np.asarray(features)
    for k,t in enumerate(drives(x,features)+[side(x)]):
        prep["mu"+str(k)]=t.mean(0)
        prep["sd"+str(k)]=np.maximum(t.std(0),.035 if k<3 else .01)
    prep["variance"]=np.array([1.,*[max(1.e-4,q.var(0).mean()) for q in y[1:]]])
    prep["sound"]=y[1].mean(0)
    return prep


def inputs(prep,x):
    return [(t-prep["mu"+str(k)])/(prep["sd"+str(k)]*t.shape[-1]**.5)
            for k,t in enumerate(drives(x,int(prep.get("projection",0)))+[side(x)])]+[x[0][:,4:104],x[2][:,4:104]]


def start(seed,hidden,widths=(144,424,424)):
    rng=np.random.default_rng(seed)
    params={}
    for k,d in enumerate(widths):
        params["w"+str(k)]=rng.normal(0,.7,(d,hidden))
        params["b"+str(k)]=np.zeros(hidden)
    params["threshold"]=np.zeros(hidden)
    params["head"]=rng.normal(0,.01,(hidden,1664))
    params["base"]=np.zeros(1664)
    params["actor"]=rng.normal(0,.01,(hidden+24,4))
    params["prior"]=np.zeros(4)
    return params


def softmax(x):
    z=np.exp(x-x.max(1,keepdims=True))
    return z/z.sum(1,keepdims=True)


def roll(p,mode,x):
    h=np.zeros((len(x[0]),len(p["threshold"])))
    a=np.zeros_like(h)
    # Log threshold is learned by ordinary reverse mode. Active regions are piecewise smooth.
    threshold=.20+np.logaddexp(0.,p["threshold"])
    history=[]
    for k in range(3):
        v=.7*h+x[k]@p["w"+str(k)]+p["b"+str(k)]
        theta=threshold+.15*a
        if mode=="event":
            mag=np.maximum(abs(v)-theta,0.)
            excess=np.sign(v)*mag
            active=(mag>0).astype(v.dtype)
            dv=active
            dt=-active*np.sign(v)
        elif mode=="smooth":
            tan=np.tanh(v/theta)
            excess=v-theta*tan
            dv=tan*tan
            dt=(1-dv)*v/theta-tan
        elif mode=="linear":
            # θ is constant across steps and examples in this control.
            dv=1/(1+theta)
            excess=v*dv
            dt=-excess*dv
        else:
            raise ValueError(mode)
        h=v-.75*excess
        if mode!="linear":
            a=.8*a+abs(excess)
        history.append((h,excess,dv,dt))
    return history


def raw(p,prep,h,im,j):
    i=SLICES[j]
    t=(h/h.shape[1]**.5)@p["head"][:,i]+p["base"][i]
    if j==0:
        return softmax(t)
    offset=[None,prep["sound"],im,None][j] if j<3 else np.tile(im,(1,6))
    return offset+np.sqrt(prep["variance"][j])*t


def decode(p,prep,x,history):
    # Initial text is superseded unconditionally at the middle clock.
    draft=[raw(p,prep,history[int(j==0)][0],x[4],j) for j in range(4)]
    revise=[raw(p,prep,history[2][0],x[5],j) for j in range(4)]
    return draft,revise


def policy(p,x,history):
    h=history[-1][0]
    obs=np.c_[h/h.shape[1]**.5,x[3]]
    return softmax(obs@p["actor"]+p["prior"]),obs


def errors(outputs,y,variance,quantized):
    predictions=[]
    for j,val in enumerate(outputs):
        if j:
            val=val.clip(0,1)
            if quantized:
                val=np.rint(255*val)/255
        predictions.append(val)
    diff=[v-t for v,t in zip(predictions,y,strict=True)]
    penalty=np.column_stack([((v*v).mean(1)/variance[j])*(2. if not j else 1.)
                             for j,v in enumerate(diff)])
    return penalty,diff


def plans(base,last):
    # Dimension order is request, last purchased modality, output modality.
    error=np.where(np.eye(4,dtype=bool)[None,:,:],last[:,None,:],base[:,None,:])
    quality=np.exp(-error)
    loss=1.-.15*quality.sum(2)-.4*quality.prod(2)+2*m.FEE
    return loss,quality


def objective(loss,pi,alpha,eta):
    if eta==0:
        rho=alpha[:,None]*pi
        obj=(rho*loss).sum()
        delta=rho*(loss-(loss*pi).sum(1,keepdims=True))
    else:
        weights=alpha[:,None]*pi*np.exp(eta*loss)
        total=weights.sum()
        obj=np.log(total)/eta
        rho=weights/total
        delta=(rho-pi*rho.sum(1,keepdims=True))/eta
    return obj,rho,delta


def train_step(p,prep,mode,x,y,alpha,eta):
    history=roll(p,mode,x)
    pi,obs=policy(p,x,history)
    draft,revise=decode(p,prep,x,history)
    base,db=errors(draft,y,prep["variance"],False)
    last,dr=errors(revise,y,prep["variance"],False)
    loss,q=plans(base,last)
    obj,rho,dt=objective(loss,pi,alpha,eta)
    grad={name:np.zeros_like(z) for name,z in p.items()}
    grad["actor"]=obs.T@dt
    grad["prior"]=dt.sum(0)
    hidden=len(p["threshold"])
    dh=[np.zeros_like(s[0]) for s in history]
    dh[2]+=dt@p["actor"][:hidden].T/hidden**.5
    g=rho[:,:,None]*(.15*q+.4*q.prod(2,keepdims=True))
    gr=np.diagonal(g,axis1=1,axis2=2)
    gb=g.sum(1)-gr
    for j,index in enumerate(SLICES):
        for k,weights,signal,err in ((int(j==0),gb,draft,db),(2,gr,revise,dr)):
            if j==0:
                vec=err[0]*weights[:,0:1]
                d=signal[0]*(vec-(signal[0]*vec).sum(1,keepdims=True))
            else:
                d=err[j]*(weights[:,j:j+1]*(2./(WIDTH[j]*prep["variance"][j]**.5)))
                d*=((signal[j]>0)&(signal[j]<1))
            grad["head"][:,index]+=(history[k][0]/hidden**.5).T@d
            grad["base"][index]+=d.sum(0)
            dh[k]+=d@p["head"][:,index].T/hidden**.5
    # Reverse the leaky, adaptive, reset recurrence.
    da=np.zeros_like(dh[-1])
    for k in (2,1,0):
        h,excess,dv,dtheta=history[k]
        de=-.75*dh[k]
        if mode!="linear":
            de+=da*np.sign(excess)
        delta=dh[k]+de*dv
        theta_gradient=de*dtheta
        grad["threshold"]+=theta_gradient.sum(0)/(1+np.exp(-p["threshold"]))
        grad["w"+str(k)]=x[k].T@delta
        grad["b"+str(k)]=delta.sum(0)
        if k:
            dh[k-1]+=.7*delta
            if mode!="linear":
                da=.8*da+.15*theta_gradient
    return float(obj),grad


def evaluate(p,prep,mode,x,y):
    history=roll(p,mode,x)
    pi,_=policy(p,x,history)
    a,b=decode(p,prep,x,history)
    base=errors(a,y,prep["variance"],True)[0]
    last=errors(b,y,prep["variance"],True)[0]
    losses=plans(base,last)[0]
    return pi,losses,base,last


def deploy(p,prep,mode,x):
    # Neither targets nor candidate outputs are available to the controller.
    hs=roll(p,mode,x)
    pi,_=policy(p,x,hs)
    actions=pi.argmax(1)
    counts=np.bincount(actions,minlength=4)
    delivered=[]
    for j in range(4):
        out=raw(p,prep,hs[int(j==0)][0],x[4],j)
        idx=actions==j
        if idx.any():
            out[idx]=raw(p,prep,hs[2][0][idx],x[5][idx],j)
        if j:
            out=np.rint(255*out.clip(0,1))/255
        delivered.append(out)
    return delivered,actions,counts


def hash_model(p):
    digest=hashlib.sha256()
    for k,v in sorted(p.items()):
        digest.update(k.encode())
        digest.update(str(v.shape).encode())
        digest.update(np.asarray(v,dtype="<f8").tobytes())
    return digest.hexdigest()
