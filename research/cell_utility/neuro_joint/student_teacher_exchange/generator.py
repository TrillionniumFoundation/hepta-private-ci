"""Reconstruct the full public support, then keep exact CDFs for the visible projection."""
from contextlib import contextmanager
import ctypes
import json
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from ..student_teacher_response import evaluate as prev

r,b,a,x,t,m,check = prev.r,prev.b,prev.a,prev.x,prev.t,prev.m,prev.check
HERE = Path(__file__).parent
PANEL = {t.HIDDEN:4096,t.ONE:1024,t.INDEPENDENT:1024,t.SIZES:1024}
PREFIX,CONTINUE = 2,3
FILES = ("PLAN.md","__init__.py","generate.cc","generator.py","test_generator.py",
         "../student_teacher_guard/panel.py","../student_teacher_guard/law.py",
         "../student_teacher_anytime/certificate.json","../student_teacher_anytime/audit.py",
         "../student_teacher_stopping/law.py","../student_teacher_response/curve.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def frequencies(lookup):
    audit = x.source.cert.audit
    original = b.l.verify(lookup)
    blind,color,_ = audit.weights(tuple(lookup))
    columns = [audit.SIZES.index((s,)*4) for s in (1,2,3)]
    weights = np.ascontiguousarray(np.column_stack([blind,color[:,columns]]))
    total = int(audit.MASS)
    atoms = np.empty((132,5,4),dtype=np.int64)
    for teacher in range(132):
        codes = np.array([v[teacher][0] for v in lookup.values()],dtype=np.int32)
        for j,code in enumerate(x.ALPHABET):
            atoms[teacher,j,:] = weights[codes==code].sum(axis=0)
    check(total*256<1<<63 and (atoms.sum(axis=1)==total).all() and atoms.min()>=0)
    check((atoms[:,4,0]==0).all() and (atoms[:,:4,2:]<=atoms[:,:4,1:-1]).all())
    divisor = int(np.gcd.reduce(atoms.reshape(-1)))
    check(divisor>0 and total%divisor==0)
    return total//divisor,(atoms//divisor).tolist(),original["teachers_sha256"]


def tables(record):
    den = record["mass"]
    atoms = np.asarray(record["atoms"],dtype=np.int64)
    check(atoms.shape==(132,5,4) and 0<den<1<<54)
    check((atoms>=0).all() and (atoms.sum(axis=1)==den).all())
    pairs = [atoms[:,:,0]*(256-z)+atoms[:,:,size]*z for size in range(1,4) for z in range(96)]
    freqs = np.array(pairs,dtype=np.int64)
    check(freqs.shape==(288,132,5) and (freqs>=0).all() and (freqs.sum(axis=2)==256*den).all())
    # Check every single-item z against the earlier uniform-teacher opportunity law.
    left = freqs[:96].sum(axis=1)
    right = a.frequencies().astype(np.int64)
    check(256*132*den*b.l.MASS<1<<63)
    check((left*b.l.MASS==right*(256*132*den)).all())
    return 256*den,np.ascontiguousarray(freqs.cumsum(axis=2)[:,:,:4],dtype=np.uint64)


def seed():
    raw = (HERE/"seed.txt").read_bytes()
    x.source.b.d.t.parse(raw)
    check(raw!=(t.HERE/"seed.txt").read_bytes())
    number = bytes.fromhex(raw.decode().strip())
    check(len(number)==32)
    return int.from_bytes(number,"little"),x.digest(raw)


def random(seed,category,index,role):
    check(category in PANEL and 0<=index<PANEL[category] and role in (0,1,2,3))
    branch = (745177,tuple(PANEL).index(category),index,role)
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed,spawn_key=branch)))


