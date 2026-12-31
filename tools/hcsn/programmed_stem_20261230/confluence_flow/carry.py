"""Track a persistent history and remove the incoming state contribution at the readout."""
from pathlib import Path
import json,sys,tempfile
import numpy as np
D=Path(__file__).resolve().parent
J=D.parent/'confluence'
sys.path.insert(0,str(J))
from forward import bank,h,inputs,ROLES,sources,read,sigmoid,C,L,W,K
ARMS=['reset','carry','boundary','observer']
def check():
    for line in (D/'PINS.sha256').read_text().splitlines():
        digest,name=line.split()
        assert h((D/name).read_bytes())==digest

def flow(d,t):
    # Homogeneous part of the held-input two-state flow.
    z=.825-d
    y=np.maximum(0,z)
    r=np.exp(-y)
    f=np.where(z>=0,(.625+.5*y)*(r*r),1-.375*np.exp(2*np.minimum(z,0)))
    lam=.5+f
    u=np.exp(-.75*t)
    w=np.exp(-lam*t)
    q=(lam-.75)*t
    small=abs(q)<1e-4
    v=np.where(small,q,0)
    phi=t*np.where(small,u*(1+v*(-.5+v*(1/6-v/24))),
                  np.where(q>=0,u,w)*(-np.expm1(-abs(q))/np.where(small,1,abs(q))))
    return u,.1875*f*phi,w

def scan(d,t):
    # [requests,events,arms,streams,width]. No access to any teacher or output row.
    b=np.full(d.shape[2:],.5,dtype='<f4')
    a=b.copy();view=np.empty_like(d)
    hidden=[];error=[]
    for k in range(len(d)):
        b[0]=a[0]=.5
        db=b-.5;da=a-.5
        db[:2]=0;da[:3]=0
        for j in range(2):
            x=d[k,j];dt=t[k,j]
            b,a=bank.step(x,dt,b,a)
            u,v,w=flow(x,dt)
            db,da=u*db+v*da,w*da
            view[k,j]=b-db
            assert b.min()>=0 and b.max()<=1 and a.min()>=0 and a.max()<=1
        error.append(np.max(abs(view[k,1]-view[k,1,0]),axis=(1,2)))
        hidden.append([float(abs(b[3]-b[0]).max()),float(abs(a[3]-a[0]).max())])
    return view,np.array(error),np.array(hidden)
def scenarios():
    i=np.arange(32);rows=[]
    for epoch in range(16):
        if epoch<2:r=i%8;t=i;j=(i*17+3)%128
        elif epoch<8:r=(i+epoch)%8;t=(i+5*epoch)%32;j=(i*23+7*epoch)%128
        elif epoch<12:r=0*i+5;t=19+0*i;j=5+0*i
        elif epoch==12:r=0*i+6;t=21+0*i;j=19+0*i
        else:r=(i^epoch)%8;t=(i+epoch)%32;j=(i*13+epoch)%128
        rows.append(t*K+r*128+j)
    return np.array(rows)
def full(table,addresses):
    out=np.stack([inputs(row).reshape(2,len(row),32) for row in addresses])
    z=np.repeat(out[:,:,None],len(ARMS),axis=2).reshape(-1,32)
    dims=(len(addresses),2,len(ARMS),addresses.shape[1],W)
    used=set()
    def linear(x,k):
        used.add(k)
        return x@table[k+'.weight'].T+table[k+'.bias']
    rep=linear(z,'input_projection')
    logs=[];traces=[];peak=[]
    for i in range(L):
        y=rep/np.sqrt(np.mean(rep*rep,axis=1,keepdims=True)+1e-6)
        key=f'blocks.{i}.'
        drive=linear(y,key+'drive')
        dt=.05+.95*sigmoid(linear(y,key+'time'))
        gate=sigmoid(linear(y,key+'gate'))
        view,err,trace=scan(drive.reshape(dims),dt.reshape(dims))
        gate*=6*(view.reshape(-1,W)-.375)
        rep+=linear(gate,key+'out')*np.float32(1/np.sqrt(L))
        assert np.array_equal(rep[:,:32],z) and np.isfinite(rep).all()
        logs.append(err);traces.append(trace)
        peak.append(float(abs(view[:,:,3]-view[:,:,0]).max()))
    result=np.hstack([linear(rep,'heads.'+k) for k in ROLES])
    assert len(used)*2==len(table)
    return result.reshape(dims[:-1]+(C,))[:,1],np.array(logs),np.array(traces),peak

def summary(table,work):
    folder=work/'confluence'
    ids=scenarios()
    values,errors,history,peak=full(table,ids)
    scores=(folder/'child.f32').read_bytes()
    assert h(scores)==json.loads((J/'DESCENDANTS.json').read_bytes())['score']
    ref=np.frombuffer(scores,'<f4').reshape(32*K,C)[ids]
    valid=ids<L*K
    def stats(y,mask):
        legal=valid&mask;other=(~valid)&mask
        x=y[legal];t=ref[legal]
        return dict(bits=x.size,flips=int(((x>0)!=(t>0)).sum()),weak=int((abs(x)<.9).sum()),
                 abs_min=float(abs(x).min()),drift=float(abs(x-t).max()),illegal=int(other.sum()),
                 illegal_peak=float(abs(y[other]).max(initial=0)),passed=int(((x*t>0)&(abs(x)>.9)).all(1).sum()))
    report={}
    for i,k in enumerate(ARMS):
        a=values[:,i]
        m=np.ones(ids.shape,bool)
        report[k]=dict(overall=stats(a,m),repeat=stats(a,np.arange(len(ids))[:,None]==1),
                  after_first=stats(a,np.arange(len(ids))[:,None]>=1),activation_error=float(errors[:,:,i].max()),
                  stream=h(a.tobytes()))
    for name in ('reset','observer'):
        y=report[name]['overall']
        assert y['flips']==y['weak']==0 and y['illegal_peak']<.01
    assert report['carry']['overall']['flips']>0 and max(peak)<1e-5
    assert (history.max((0,1))>.01).all()
    return dict(steps=len(ids),streams=ids.shape[1],tensors=len(table),arms=report,
         hidden_deviation=history.max((0,1)).tolist(),peak_projection_error=max(peak),
         addresses=h(ids.astype('<i4').tobytes()),scope='24 physical layers, uninterrupted request pairs')
def main(work):
    check()
    with tempfile.TemporaryDirectory() as td:
        _,store=sources(work/'base',Path(td))
        table=read(store,work/'confluence/child',json.loads((J/'CHILD.json').read_bytes()))
        print(json.dumps(summary(table,work),indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(Path(sys.argv[1]))
