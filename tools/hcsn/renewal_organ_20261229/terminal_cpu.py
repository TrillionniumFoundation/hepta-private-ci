"""Portable CPU reader. Replays the recurrent edit with independent integer math.
No external effects or downloads. Needs NumPy, SciPy and the checkpoint files.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
from pathlib import Path
from hashlib import sha256
import argparse
import json
import re
import numpy as np
from scipy.special import expit,exprel

HERE=Path(__file__).resolve().parent
NAMES=('AddToPlaylist','BookRestaurant','GetWeather','PlayMusic','RateBook',
       'SearchCreativeWork','SearchScreeningEvent')
Q=1<<24
S=1<<38


def check(condition,label):
    if not condition:
        raise ValueError(label)


def features(lines,root):
    with np.load(root/'intent.npz',allow_pickle=False) as f:
        lookup={tuple(key.split()):i for i,key in enumerate(f['tokens'])}
        w=f['weights'].astype('<i4')
        order=f['priority']
    width=max(map(len,lookup))
    bag=np.zeros((len(lines),2,len(lookup)),dtype='<i4')
    for r,line in enumerate(lines):
        u=re.findall('[a-z0-9]+',line.lower())
        for i in range(len(u)):
            for stop in range(i+1,min(len(u),i+width)+1):
                j=lookup.get(tuple(u[i:stop]))
                if j is not None:
                    bag[r,int(2*i>=len(u)),j]=1
    x=np.zeros((len(lines),2,32),dtype='<f4')
    x[:,:,:14]=np.minimum(31,bag@w)/32.
    x[:,:,31]=1
    x[:,1,30]=1
    return x,order


def coef(drive,time):
    dt=.05+.95*expit(time)
    x=.825-drive
    t=np.maximum(x,0)
    w=np.exp(-t)
    gap=-np.expm1(-t)
    c=np.clip(gap**2*(469/2474*(2+w)+2944/11133*(3+2*w+w*w))+640/3711*(t*w**4-gap),0,1)
    p=np.clip((1+3*t)*np.exp(-3*t),0,1)
    h=np.where(x<0,1-.375*np.exp(2*np.minimum(x,0)),(.625+.5*t)*w*w)
    lam=.5+h
    a=.5/lam
    b=(3*c+9*p+4*h*a)/16
    db=np.exp(-.75*dt)
    g=.1875*h*dt*db*exprel((.75-lam)*dt)
    return np.stack([db,g,-np.expm1(-.75*dt)*b-g*a,np.exp(-lam*dt),-np.expm1(-lam*dt)*a])


def last_step(c,reset):
    q=np.rint(c*S).astype('<i8')
    check(q.min()>=0 and q[:3].sum(0).max()<=S and q[3:].sum(0).max()<=S,'Q38 domain')
    boundary=ready=Q//2
    rb=ra=0
    for i in range(2):
        if reset and i==1:
            boundary=ready=Q//2
            rb=ra=0
        db,g,z,da,p=q[:,:,i]
        nb,rb=np.divmod(db*boundary+g*ready+z*Q+rb,S)
        ready,ra=np.divmod(da*ready+p*Q+ra,S)
        boundary=nb
    return boundary.astype('f8')/Q


def terminal(x,size,root,reset=False):
    check(size in ('0.1B','0.5B','1B'),'size')
    check(x.ndim==3 and x.shape[1:]==(2,32) and np.isfinite(x).all(),'shape')
    check(np.all(x[:,:,14:30]==0) and (x[:,:,31]==1).all() and
          np.all(x[:,:,30]==np.array([0,1])) and x[:,:,:14].min()>=0 and
          x[:,:,:14].max()<=31/32 and np.array_equal(x[:,:,:14]*32,np.rint(x[:,:,:14]*32)),'protocol')
    ident=json.loads((root/(size+'.json')).read_text())
    parent=root/(size+'.npz')
    edit=root/(size+'.memory.npz')
    check(sha256(edit.read_bytes()).hexdigest()==ident['patch_sha256'],'patch')
    packed=json.loads((root/'compact.json').read_text())[size]
    check(sha256(parent.read_bytes()).hexdigest()==packed['packed_sha256'],'archive')
    with np.load(parent,allow_pickle=False) as z,np.load(edit,allow_pickle=False) as f:
        check(sha256(z['manifest'].tobytes()).hexdigest()==f['parent'].item()==
              ident['preset_manifest_sha256']==packed['manifest_sha256'],'binding')
        layers=ident['layers']
        d=ident['width']
        k=np.arange(d)
        index=((2*k[:,None]+1)*k)%(4*d)
        index=np.minimum(index,4*d-index)
        index[:,0]=2*d+1
        def unpack(name):
            mat=z[name][index]
            mat.flat[z[name+'_idx']]=z[name+'_patch']
            return mat
        base,out=unpack('basis'),unpack('output')
        del index
        h=x@z['input_projection.weight'].T+z['input_projection.bias']
        sites=f['sites']
        check(np.array_equal(sites,np.arange(434)),'sites')
        for layer in range(layers):
            last=layer==layers-1
            if last:
                h=h.astype('f8')
            def bias(key):
                return z['blocks.'+str(layer)+'.'+key+'.bias']
            s=h/np.sqrt((h*h).mean(axis=2,keepdims=True)+1.e-6)
            def project(row,col):
                a=s[:,:,np.argsort(col%d)].reshape(-1,d)
                return (a@base.T).reshape(len(x),2,d)[:,:,row%d]
            drive=project(k+17*layer+1,k+31*layer+3)+bias('drive')
            time=.5*project(k+29*layer+5,d-1-k+11*layer)+bias('time')
            gate=.5*project(k+37*layer+7,k+23*layer+9)+bias('gate')
            if last:
                drive[:,:,sites]=s@f['drive'].T
                time[:,:,sites]=0
                gate[:,:,sites]=0
            c=coef(drive,time)
            if last:
                b=last_step(c,reset)
                matrix=out.copy()
                matrix[sites]=f['columns'].T
                y=h[:,1]+layers**-.5*((6*(b-.375)*expit(gate[:,1]))@matrix+f['bias'])
                return y,f['readout'],f['direct']
            b=a=.5
            seq=[]
            for j in range(2):
                db,g,u,da,v=c[:,:,j]
                b,a=db*b+g*a+u,da*a+v
                seq.append(b)
            response=6*(np.stack(seq,axis=1)-.375)*expit(gate)
            h=h+layers**-.5*((response.reshape(-1,d)@out).reshape(h.shape)+bias('out'))
    raise ValueError('missing layers')


def readout(state,previous,current,order):
    # This API cannot see the input, the first hidden vector or a test label.
    levels=np.stack([state@previous.T,state@current.T],axis=1)*32
    rounded=np.rint(levels).astype('i8')
    score=np.clip(rounded,0,31).reshape(-1,2,2,7).sum(axis=(1,2))
    labels=order[score[:,order].argmax(axis=1)]
    return [dict(proposal=NAMES[k],first_event=x[0].tolist(),last_event=x[1].tolist(),
                 grid_overflow=bool(np.any((x<0)|(x>31))),authorized=False)
            for x,k in zip(rounded,labels,strict=True)]


def classify(lines,size='0.1B',root=HERE,reset=False):
    x,order=features(lines,root)
    return readout(*terminal(x,size,root,reset=reset),order)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=HERE)
    p.add_argument('--size',default='0.1B',choices=['0.1B','0.5B','1B'])
    p.add_argument('--reset',action='store_true',help='remove the last-layer time link for diagnosis')
    p.add_argument('text',nargs='+')
    args=p.parse_args()
    print(json.dumps(classify(args.text,args.size,args.root,args.reset),indent=2))
