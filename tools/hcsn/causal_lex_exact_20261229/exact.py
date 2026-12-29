"""Exact integer HIA target mass and an immutable five-level forecast."""
from dataclasses import dataclass
from hashlib import sha256
from numbers import Integral
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import ctypes as ct
import json
import math
import struct

HERE=Path(__file__).resolve().parent
PIN='e26dcc43a13ddef8639b15030897901f455f9beefe24d23249b51c10946cdce8'
GAIN=(256,64,8,4,2)
Q=1<<48
MAX=Q-255
LIMIT=4096
WIDTH=28
DEPTH=5


def check(condition,msg):
    if not condition:
        raise ValueError(msg)


def positive_integer(v):
    return isinstance(v,Integral) and not isinstance(v,bool) and v>0


def frame(mass,layers):
    check(positive_integer(mass) and int(mass)<=MAX,'prior mass')
    rows=tuple(layers)
    check(len(rows)<=DEPTH,'levels')
    data=[int(mass)]
    for step in rows:
        check(isinstance(step,(tuple,list)) and len(step)==3,'level shape')
        check(all(isinstance(x,Integral) and not isinstance(x,bool) for x in step),'integers')
        g,c,n=map(int,step)
        check(1<=g<=256 and 0<=c<=n<=LIMIT,'gain or count')
        data.extend([g,c,n])
    data.extend([1,0,0]*(DEPTH-len(rows)))
    return struct.pack('<16Q',*data)


def reference(mass,layers):
    """Evaluate the unrounded recurrence with Python arbitrary-width integers."""
    layers=tuple(layers)
    frame(mass,layers)
    num,den=int(mass),Q
    for g,c,n in layers:
        num,den=int(g)*num+int(c)*den,(int(g)+int(n))*den
    return num,den


def nll(num,den):
    """Floating-point log loss only. Use the exact complement near probability one."""
    check(type(num) is int and type(den) is int and 0<num<den<=Q*4352**5,'fraction')
    if num*2>=den:
        return -math.log1p(-(den-num)/den)
    return -math.log(num/den)


def decode(data):
    limbs=struct.unpack('<8Q',data)
    check(max(limbs)<1<<WIDTH,'digit width')
    num,den=(sum(int(v)<<(WIDTH*j) for j,v in enumerate(digits))
             for digits in (limbs[:4],limbs[4:]))
    check(0<num<den<=Q*4352**5,'exact result')
    return num,den


class Kernel:
    """Call with (prior_mass, [(gain, target_count, total), ...])."""
    def __init__(self):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        source=(HERE/'exact.hepta').read_bytes()
        check(sha256(source).hexdigest()==PIN,'source hash')
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'exact.so'
            report=build_core(assemble_program(source),path,kind='shared',backend='native',
                              foreign_buffer_exports=(('exact',128),))
            check(report['ok'] and sha256(path.read_bytes()).hexdigest()==report['artifact_sha256'],'library')
            self.lib=ct.CDLL(str(path))
            self.identity={k:report[k] for k in ('core_sha256','implementation_sha256','artifact_sha256')}
        self.fn=self.lib.exact
        self.fn.argtypes=(ct.c_void_p,ct.c_uint64)*2
        self.fn.restype=ct.c_uint64
        self.calls=0

    def raw(self,data):
        check(type(data) is bytes and len(data)==128,'input width')
        buf=ct.create_string_buffer(b'?'*64,64)
        code=self.fn(data,len(data),buf,64)
        return code,buf.raw

    def __call__(self,mass,layers):
        code,raw=self.raw(frame(mass,layers))
        check(code==0,'native input')
        self.calls+=1
        return decode(raw)


@dataclass(frozen=True)
class Forecast:
    """Snapshot all counts before observing the target. No reference to a live Head."""
    masses:tuple
    levels:tuple

    def target(self,y,kernel):
        check(type(y) is int and 0<=y<256,'byte')
        return kernel(self.masses[y],[(g,row[y],n) for g,row,n in self.levels])

    def all(self,kernel):
        pairs=tuple(self.target(y,kernel) for y in range(256))
        den=pairs[0][1]
        nums=tuple(n for n,d in pairs)
        check(all(d==den for n,d in pairs) and sum(nums)==den,'normalization')
        return nums,den


def forecast(head,u,ctx):
    check(type(ctx) is bytes and ctx and len(u)==256,'context/table')
    prior=[]
    last=0
    for v in u:
        check(positive_integer(v) and last<int(v)<=Q,'cdf')
        prior.append(int(v)-last)
        last=int(v)
    check(last==Q,'cdf end')
    levels=[]
    for k in range(1,min(5,len(ctx))+1):
        c=head.v.get(ctx[-k:],{})
        row=[0]*256
        for y,n in c.items():
            check(type(y) is int and 0<=y<256 and type(n) is int and 1<=n<=LIMIT,'counts')
            row[y]=n
        check(sum(row)<=LIMIT,'total')
        levels.append((GAIN[k-1],tuple(row),sum(row)))
    return Forecast(tuple(prior),tuple(levels))


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('mass',type=int)
    arg.add_argument('--layer',type=int,nargs=3,metavar=('GAIN','HITS','TOTAL'),action='append',default=[])
    request=arg.parse_args()
    op=Kernel()
    n,d=op(request.mass,request.layer)
    check((n,d)==reference(request.mass,request.layer),'mismatch')
    print(json.dumps(dict(numerator=str(n),denominator=str(d),source=PIN,native=op.identity)))