def profiles(seed,category,index):
    source = random(seed,category,index,0)
    lower = np.array([0,8,32])
    upper = np.array([8,32,96])
    def sample(n):
        group = source.integers(0,3,size=n)
        return source.integers(lower[group],upper[group])
    sizes = np.ones(m.P,dtype=np.int32)
    if category==t.ONE:
        z = np.full(m.P,sample(1)[0])
    elif category==t.HIDDEN:
        z = np.repeat(source.integers(lower,upper),m.P//3)
        source.shuffle(z)
    else:
        z = sample(m.P)
        if category==t.SIZES:
            sizes = source.integers(1,4,size=m.P)
    check(z.shape==sizes.shape==(m.P,) and (z>=0).all() and (z<96).all())
    return np.ascontiguousarray(z+96*(sizes-1),dtype=np.int32)


def initial(seed,category,index):
    return random(seed,category,index,1).integers(0,132,size=m.P,dtype=np.int32)


@contextmanager
def library():
    compiler = Path(which("g++"))
    version = subprocess.check_output([compiler,"-dumpfullversion"]).decode().strip()
    source = HERE/"generate.cc"
    flags = ["-std=c++17","-O3","-fPIC","-shared","-Wall","-Wextra","-Werror"]
    with TemporaryDirectory() as folder:
        path = Path(folder)/"draw.so"
        subprocess.run([compiler,*flags,source.name,"-o",path],check=True,cwd=HERE)
        fn = ctypes.CDLL(str(path)).generate
        ip = np.ctypeslib.ndpointer(np.int32,flags="C_CONTIGUOUS")
        up = np.ctypeslib.ndpointer(np.uint64,flags="C_CONTIGUOUS")
        byte = np.ctypeslib.ndpointer(np.uint8,flags="C_CONTIGUOUS")
        fn.argtypes = [ctypes.c_int]*2+[ctypes.c_uint64,up,ip,ip,up,byte,ip]
        fn.restype = ctypes.c_int
        info = dict(version=version,compiler=x.digest(compiler.read_bytes()),flags=flags,
                    size=path.stat().st_size,library=x.digest(path.read_bytes()),source=x.digest(source.read_bytes()))
        yield fn,info


def simulate(fn,table,people,actors,uniforms):
    den,cdf = table
    rows,n = uniforms.shape
    check(cdf.shape==(288,132,4) and people.shape==actors.shape==(rows,))
    output = np.empty((rows,n),dtype=np.uint8)
    future = np.empty_like(actors)
    check(fn(rows,n,den,cdf,people,actors,uniforms,output,future)==0)
    return output,future


def draw(fn,table,seed,category,index,people,actors,role):
    check(role in (PREFIX,CONTINUE))
    n = m.B if role==PREFIX else m.N-m.B
    numbers = random(seed,category,index,role).integers(0,table[0],size=(m.P,n),dtype=np.uint64)
    return simulate(fn,table,people,actors,numbers)


def endpoints(fn,table):
    den,cdf = table
    people = np.repeat(np.arange(288,dtype=np.int32),132)
    actors = np.tile(np.arange(132,dtype=np.int32),288)
    values = cdf.reshape(-1,4)
    tested = 0
    candidates = [np.zeros(len(values),dtype=np.uint64),np.full(len(values),den-1,dtype=np.uint64)]
    for j in range(4):
        edge = values[:,j]
        candidates.extend((np.minimum(edge,den-1),np.maximum(edge,1)-1))
    for row in candidates:
        words = np.ascontiguousarray(row[:,None])
        observed,nxt = simulate(fn,table,people,actors,words)
        reference = (values<=words).sum(axis=1)
        check((reference==observed[:,0]).all())
        check(((actors+1+np.asarray(x.ALPHABET)[reference])%132==nxt).all())
        tested += len(words)
    return tested


def certificate():
    files = identity()
    cert,lookup = x.source.cert.build()
    check(json.loads(json.dumps(cert))==json.loads((x.source.HERE/"certificate.json").read_bytes()))
    den,counts,order = frequencies(lookup)
    record = dict(files=files,mass=den,atoms=counts,teachers=order)
    table = tables(record)
    with library() as (fn,cc):
        record.update(endpoints=endpoints(fn,table),compiler=cc,worlds=len(lookup),
                      cumulative=x.digest(table[1].astype("<u8").tobytes()))
    check(files==identity())
    return record


if __name__=="__main__":
    print(json.dumps(certificate(),indent=2,sort_keys=True))
