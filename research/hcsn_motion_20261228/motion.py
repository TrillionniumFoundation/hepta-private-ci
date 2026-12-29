"""A frozen six-axis temporal field, independent per window. No fitted parameters."""
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
if __package__:
    from .kernel import compute29, pair, Q
else:
    from kernel import compute29, pair, Q

HERE = Path(__file__).resolve().parent
DIMS = {'0.1B':1024,'0.5B':2048,'1B':2560}
VARIANTS = ('both','acc_only','gyro_only','scramble','reverse')
LABELS = ('WALKING','WALKING_UPSTAIRS','WALKING_DOWNSTAIRS','SITTING','STANDING','LAYING')
START = 848
WIDTH = 13
ROWS = (0,1,2,3,4,5,6,7,16,17,18,19)  # first twelve rows of the installed subset
SHUFFLE = (np.arange(128)*45+17)%128
PINS = json.loads((HERE/'parent.json').read_text())


def require(condition,why):
    if not condition:
        raise ValueError(why)


def digest(v):
    return sha256(v.tobytes(order='C')).hexdigest()


def rms(x):
    return np.sqrt(np.mean(np.sum(x*x,axis=-1),axis=1))


def cycle(x,first,last):
    energy = np.sum(x*x,axis=(1,2))
    corr = np.stack([np.sum(x[:,i:]*x[:,:-i],axis=(1,2)) for i in range(first,last+1)],axis=1)
    return np.max(corr,axis=1)/np.maximum(energy,1.e-12)


def codes(signals,variant='both'):
    require(variant in VARIANTS and signals.shape[1:]==(128,6) and np.isfinite(signals).all(),'six-axis input')
    if variant=='scramble':
        signals = signals[:,SHUFFLE]
    if variant=='reverse':
        signals = signals[:,::-1]
    # Units are g and rad/s. Axis X is assumed vertical when upright.
    a,g = signals[:,:,:3],signals[:,:,3:]
    m = a.mean(axis=1)
    down = m/np.maximum(np.linalg.norm(m,axis=1,keepdims=True),1.e-9)
    tilt = np.linalg.norm(down[:,1:],axis=1)
    a = a-m[:,None,:]
    g = g-g.mean(axis=1,keepdims=True)
    up = np.sum(a*down[:,None,:],axis=2)
    band = np.fft.rfft(up*np.hanning(128),n=512,axis=1)
    # Vertical step frequency, constrained to 1.17--2.64 Hz.
    freq = (12+np.argmax(np.abs(band[:,12:28]),axis=1))*50./512.
    vertical_rms = rms(up[:,:,None])
    shock = rms(np.diff(up,axis=1)[:,:,None])
    values = np.stack([
        np.ones(len(a)),                       # 0 constant
        (rms(a)-.065)/.045,                    # 1 translation
        (rms(g)-.20)/.15,                      # 2 rotation
        (cycle(up[:,:,None],18,40)-.35)/.25,  # 3 step repetition
        (cycle(g,32,68)-.20)/.20,             # 4 stride repetition
        (tilt-.70)/.15,                        # 5 horizontal posture
        (tilt-.205)/.12,                       # 6 seated tilt
        (1.82-freq)/.35,                       # 7 slow gait
        (vertical_rms-.16)/.07,                # 8 vertical impact
        (shock-.095)/.055,                     # 9 rapid changes in vertical velocity derivative
        abs(1.82-freq)/.35,                    # 10 cadence departure
        abs(vertical_rms-.16)/.07,             # 11 impact departure
    ],axis=1)
    if variant=='acc_only':
        values[:,[2,4]] = 0.
    if variant=='gyro_only':
        values[:,[1,3,5,6,7,8,9,10,11]] = 0.
    return np.rint(16*np.clip(values,-1.,1.)).astype(np.int32)


