"""Causal six-axis temporal field v2, independent per window. No fitted parameters."""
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
VARIANTS = ('both','acc_only','gyro_only','no_direction','no_phase','no_specific_gyro','shared_clock','scramble','reverse')
LABELS = ('WALKING','WALKING_UPSTAIRS','WALKING_DOWNSTAIRS','SITTING','STANDING','LAYING')
START = 861
WIDTH = 24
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


def contrast(x,lag):
    return x[:,lag:]-x[:,:-lag]


def coherence(u,v):
    return np.sum(u*v,axis=1)/np.sqrt(np.sum(u*u,axis=1)*np.sum(v*v,axis=1)+1.e-12)


def signed_cross(u,v,k):
    # Current and delayed samples only. Positive when v leads u by a quarter-period.
    return .5*(coherence(u[:,k:],v[:,:-k])-coherence(v[:,k:],u[:,:-k]))


def codes(signals,variant='both'):
    require(variant in VARIANTS and signals.shape[1:]==(128,6) and np.isfinite(signals).all(),'six-axis')
    if variant=='scramble':
        signals = signals[:,SHUFFLE]
    if variant=='reverse':
        signals = signals[:,::-1]
    a,g = signals[:,:,:3],signals[:,:,3:]
    # Read the completed trailing window. No future samples or next-window state.
    mean = np.mean(a,axis=1)
    axis = mean/np.maximum(np.linalg.norm(mean,axis=1,keepdims=True),1.e-9)
    tilt = np.linalg.norm(axis[:,1:],axis=1)
    vertical = np.linalg.norm(a,axis=2)-1.
    angular = np.linalg.norm(g,axis=2)
    du,dg = contrast(vertical,4),contrast(angular,4)
    phase = signed_cross(du,dg,6)
    rise = np.sum(du**3,axis=1)/np.maximum(np.sum(abs(du)**3,axis=1),1.e-12)
    # Loop orientation is odd under time reversal. The product is invariant to a common sign flip.
    orbit = signed_cross(contrast(g[:,:,1],4),contrast(g[:,:,2],4),6)
    a = a-mean[:,None,:]
    g = g-g.mean(axis=1,keepdims=True)
    load = rms(a)
    spin = rms(g)
    vertical = vertical-vertical.mean(axis=1,keepdims=True)
    amp = np.sqrt(np.mean(vertical**2,axis=1))
    shape = np.sqrt(np.mean(contrast(vertical,1)**2,axis=1))/(amp+.01)
    asym = np.mean(vertical**3,axis=1)/(amp**3+.00001)
    band = np.abs(np.fft.rfft(vertical*np.hanning(128),n=512,axis=1))
    cadence = (12+np.argmax(band[:,12:28],axis=1))*50./512.
    energy = np.mean(g*g,axis=1)
    axes = 3*energy/(np.sum(energy,axis=1,keepdims=True)+.0001)-1
    yaw,pitch,roll = axes.T
    # Ratio of angular and linear motion. The orientation channels are independent of it.
    torque = (spin-2.*load)/(spin+2.*load+.05)
    values = np.stack([
        np.ones(len(a)),                            # 0 intercept
        (load-.065)/.045,                           # 1 translation
        (spin-.20)/.15,                             # 2 rotation
        (cycle(vertical[:,:,None],18,40)-.35)/.25, # 3 step articulation
        (cycle(g,32,68)-.20)/.20,                  # 4 stride articulation
        (tilt-.70)/.15,                             # 5 recumbency
        (tilt-.205)/.12,                            # 6 inclination
        (np.abs(axis[:,2])-.20)/.12,               # 7 sagittal inclination
        (1.82-cadence)/.35,                        # 8 slow step
        (shape-.55)/.25,                           # 9 impact bandwidth
        asym/1.2,                                   # 10 peak asymmetry
        rise/.50,                                   # 11 time-directed impact
        yaw,pitch,roll,                             # 12:15 angular-axis pattern
        phase/.40,                                  # 15 signed angular-to-load phase
        orbit/.45,                                  # 16 signed pitch-roll loop
        (amp-.23)/.10,                              # 17 load intensity
        (spin-.025)/.025,                           # 18 postural sway
        torque/.40,                                 # 19 rotational dominance
        abs(cadence-1.90)/.4,                       # 20 departure from level rhythm
        coherence(du,dg)/.50,                       # 21 simultaneous motion
        (rms(contrast(g,1))/(spin+.02)-.55)/.25,  # 22 high-frequency rotation
    ],axis=1)
    if variant=='no_direction':
        values[:,[11,15,16]] = 0.
    if variant=='no_phase':
        values[:,[15,16,21]] = 0.
    if variant in ('acc_only','no_specific_gyro'):
        values[:,[12,13,14,15,16,18,19,21,22]] = 0.
        if variant=='acc_only':
            values[:,[2,4]] = 0.
    if variant=='gyro_only':
        values[:,[1,3,5,6,7,8,9,10,11,15,17,19,20,21]] = 0.
    return np.rint(16*np.clip(values,-1.,1.)).astype(np.int32)


