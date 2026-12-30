"""Integer Bellman generator demonstration. All rates and costs are hypothetical.
This controller is unrelated to deployment permissions or the implicit grid DP.
"""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction
import ctypes as ct,json,sys,base64
from tempfile import TemporaryDirectory
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from jumpedit_build import ELF
Q=1<<24
L=1<<40
PRICE=[0,1,2,4,6,8,16]
TARGET='d523762f8c310446b62cd5e360fea62265c13b6cb4c73ffbf7554019a9efaba7'
def sha(b):return sha256(b).hexdigest()
def check(v):
    if not v:raise ValueError('jump edit')
def ceil(a,b):return -(-a//b)
class HIA:
    def __init__(self,path):
        b=path.read_bytes()
        if path.suffix=='.b64':b=base64.b64decode(b,validate=True)
        check(sha(b)==ELF)
        with TemporaryDirectory() as d:
            f=Path(d)/'jumpedit.so'
            f.write_bytes(b)
            self.lib=ct.CDLL(str(f))
        self.fn=self.lib.jumpedit
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
        self.calls=0
    def call(self,pairs,fee,n):
        x=np.ascontiguousarray(pairs,dtype='<u8')
        w=np.array([fee,n],dtype='<u8')
        y=np.zeros_like(x)
        self.calls+=1
        ret=self.fn(x.ctypes.data,x.nbytes,w.ctypes.data,w.nbytes,y.ctypes.data,y.nbytes)
        return int(ret),y
    def update(self,pairs,fee,n):
        ok,y=self.call(pairs,fee,n)
        check(not ok)
        return y.tolist()
def step(op,vec,fee,n,err):
    # Loss step uses ticks. The rational drive in loss units is force / (8Q^2).
    rows=list(zip(vec,vec[1:]+vec[-1:]))
    out=op.update(rows,fee,n)
    top=rounding=0
    den=8*Q*n
    flags=[]
    new=[]
    for (a,b),(z,choice) in zip(rows,out,strict=True):
        gain=8*Q*(a-b-fee)-2*(a-b)**2
        f=a*Q+max(0,gain)
        q=(f+den//2)//den
        check(z==a-q and choice==int(gain>0)and 0<=z<=Q)
        new.append(z)
        flags.append(choice)
        top=max(top,f)
        rounding=max(rounding,abs(f-q*den))
    # Sup error rounded upwards in units of 2^-40.
    # exp(-1/(8n)) <= 8n/(8n+1), L_F=25/8.
    r=ceil(err*8*n,8*n+1)
    e=ceil(L*25*top,16*8*Q*Q*n*n)
    z=ceil(L*rounding,Q*den)
    return new,flags,r+e+z
def certify(op,counts,fee,n):
    vec=[((768-i)*Q+384)//768 for i in counts]
    err=ceil(max(abs(768*v-(768-i)*Q)for v,i in zip(vec,counts))*L,768*Q)
    total=0
    history=sha256()
    for _ in range(n):
        vec,flags,err=step(op,vec,fee,n,err)
        history.update(bytes(flags))
        total+=sum(flags)
    _,flag,_=step(op,vec,fee,n,err)
    status=[]
    for j,(a,b)in enumerate(zip(vec,vec[1:])):
        gain=8*Q*(a-b-fee)-2*(a-b)**2
        status.append(flag[j] if abs(gain)*L>3*err*8*Q*Q else None)
    return dict(n=n,loss_q24=vec,radius_q40=err,hold0_edit1=status,
                grid_edit_count=total,trace=history.hexdigest())
def edge_controls(op):
    bad=0
    for x,f,n in [([],0,2),([0],0,2),([[0,0]]*4097,0,2),([[Q+1,0]],0,2),([[0,Q+1]],0,2),
                  ([[Q,Q]],Q//8+1,2),([[Q,Q]],0,1),([[0,Q]],0,65537)]:
        check(op.call(x,f,n)[0]==1)
        bad+=1
    cases=0
    for n in (2,3,4096,65536):
        for f in (0,1,Q//8):
            v=[0,Q,Q,0,1,0,Q-1,Q//2,0]
            step(op,v,f,n,0)
            cases+=len(v)
    # Exact single-state solution ell(T)=ell(0) exp(-T/8).
    # Fixed bit width may completely erase discounting.
    frozen=[]
    for n in [4,64,1024,8192]:
        x=[16384]
        e=0
        for _ in range(n):x,_,e=step(op,x,0,n,e)
        lo,hi=expbounds()
        check((x[0]*L-e*Q)<=lo*16384*L and (x[0]*L+e*Q)>=hi*16384*L)
        frozen.append([n,x[0],e])
    check(frozen[-1][1]==16384)
    return dict(malformed=bad,extreme=cases,one_state=frozen)
def expbounds():
    x=Fraction(1)
    total=x
    for k in range(1,11):
        x*=-Fraction(1,8*k)
        total+=x
    return total-x,total
def run(path,scores):
    op=HIA(path)
    x=scores.read_bytes()
    check(sha(x)==TARGET)
    arms=json.loads(x)['arms']
    story={}
    count=0
    for metric in ('joint','exact'):
        hits=[arms[n]['all'][metric]for n in ('spanroot','span1','span2','span3','spanlocal')]
        report={}
        for fee in PRICE:
            rows=[certify(op,hits,fee*Q//128,n)for n in (32,128,512,2048,8192)]
            for i in range(5):
                lower=max(b['loss_q24'][i]*(L//Q)-b['radius_q40']for b in rows)
                upper=min(b['loss_q24'][i]*(L//Q)+b['radius_q40']for b in rows)
                check(lower<=upper)
            decisions=[]
            for j in range(4):
                signs={b['hold0_edit1'][j]for b in rows}-{None}
                check(len(signs)<=1)
                decisions.append(next(iter(signs),None))
            count+=sum(k is not None for k in decisions)
            report[str(fee)]=dict(grids=rows,certified=decisions)
        story[metric]=dict(hits=hits,prices=report)
    tests=edge_controls(op)
    return dict(source=sha(Path(__file__).read_bytes()),elf=ELF,score=TARGET,
          terminal=story,checked_signs=count,total_signs=56,tests=tests,calls=op.calls,
          measured_rates=False,operating_authority=False)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
