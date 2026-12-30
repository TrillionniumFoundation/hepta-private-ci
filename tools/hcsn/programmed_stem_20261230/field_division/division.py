"""Pre-recurrence integer reparameterization and explicit HCSN state migration."""
from dataclasses import dataclass, replace
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
Q = 2**24
C = 16
LEGACY, PEN_XY, IMAGE_T = range(3)
ONE = (tuple(range(C)),)
TWO = (tuple(range(0,C,2)),tuple(reversed(range(1,C,2))))


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def freeze(arr):
    arr = np.ascontiguousarray(arr)
    return np.frombuffer(arr.tobytes(),dtype=arr.dtype).reshape(arr.shape)


pins = json.loads((HERE/'SOURCES.json').read_bytes())['local']
for path,pin in pins.items():
    if not path.startswith('data/'):
        check(sha((HERE.parent/path).read_bytes())==pin,path)

import stem
from knowledge_distill.compress import D,compress,quant


def maps():
    I = np.eye(C,dtype='i8')
    pen = I[[1,0,3,2,4,5,7,6,8,9,10,11,12,13,14,15]].copy()
    pen[5] *= -1
    optic = np.roll(I,8,axis=0)
    return np.stack([I,pen,optic])


def author(mask):
    """Typed role blocks. Each daughter writes only its own new role."""
    check(type(mask) is int and 0<=mask<=3,'role mask')
    I,P,H = maps()
    A = (Q//3)*I
    W = np.stack([np.stack([A]*3),np.stack([Q*I-A]*3)])
    if mask & 1:
        W[0,PEN_XY] += Q*(P-I)
    if mask & 2:
        W[1,IMAGE_T] += Q*(H-I)
    return W


def compile_program():
    return dict(schema='hepta.field-division.v1',basis='role-major, output x input',
        q=Q,layout=TWO,protected='legacy',parent=(maps()[[0,0,0]]*Q).tolist(),
        daughters={str(i):author(i).tolist() for i in range(4)})


def program():
    doc = json.loads((HERE/'WEIGHTS.json').read_bytes())
    check(doc==json.loads(json.dumps(compile_program())), 'route artifact')
    return doc


def router(mask):
    check(type(mask) is int,'version type')
    doc = program()
    if mask == -1:
        return freeze(np.asarray([doc['parent']],dtype='i8'))
    check(type(mask) is int and 0<=mask<=3,'version')
    w = np.asarray(doc['daughters'][str(mask)],dtype='i8')
    expect = maps()[[0,1 if mask&1 else 0,2 if mask&2 else 0]]*Q
    check(np.array_equal(w.sum(0),expect),'effective action')
    check(abs(w).max()<=2*Q,'integer contract')
    return freeze(w)


def fixed_input(x):
    x = np.asarray(x)
    check(x.ndim==3 and x.shape[1:]==(8,16) and len(x)>0 and np.isfinite(x).all()
          and np.max(abs(x))<=1,'event input')
    return np.rint(x.astype('f8')*Q).astype('i8')


def project(w,role,x):
    """Roles are supplied metadata. Both children contribute before the first nonlinearity."""
    check(type(role) is int and 0<=role<3,'single role')
    x = np.asarray(x)
    check(x.dtype==np.dtype('i8') and x.ndim==2 and x.shape[1]==C
          and x.min()>=-Q and x.max()<=Q,'Q24 event')
    z = sum(x @ child[role].T for child in w)
    check(np.all(z%Q==0) and z.min()>=-Q*Q and z.max()<=Q*Q,'exact route')
    return z//Q


def compiled(w,role,x):
    """Add integer weight blocks before applying them to a binary64 stream."""
    check(type(role) is int and 0<=role<3,'single role')
    check(x.dtype==np.dtype('f8') and x.ndim==2 and x.shape[1]==C
          and np.isfinite(x).all() and abs(x).max()<=1,'F64 event')
    effective = w[:,role].sum(0)
    check(np.all(effective%Q==0) and np.all(abs(effective).sum(1)==Q),
          'signed permutation rows')
    return x @ (effective//Q).astype('f8').T


@dataclass(frozen=True)
class Part:
    b: np.ndarray
    a: np.ndarray
    theta: np.ndarray


@dataclass(frozen=True)
class State:
    head: str
    mask: int
    w: np.ndarray
    parts: tuple
    prior: np.ndarray
    frames: tuple
    seen: frozenset
    profile: str = "q24"
    pending: bool = False

    @property
    def layout(self):
        return ONE if self.mask == -1 else TWO


def initial(n,head,mask=-1,profile="q24"):
    check(profile in ("q24","f64"),'routing profile')
    check(type(n) is int and 1<=n<=4096 and type(head) is str and len(head)>0,'state')
    check(type(mask) is int,'version type')
    modes = len(stem.ThetaMemory(backend='f64').rates)
    s = (2*n,C)
    p = Part(freeze(np.full(s,.375)),freeze(np.ones(s)),freeze(np.zeros((*s,modes))))
    obj = State(head,-1,router(-1),(p,),freeze(np.zeros((n,C))),(),frozenset(),profile)
    return obj if mask==-1 else migrate(obj,mask,head)


def packed(obj):
    order = np.argsort(np.concatenate(obj.layout))
    return tuple(np.concatenate([getattr(p,k) for p in obj.parts],axis=1)[:,order]
                 for k in ('b','a','theta'))


def migrate(obj,target,head):
    """Pure transfer between completed events. No mutation until caller accepts the new value."""
    check(not obj.pending and head==obj.head,'pending or wrong frozen head')
    check(type(target) is int and -1<=target<=3,'target')
    new = router(target)
    changed = np.any(new.sum(0)!=obj.w.sum(0),axis=(1,2))
    check(not any(changed[i] for i in obj.seen), 'consumed role needs replay')
    b,a,modes = packed(obj)
    groups = ONE if target==-1 else TWO
    parts = tuple(Part(freeze(b[:,j]),freeze(a[:,j]),freeze(modes[:,j])) for j in groups)
    return replace(obj,mask=target,w=new,parts=parts)


def step(obj,x,role,dt=2.):
    check(not obj.pending and len(obj.frames)<8,'episode boundary')
    check(np.isfinite(dt) and 0<=dt<=1.e6,'clock')
    check(len(x)==len(obj.prior),'batch')
    drive = project(obj.w,role,x)/Q if obj.profile=="q24" else compiled(obj.w,role,x)
    pair = .6*np.concatenate([drive,-drive],0)
    stages,output = [],[]
    for indices,p in zip(obj.layout,obj.parts,strict=True):
        b,a = stem.advance(pair[:,indices],p.b,p.a,dt)
        memory = stem.ThetaMemory(backend='f64')
        memory._state = p.theta
        y = memory.step(b,dt)
        stages.append(Part(freeze(b),freeze(a),freeze(memory._state)))
        output.append(np.stack([4*(b-.375),2*(.75-a),3*(y-.375)],axis=1))
    order = np.argsort(np.concatenate(obj.layout))
    h = np.concatenate(output,axis=2)[:,:,order]
    high,low = np.split(h,2)
    z = high-low
    raw = freeze(z[:,0,:])
    if obj.frames:
        # Preserve the original readout tap even if the recurrence clock varies.
        z[:,0,:] -= np.exp(-1.5)*obj.prior
    frame = freeze(z.reshape(len(x),48))
    return replace(obj,parts=tuple(stages),prior=raw,frames=(*obj.frames,frame),
                   seen=obj.seen|{role},pending=len(obj.frames)==7)


def encode(obj):
    check(obj.pending and len(obj.frames)==8,'incomplete transaction')
    raw = np.concatenate(obj.frames,axis=1)
    scale = np.linalg.norm(raw,axis=1,keepdims=True)
    check(scale.min()>1.e-12, 'zero feature')
    return (raw/scale).astype('<f4')


def heads(weights):
    full,ids,_,_ = compress(weights)
    output = {}
    for name in ('pen','optical'):
        bank,labels = full[name]
        rows = np.array(ids[name]['gain']).T.ravel()
        w,y = freeze(bank[rows]),freeze(labels[rows])
        pin = sha(name.encode()+w.tobytes()+y.tobytes())
        output[name] = pin,w,y
    return output


def score(obj,head):
    pin,w,y = head
    check(pin==obj.head and w.shape==(40,384) and w.dtype==np.dtype('i8')
          and y.shape==(40,) and y.dtype==np.dtype('i1')
          and any(pin==sha(k+w.tobytes()+y.tobytes()) for k in (b'pen',b'optical')),
          'frozen head')
    z = quant(encode(obj)) @ w.T
    return np.stack([z[:,y==i].max(1) for i in range(10)],axis=1)


def replay(x,roles,head,mask=-1,dt=None,profile="q24"):
    check(len(roles)==8,'episode')
    obj = initial(len(x),head,mask,profile)
    for j,r in enumerate(roles):
        obj = step(obj,x[:,j],r,2. if dt is None else dt[j])
    return obj