def rows(values):
    matrix = np.zeros((6,WIDTH-1),dtype=np.int32)
    for i,row in enumerate(values):
        for j,coefficient in row.items():
            matrix[i,j] = coefficient
    return matrix


def program(variant='both'):
    # Row order is the public class order. Only handwritten coefficients are used.
    direction = np.array([1,1,1,-1,-1,-1])[:,None]
    drive = rows([
        {0:2,3:1,12:2,19:-1,20:-2,21:1},                # level
        {8:3,9:-1,11:-1,13:2,15:2,16:1,19:1},           # climbing
        {9:2,10:1,11:2,14:1,15:-2,16:-1,17:2,22:1},    # descending
        {5:-4,6:1,7:3,13:1,18:-1},                     # seated
        {5:-4,6:-1,7:-3,12:1,18:1},                    # upright
        {5:7,14:1,18:-1}                                # recumbent
    ])
    drive[:,[1,2,3,4]] += direction*np.array([6,4,1,1])
    clock = rows([
        {12:2,20:-1,21:1},
        {13:1,15:2,16:1},
        {14:1,15:-2,22:1},
        {7:1,13:1,18:-2},
        {7:-1,12:1,18:2},
        {5:2,14:1,18:-1}
    ])
    if variant=='shared_clock':
        clock.fill(0)
    clock[:,0] = 8
    clock[:,[1,2]] += direction*np.array([2,2])
    require(np.abs(drive).sum(axis=1).max()<=24 and np.abs(clock).sum(axis=1).max()<=16,'domain')
    return drive,clock


def ideal(v,variant="both"):
    w,b = program(variant)
    q = v@w.T
    c = v@b.T
    return np.stack((q,-q),axis=-1).astype('<f4')/1024,np.repeat(c[...,None],2,axis=-1).astype('<f4')/128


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


def edit(root,size,variant="both"):
    d = DIMS[size]
    u = basis(d,START,WIDTH)
    scale = np.sqrt(d/WIDTH)
    base,child,evidence = {},{},{}
    for name,target in zip(('drive','time'),program(variant)):
        raw = np.fromfile(root/size/(name+'.f32'),'<f4').reshape(154,d)
        require(digest(raw)==PINS[size][name],'parent pin')
        before = raw[:12].astype(float)
        w = np.zeros((12,WIDTH))
        w[::2,:-1] = target/(64. if name=='drive' else 8.)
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
    q = np.rint(d*1024)
    c = np.rint(t*128)
    require((q[...,0]==-q[...,1]).all() and (c[...,0]==c[...,1]).all(),'channel symmetry')
    require(abs(q).max()<=384 and abs(c).max()<=256,'range')
    a,b = (q+np.float32(0))/1024,(c+np.float32(0))/128
    require(abs(a-d).max()<=1.e-4 and abs(b-t).max()<=1.e-4,'grid tolerance')
    return a,b


def score(d,t):
    return compute29(d,t)/Q


def choose(s):
    return np.argsort(-s,axis=1,kind='stable')[:,0]