def program():
    # Columns follow codes(). Six paired output rows. Constants in signed integer units.
    common = np.array([0,5,4,1,1,0,0,0,0,0,0,0],np.int32)
    extra = np.array([
        [ 1,0,0,0,0, 0, 0,0, 0,0,-1,-1],
        [-1,0,0,0,0, 0, 1,2,-1,0, 0, 0],
        [-1,0,0,0,0, 0, 0,0, 3,1, 0, 0],
        [ 0,0,0,0,0,-2, 2,0, 0,0, 0, 0],
        [ 0,0,0,0,0,-2,-2,0, 0,0, 0, 0],
        [ 0,0,0,0,0, 4, 0,0, 0,0, 0, 0],
    ],np.int32)
    motion = np.array([1,1,1,-1,-1,-1],np.int32)[:,None]
    drive = common*motion+extra
    clock = np.zeros_like(drive)
    clock[:,0] = 1
    clock[:,1:3] = 2*motion
    require(np.abs(drive).sum(axis=1).max()<=16 and np.abs(clock).sum(axis=1).max()<=5,'domain')
    return drive,clock


def ideal(v):
    w,b = program()
    q = v@w.T
    c = v@b.T
    return np.stack((q,-q),axis=-1).astype('<f4')/512,np.repeat(c[...,None],2,axis=-1).astype('<f4')/32


def feature(v):
    x = v.astype(float)/16
    return np.column_stack([x,np.sqrt(WIDTH-np.sum(x*x,axis=1))])


def basis(d,start,n):
    r = np.arange(d)[:,None]
    k = np.arange(start,start+n)
    u = np.cos((np.pi/d)*(r+.5)*k)*np.sqrt(2./d)
    u[(((2*r+1)*k)%(2*d))==d] = 0.
    if start==0:
        u[:,0] = 1./np.sqrt(d)
    return u


def bias(name):
    return np.float32(0. if name=='drive' else np.log((.91-.05)/(1.-.91))-4)


def edit(root,size):
    d = DIMS[size]
    u = basis(d,START,WIDTH)
    scale = np.sqrt(d/WIDTH)
    base,child,evidence = {},{},{}
    for name,target in zip(('drive','time'),program()):
        raw = np.fromfile(root/size/(name+'.f32'),'<f4').reshape(154,d)
        require(digest(raw)==PINS[size][name],'parent pin')
        before = raw[:12].astype(float)
        w = np.zeros((12,WIDTH))
        w[::2,:-1] = target/(32. if name=='drive' else 2.)
        w[1::2] = -w[::2] if name=='drive' else w[::2]
        w[:,0] -= bias(name)
        child[name] = (before + (w/scale-before@u)@u.T).astype('<f4')
        base[name] = raw[:12].copy()
        diff = child[name].astype(float)-before
        residual = np.max(np.abs(scale*(child[name].astype(float)@u)-w))
        spill = max(np.max(abs(diff@basis(d,j,min(32,START-j)))) for j in range(0,START,32))
        require(residual<1.e-5 and spill<1.e-5,'constraint residual')
        evidence[name] = dict(rows=list(ROWS),parent=digest(raw),child=digest(child[name]),
                              changed=int(np.count_nonzero(diff)),elements=int(before.size),
                              fit=float(residual),protected=float(spill))
    return base,child,evidence


def project(v,patch):
    d = patch['drive'].shape[1]
    h = (np.sqrt(d/WIDTH)*feature(v)@basis(d,START,WIDTH).T).astype('<f4')
    h /= np.sqrt(np.mean(h*h,axis=1,keepdims=True)+1.e-6)
    return tuple((h@patch[k].T+bias(k)).reshape(-1,6,2) for k in ('drive','time'))


def snap(d,t):
    q = np.rint(d*512)
    c = np.rint(t*32)
    require((q[...,0]==-q[...,1]).all() and (c[...,0]==c[...,1]).all(),'channel symmetry')
    require(abs(q).max()<=256 and abs(c).max()<=80,'range')
    a,b = (q+np.float32(0))/512,(c+np.float32(0))/32
    require(abs(a-d).max()<=1.e-4 and abs(b-t).max()<=1.e-4,'grid tolerance')
    return a,b


def score(d,t):
    return compute29(d,t)/Q


def choose(s):
    return np.argsort(-s,axis=1,kind='stable')[:,0]
