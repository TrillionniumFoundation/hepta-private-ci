"""A verifier for trusted system bytes. Only q and its offsets may come from a different worker."""
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

from . import core as c
from ..student_teacher_evidence import engine as e

check=c.check


@contextmanager
def kernel(chain,hepta,compiler):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    _,cc,stamp=loader.pinned_source(chain,hepta.resolve(),compiler)
    original=e.sharing()["hia"]
    check(stamp["compiler_sha256"]==original["compiler"] and stamp["toolchain_revision"]==original["toolchain"])
    source=(c.HERE/"check.hepta").read_bytes()
    with TemporaryDirectory() as directory:
        path,binding=loader.build_kernel(source,cc,Path(directory))
        check(sha256(path.read_bytes()).hexdigest()==binding["artifact_sha256"])
        check(binding["backend"]=="pinned-native-selfhost" and not binding["fallback_used"]
              and not binding["python_emitter_used"])
        yield e.base.Kernel(path,dict(build=binding,compiler=stamp["compiler_sha256"],
                               toolchain=stamp["toolchain_revision"],source=sha256(source).hexdigest()))


def verify(device,frame,capacity=1):
    code,data=device.direct(frame,capacity)
    check(data==(b"\xa5"*capacity if code else b"\1"+b"\xa5"*(capacity-1)))
    return code


def diagonal(n):
    return [[n*int(i==j) for j in range(c.N)] for i in range(c.N)]


def cases():
    n=c.N
    zero=[0]*n
    h=diagonal(4)
    context=c.context(h,zero)
    vec=lambda x:[0]*(n-1)+[x]
    frame=lambda q,f,p:c.local(context,c.encode(vec(q),vec(f),p))
    base=frame(0,0,12)
    yield base[:0],100
    yield base[:-1],100
    yield base+b"0",100
    def altered(index,value):
        words=list(c.LOCAL.unpack(base))
        words[index]=value
        return c.LOCAL.pack(*words)
    for p in (0,1,11,29,31,32,64,0xffffffff):
        yield altered(0,p),101
    for pos,value,expected in ((c.N,2*c.LIMIT+1,101),(2*c.N,0,102),(2*c.N,4096,102),
                                (3*c.N,c.CAP,101),(-1,c.CAP,101),(-1,0xffffffff,101)):
        yield altered(pos,value),expected
    for p in c.LEVELS:
        scale=1<<p
        for sign in (-1,1):
            yield frame(0,sign*(scale//4-1),p),0
            yield frame(0,sign*(scale//4),p),104
            yield frame(0,sign*(scale//4+1),p),104
            yield frame(0,sign*(scale//2),p),102
            yield frame(sign,-sign*(scale//2-1),p),104
            yield frame(sign*c.LIMIT,0,p),103
        # All large products are in range while gathering the first row. The coarse guard must fire.
        huge=c.context([[c.CAP-1]*n for _ in range(n)],[c.CAP-1]*n)
        for sign in (-1,1):
            yield c.local(huge,c.encode([sign*c.LIMIT]*n,[scale//2-1]*n,p)),103
        h=diagonal(4)
        h[0][0],h[0][1],h[1][0],h[1][1]=2761,1,1,12153
        tie=c.context(h,[1]+[0]*(n-1))
        q=[6076]+[0]*(n-1)
        for k,code in ((0,102),(1,104)):
            f=[scale//2-k,k-scale//2]+[0]*(n-2)
            yield c.local(tie,c.encode(q,f,p)),code
    # Near saturation of the norm accumulator under p=30.
    h=diagonal(4)
    h[0][0]=h[1][1]=2**18-5
    f=[8192,8192]+[0]*(n-2)
    yield c.local(c.context(h,zero),c.encode(zero,f,30)),104


def out_of_scope():
    # H is symmetric, positive definite, and has diagonal four, but its least eigenvalue is only one.
    h=diagonal(4)
    h[0][1]=h[1][0]=3
    zero=[0]*c.N
    q=[1,-1]+[0]*(c.N-2)
    return c.local(c.context(h,zero),c.encode(q,zero,30))


def exercise(device):
    outcomes=Counter()
    for frame,want in cases():
        check(c.status(frame)==want and verify(device,frame)==want)
        outcomes[want]+=1
    witness=out_of_scope()
    check(verify(device,witness,0)==100 and verify(device,witness,9)==0 and c.status(witness)==0)
    return dict(boundary=dict(outcomes),small_output=100,untrusted_gram_false_accept=1)
