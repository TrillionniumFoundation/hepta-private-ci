"""Pinned public E6 task. The observer receives quantized signatures of two environments."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import sys
sys.dont_write_bytecode=True
from pathlib import Path
from hashlib import sha256
from dataclasses import dataclass
from collections import defaultdict,Counter
from copy import deepcopy
from fractions import Fraction as F
from contextlib import contextmanager
import tempfile,subprocess,json,gzip
import ctypes as ct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
if not __debug__:
    raise RuntimeError('proof checks require assertions')

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

PINS={'fp_noise/ranges.py':'ec6e147e6d546799d207cce2e09d2e0b90eab9707b532bbd4301a92df71af265',
      'fp_noise/check.py':'4dffb41f1ad12e45b403df791eb1a95cb0ef51911c28d55c7a9ff93c4b6660ff',
      'fp_noise/study.py':'be50e9e1a3c61737fe0110ab62e4479623b47c96cbb8088f0a378d0552ace030',
      'fp_noise/tight.cpp':'650eb712b0bf42e48a9e8ee798cb27751c2e5e308c159e2d9dd65e3a36ab3732',
      'fp_noise/bounds.cpp':'655209bc760eaf57dfc20e4ecff5bbf8c7ceee30911dc52dbe07331dbf408bdc'}
for name,signature in PINS.items():
    assert digest(ROOT/name)==signature
assert digest(HERE/'PROTOCOL.md')=='7d13eca94d6f2f3847c7545d80a16e92a44bf9d358ccb0ac476fba6340151cbd'
sys.path.insert(0,str(ROOT/'fp_noise'))
from ranges import (np,S,direct_observe,quantized,box,coefficients,poisson_weights,
                    physical_witness)
from study import BASE,g,quotient,meta as ancestor,plan,action,score,gzip_bytes
from check import Bound,measurements
FIT_SEED=1837402951
TEST_SEED=230173501
FIT=192
TEST=512
LEVELS=(7,8,10,12,99)
WIDTH=10
LAM=(1.,.5,0.)
LAWS=('learned','independent')
KEY=g.context.canonical
assert LAWS==g.ex.LAWS
BALLOT=F(5,8)
CAP=float(BALLOT)/7*(1-2**-30)
MIN_GAP=2**-18


def meta(*more):
    m=ancestor()
    return dict(e6=m['e6'],pins=PINS,parents=m['pinned'],guards=m['original'],
                source={k:digest(HERE/k) for k in ('core.py','terminal.cpp','PROTOCOL.md',*more)},
                versions=m['versions'])


def worlds(seed,n,lam):
    w=g.worlds.sample(seed,n,'fp-certified-belief')
    for p in w:
        p['reliability']=[.5+lam*(x-.5) for x in p['reliability']]
        g.CTX.validate_public(p)
        assert p['failure_probability']<1
    return w


def distinct(ws):
    return {KEY({k:p[k] for k in g.worlds.DOMAIN}) for p in ws}


@contextmanager
def compiled(trap=False):
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        path=tmp+'/bounds.so'
        subprocess.run(['g++','-O3','-std=c++20','-Wall','-Wextra','-Werror','-shared','-fPIC',
                        '-ftrapv' if trap else '-fno-strict-overflow',str(HERE/'terminal.cpp'),'-o',path],
                       check=True)
        lib=ct.CDLL(path)
        arr=np.ctypeslib.ndpointer(dtype='i8',flags='C_CONTIGUOUS')
        lib.kernels.argtypes=[arr]*3
        lib.kernels.restype=None
        lib.policy.argtypes=[arr]*10
        lib.policy.restype=ct.c_int
        lib.evidence.argtypes=[arr]*5
        lib.evidence.restype=None
        yield lib


def schedule(p):
    ix=[3*(.25,.5,.75,1.5).index(t)+d+1
        for t,d in zip(p['duration'],p['drive'],strict=True)]
    assert len(ix)==6 and min(ix)>=0 and max(ix)<=11
    return np.array(ix+[6,int(16*p['prior_distance'])],dtype='i8')


def generation(levels=LEVELS):
    # Trusted reference provider. Only the 7-by-2 boxes go to the posterior calculation.
    source=[BASE['core']['raw'],g.codec.decode(g.E6)['nominal_raw']]
    signatures={}
    for law,raw in zip(LAWS,source,strict=True):
        x=quotient(raw)
        assert physical_witness(x)
        y=direct_observe(x)
        for b in levels:
            outer=box(quantized(y,b)) if b!=99 else np.stack([x,x],1)
            assert (outer[:,0]<=x).all() and (outer[:,1]>=x).all()
            assert .06<outer[6,0]<=outer[6,1]<.12
            signatures[law,b]=coefficients(outer)
    return signatures


def directed(lib,coef,times,s):
    e=measurements(s,BASE['confusion'])
    out=np.empty((2,2),dtype='i8')
    lib.evidence(coef,poisson_weights(),times,e,out)
    assert (out[:,0]<=out[:,1]).all() and out[1,0]>0
    return out


def evidence(lib,times,s,bank,cache):
    emitted=measurements(s,BASE['confusion'])
    key=times.tobytes(),emitted.tobytes()
    if key not in cache:
        cache[key]={k:directed(lib,v,times,s) for k,v in bank.items()}
    return cache[key]


def hidden(p,s):
    m,h,pub=g.BASE.represent(p,s)
    w=g.BASE.network
    z=w['w1']@np.r_[pub,m,h]+w['b1']
    return np.r_[np.tanh(z),1.]


def paths(p,tree):
    """External failure factors only. Sensor probabilities remain inside E[sign * L]."""
    mass=defaultdict(F)
    def visit(s,w):
        key=KEY(s)
        mass[key]+=w
        selected=tree[key]
        if selected in g.TERMINAL:
            assert selected in (4,5)
            return
        nxt=g.children(p,s,selected)
        f=F(p['failure_probability'])
        for j,t in enumerate(nxt):
            visit(t,w*(1 if len(nxt)==1 else f if j==0 else 1-f))
    visit(g.CTX.initial(p),F(1))
    assert mass.keys()==tree.keys()
    return mass


@dataclass
class Row:
    world: int
    key: str
    original: int
    z: float
    bound: float
    h: np.ndarray
    weight: F
    evidence: dict

    @property
    def sign(self):
        return 2*self.original-9

    def margins(self,b):
        # Lower signed mass improvement, in units of 2^-50, for flipping the current label.
        assert self.original in (4,5) and self.weight>0
        return tuple(-int(self.evidence[k,b][0,1]) if self.sign>0 else int(self.evidence[k,b][0,0])
                     for k in LAWS)

    def allowed(self,b,given=LAWS):
        return (self.original in (4,5) and self.weight>0 and
                all(self.margins(b)[LAWS.index(law)]>0 for law in given))

    def lower(self,b):
        return 2*self.weight*min(self.margins(b))/S


def build(lib,panel,bank,cache,offset=0):
    rows=[]
    trees=[]
    for i,p in enumerate(panel,offset):
        tree=plan(p,g.BASE)
        times=schedule(p)
        weights=paths(p,tree)
        trees.append(tree)
        for key,a in tree.items():
            s=json.loads(key)
            pred=g.BASE.predict(p,s)
            q=pred['q']
            legal=g.CTX.legal(p,s)
            m=max(q[k] for k in range(4) if legal[k])
            bound=2*np.arctanh(m) if m<1 else np.inf
            w=weights[key]
            out={}
            if a in (4,5):
                assert m<1
                if w:
                    out=evidence(lib,times,s,bank,cache)
            z=float(pred['logit'])
            h=hidden(p,s)
            assert abs(z-h@np.r_[BASE['network']['w2'][3],BASE['network']['b2'][3]])<1e-13
            rows.append(Row(i,key,a,z,float(bound),h,w,out))
    return rows,trees


def edit(delta):
    if delta.shape!=(49,) or not np.isfinite(delta).all():
        raise ValueError('invalid readout')
    clean=gzip_bytes(BASE)
    model=g.codec.decode(clean)
    assert 'nominal_raw' not in model
    old=np.r_[model['network']['w2'][3],model['network']['b2'][3]]
    proposed=old+delta
    model['network']['w2'][3]=proposed[:48].tolist()
    model['network']['b2'][3]=float(proposed[-1])
    encoded=gzip_bytes(model)
    restored=g.codec.decode(encoded)
    updated=np.r_[restored['network']['w2'][3],restored['network']['b2'][3]]
    norm2=sum((F(x)-F(y))**2 for x,y in zip(old,updated,strict=True))
    assert norm2<=BALLOT**2
    actor=g.CTX.deploy['NumpyPolicy'](restored)
    replay=deepcopy(restored)
    replay['network']['w2'][3]=old[:48].tolist()
    replay['network']['b2'][3]=float(old[-1])
    assert gzip_bytes(replay)==clean
    return actor,dict(archive=sha256(g.codec.canonical(restored)).hexdigest(),
                      words=int(np.count_nonzero(updated!=old)),l2=float(np.sqrt(float(norm2))),
                      l2sq=[norm2.numerator,norm2.denominator],restored=True)


def hash_trees(panel,trees):
    h=sha256()
    for p,t in zip(panel,trees,strict=True):
        h.update(g.codec.canonical([p,t]))
    return h.hexdigest()


def targets(rows,b=WIDTH,given=LAWS):
    return [j for j,r in enumerate(rows) if r.allowed(b,given)]


def flip(trees,rows,choices):
    t=[dict(x) for x in trees]
    for j in choices:
        r=rows[j]
        assert r.original in (4,5) and t[r.world][r.key]==r.original
        t[r.world][r.key]=9-r.original
    return t
