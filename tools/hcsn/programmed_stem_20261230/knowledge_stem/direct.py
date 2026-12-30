"""Direct programming from pen paths and an anonymous formant generator.
No file containing observed samples, graph weights, fitted readouts or labels is needed.
"""
from pathlib import Path
import json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import stem,pen_cell,audio_cell
from optical.decode import rasterize
from voice_output.synthesis import _render

ARMS=('full','no_theta','reset','raw','attention')
MODES=('pen','optical','voice')


def require(x):
    if not x:
        raise ValueError('direct cell invariant')


def pen(xy):
    z=stem.token_drives(xy)
    v=z[:,:,2:4]
    tangent=v/np.sqrt(np.sum(v*v,axis=-1,keepdims=True)+.01)
    return np.pad(np.concatenate([z,.7*tangent],2),((0,0),(0,0),(0,8)))


def optical(a):
    x=np.asarray(a,dtype=float)/16
    require(x.ndim==3 and x.shape[1:]==(8,8) and 0<=x.min()<=x.max()<=1)
    x-=x.mean((1,2),keepdims=True)
    return np.concatenate([x,x.transpose(0,2,1)],2)


def voice(waves):
    lengths=np.array([len(w) for w in waves])
    require(len(lengths)>0 and min(lengths)>=200 and max(lengths)<=4096)
    x=np.zeros((len(waves),4096),np.float32)
    for i,w in enumerate(waves):
        require(w.dtype==np.dtype('<i2') and w.ndim==1)
        x[i,:len(w)]=w.astype(float)/32768
    h=audio_cell.drives(x,lengths)
    h-=.75*h.mean(1,keepdims=True)
    h[:,:,-1]*=.5
    return h


def programs():
    xy,y=pen_cell.prototypes(False)
    grid,gy=rasterize(xy,y)
    sound=[(_render(d,pitch_scale=p,tract_scale=t),d)
           for d in range(10) for p in (.8,1.,1.3) for t in (.90,1.,1.1)]
    return {'pen':(pen(xy),y),'optical':(optical(grid),gy),
            'voice':(voice([w for w,_ in sound]),np.array([d for _,d in sound]))}


def field(x,arm,backend='f64'):
    require(arm in ARMS and x.shape[1:]==(8,16) and np.isfinite(x).all() and
            np.max(abs(x))<=1.75)
    if arm=='raw':
        h=x
    elif arm=='attention':
        h=stem.attention(x)
    else:
        u=.6*np.concatenate([x,-x])
        require(np.max(abs(u))<=1)
        if arm=='reset':
            u=u.reshape(-1,1,16)
        z,_=stem.recurrent(u,backend=backend,dt=2.,use_theta=arm!='no_theta')
        a,b=np.split(z.reshape(2*len(x),8,-1),2)
        h=a-b
        if arm!='reset':
            h[:,1:,:16]-=np.exp(-1.5)*h[:,:-1,:16].copy()
    h=h.reshape(len(x),-1)
    scale=np.linalg.norm(h,axis=1,keepdims=True)
    require(np.all(scale>1e-12))
    return (h/scale).astype('<f4')


def build(dest):
    dest=Path(dest)
    dest.mkdir(exist_ok=True,parents=True)
    proto=programs()
    report={}
    for arm in ARMS:
        report[arm]={}
        for mode,(x,y) in proto.items():
            w=field(x,arm)
            labels=y.astype('i1')
            path=dest/(arm+'_'+mode+'.npz')
            if not path.exists():
                with path.open('xb') as handle:
                    np.savez(handle,weight=w,labels=labels)
            a,b=load(dest,arm,mode)
            require(np.array_equal(w,a) and np.array_equal(labels,b))
            report[arm][mode]=dict(shape=list(w.shape),weights=w.size,
                fingerprint=stem.fingerprint(w,labels))
    return report


def load(dest,arm,mode):
    require(arm in ARMS and mode in MODES)
    with np.load(Path(dest)/(arm+'_'+mode+'.npz'),allow_pickle=False) as z:
        w,y=z['weight'],z['labels']
    require(w.dtype.str=='<f4' and y.dtype.str=='|i1' and y.shape==(len(w),)
            and set(y)==set(range(10)) and np.max(abs(np.linalg.norm(w,axis=1)-1))<1e-5)
    return w,y


def scores(dest,arm,mode,x,expected):
    w,y=load(dest,arm,mode)
    require(stem.fingerprint(w,y)==expected)
    values=field(x,arm)@w.T
    return np.stack([values[:,y==j].max(axis=1) for j in range(10)],1)


if __name__=='__main__':
    print(json.dumps(build(sys.argv[1]),sort_keys=True,indent=1))
