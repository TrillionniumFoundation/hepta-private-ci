"""Train-only proposal fitting for staggered observations. Numerical targets stay private."""
from pathlib import Path
import json
import numpy as np
import torch
from action_read import ACTION_SET,SHORT_SET,digest
from switch import phase
from resource_opt import require,quadratic


def weights(person):
    ids,freq=np.unique(person,return_counts=True)
    z=np.zeros(len(person))
    for i,n in zip(ids,freq):
        z[person==i]=1./(len(ids)*n)
    return z


def observed(events,folder,train,short=False):
    require(digest(events)==(SHORT_SET if short else ACTION_SET),'events')
    items=json.loads(events.read_bytes())
    checks=json.loads((folder/'seal.json').read_bytes())
    owner,clips,energy,text=[],[],[],[]
    for i in range(8,16) if train else range(8):
        path=folder/f'{i:02d}.npz'
        require(digest(path)==checks[i],'bank')
        with np.load(path,allow_pickle=False) as z:
            n=len(items[i])
            a=z['audio'].astype(float).reshape(n,16,500 if short else 1000)
            v=z['visual'].reshape(n,5,32,7,32,7,3).mean((3,5))/255.
            require(np.isfinite(a).all() and (n>0 or short) and np.max(np.abs(a),initial=0.)<=2.5,'signal')
            energy.append(np.log10(1.+1000*np.sqrt((a*a).mean(-1)))/3)
            clips.append(v)
        owner.extend([i]*n)
        for row in items[i]:
            data=row['text'].encode()
            j=len(data)//2
            text.append((data[j-1] if j else 256,data[j],data[j+1] if j+1<len(data) else 256))
    who=np.array(owner)
    t=np.array(text,dtype=int)
    v=np.concatenate(clips)
    a=np.concatenate(energy)
    expected=((6,2) if train else (12,6)) if short else ((37,8) if train else (36,8))
    require((len(who),len(np.unique(who)))==expected,'people')
    left=(t[:,0],v[:,0],a[:,:4])
    right=(t[:,2],v[:,4],a[:,12:])
    target=(np.eye(256)[t[:,1]],v[:,2],a[:,4:12],v[:,[1,3]])
    return who,left,right,target


def priors(data,mask):
    person,left,right,y=data
    w=weights(person[mask])
    centers=[np.tensordot(w,z[mask],1) for z in y]
    counts=[]
    for z in (left[0],right[0]):
        v=np.eye(257)[z[mask]].T@(y[0][mask]*(w*mask.sum())[:,None])
        v+=4*centers[0]
        counts.append(v/v.sum(1,keepdims=True))
    return centers,counts


def proposals(left,right,base):
    center,counts=base
    n=len(left[0])
    prior=[np.broadcast_to(z,(n,*z.shape)) for z in center]
    def one(side,index):
        tok,v,a=side
        return [counts[index][tok],v,np.tile(a,(1,2)),np.stack((v,v),1)]
    return prior,one(left,0),one(right,1)


def gram(data,train,loo):
    who,left,right,target=data
    result=np.empty((len(who),4,3,3))
    for i in np.unique(who):
        ix=who==i
        valid=train[0]!=i
        require(np.all(valid) if not loo else not np.all(valid),'cross fit')
        def at(side):
            return tuple(z[ix] for z in side)
        args=proposals(at(left),at(right),priors(train,valid))
        for m,y in enumerate(target):
            result[ix,m]=quadratic(*(z[m] for z in args),y[ix],istext=m==0)
    return result


def features(side):
    t,v,a=side
    g=v.mean(-1)
    language=np.stack((t/256.,t==32,(t>=97)&(t<=122),t==256),1)
    rgb=np.column_stack([v.mean((1,2)),g.std((1,2))])
    blocks=np.column_stack([g[:,i:i+16,j:j+16].mean((1,2)) for i in (0,16) for j in (0,16)])
    x=np.concatenate((language,rgb,a,blocks),1)
    require(x.shape==(len(t),16),'width')
    return (2*x-1).clip(-1,1)


def before(left,kind):
    if kind=='plain':
        return features(left)
    x=torch.tensor(features(left))
    bias=torch.full((4,),.8675,dtype=torch.double)
    return phase(torch,x,bias,.025*torch.eye(4,dtype=torch.double),bias,steps=4).numpy()


def after(left,right,h,kind):
    shock=np.sqrt(((features(left)-features(right))**2).mean(1))
    drive=np.array([1.,-1.,1.,-1.]).reshape(4,1)*.25
    if kind=='plain':
        change=np.zeros_like(h)
        change[:,:8:2]=shock[:,None]*drive.T
        return h+change
    x=torch.tensor(h)
    bias=torch.full((4,),.8675,dtype=torch.double)
    return phase(torch,x,bias,.025*torch.eye(4,dtype=torch.double),bias,
                 held=torch.tensor(shock),u0=torch.tensor(drive),steps=4).numpy()


def pca(x):
    _,_,a=np.linalg.svd(x-x.mean(0),full_matrices=False)
    h=a[0]
    return h if h[np.argmax(abs(h))]>0. else -h


def cuts(data,kind):
    _,left,right,_=data
    h=before(left,kind)
    a=pca(h)
    first=h@a
    c=float(np.median(first))
    # Subtracting the carry for a zero drive isolates information at date two.
    delta=after(left,right,h,kind)-after(left,left,h,kind)
    b=pca(delta)
    q=delta@b
    thresholds=[float(np.median(q[(first>c)==j])) for j in (0,1)]
    return dict(first=a.tolist(),cut=c,last=b.tolist(),thresholds=thresholds)


def split(left,right,kind,c):
    h=before(left,kind)
    f=(h@c['first']>c['cut']).astype(int)
    d=after(left,right,h,kind)-after(left,left,h,kind)
    z=2*f+(d@c['last']>np.array(c['thresholds'])[f])
    require(np.array_equal(z//2,f),'timing')
    return f,z
