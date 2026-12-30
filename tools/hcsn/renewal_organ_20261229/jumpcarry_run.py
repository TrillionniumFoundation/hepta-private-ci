"""Compensated integer jump demonstration. All rates and costs are hypothetical.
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
from jumpcarry_build import ELF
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
            f=Path(d)/'jumpcarry.so'
            f.write_bytes(b)
            self.lib=ct.CDLL(str(f))
        self.fn=self.lib.jumpcarry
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
def cell(op,vec,res,fee,m):
    rows=list(zip(vec,vec[1:]+vec[-1:],res))
    out=op.update(rows,fee,m)
    den=8*Q*m
    new=[]
    memory=[]
    flags=[]
    for (a,b,w),(z,choice,carry) in zip(rows,out,strict=True):
        gain=8*Q*(a-b-fee)-2*(a-b)**2
        f=a*Q+max(0,gain)
        q,r=divmod(f+w,den)
        check(z==a-q and choice==int(gain>0)and 0<=z<=Q and r==carry)
        new.append(z)
        memory.append(carry)
        flags.append(choice)
    return new,memory,flags
def radius(counts,fee,m):
    # Autonomous contraction bounds speed by max abs force at the exact initial loss.
    start=[Fraction(768-k,768)for k in counts]
    v=[]
    for a,b in zip(start,start[1:]+start[-1:]):
        d=a-b
        v.append(a/8+max(0,d-d*d/4-Fraction(fee,Q)))
    r=Fraction(33,16*Q)+Fraction(17,16*m)*max(v)
    return ceil(L*r.numerator,r.denominator)
def trial(op,hits,fee,m):
    vec=[((768-i)*Q+384)//768 for i in hits]
    w=[4*Q*m]*5
    err=radius(hits,fee,m)
    hist=sha256()
    for _ in range(m):
        vec,w,flags=cell(op,vec,w,fee,m)
        hist.update(bytes(flags))
    _,_,flag=cell(op,vec,w,fee,m)
    status=[]
    for j,(a,b)in enumerate(zip(vec,vec[1:])):
        gain=8*Q*(a-b-fee)-2*(a-b)**2
        # p(d)=d-d^2/4 is increasing throughout [-1,1]. Extend at most 2E.
        center=(a-b)*(L//Q)
        def margin(d):return 4*L*(d-fee*(L//Q))-d*d
        lo=margin(max(-L,center-2*err))
        hi=margin(min(L,center+2*err))
        decision=1 if lo>0 else (0 if hi<0 else None)
        check(decision is None or decision==flag[j])
        status.append(decision)
    return dict(n=m,loss_q24=vec,residual=w,radius_q40=err,hold0_edit1=status,trace=hist.hexdigest())
def run(path,scores,baseline):
    op=HIA(path)
    buf=scores.read_bytes()
    check(sha(buf)==TARGET)
    check(sha(baseline.read_bytes())=='e674badcfaff02fcce36e9915c976d713af7c092d07bdc9d2c56e8847ee33af9')
    reference=json.loads(baseline.read_bytes())
    arms=json.loads(buf)['arms']
    story={}
    total=[0,0,0,0,0]
    for metric in ('joint','exact'):
        hits=[arms[n]['all'][metric]for n in ('spanroot','span1','span2','span3','spanlocal')]
        report={}
        for fee in PRICE:
            rows=[trial(op,hits,fee*Q//128,m) for m in (32,128,512,2048,8192)]
            base=reference['terminal'][metric]['prices'][str(fee)]
            for k,row in enumerate(rows):
                signs=row['hold0_edit1']
                check(all(g is None or g==b for g,b in zip(signs,base['certified'])))
                total[k]+=sum(g is not None for g in signs)
            allrows=rows+base['grids']
            for j in range(5):
                lo=max(t['loss_q24'][j]*(L//Q)-t['radius_q40'] for t in allrows)
                hi=min(t['loss_q24'][j]*(L//Q)+t['radius_q40'] for t in allrows)
                check(lo<=hi)
            report[str(fee)]=rows
        story[metric]=report
    bad=0
    for x,f,n in [([],0,2),([0],0,2),([[0,0,0]]*2731,0,2),([[Q+1,0,0]],0,2),
            ([[0,Q+1,0]],0,2),([[Q,Q,0]],Q//8+1,2),([[Q,Q,0]],0,1),([[0,Q,0]],0,65537),
            ([[0,0,16*Q]],0,2),([[Q,Q,2**64-1]],0,65536)]:
        check(op.call(x,f,n)[0]==1)
        bad+=1
    for m in (2,3,4096,65536):
        for fee in (0,1,Q//8):
            t=[0,Q,Q,0,1,0,Q-1,Q//2,0]
            for w in (0,8*Q*m-1):cell(op,t,[w]*len(t),fee,m)
    lo,hi=expbounds()
    alone=[]
    for m in [4,64,1024,8192,65536]:
        z,w=[16384],[4*Q*m]
        for _ in range(m):z,w,_=cell(op,z,w,0,m)
        # For pure discount the Euler scheme has a sharper local derivative 1/8.
        ticks=Fraction(9,16)+Fraction(16384,128*m)
        check(z[0]-ticks<=lo*16384 and z[0]+ticks>=hi*16384)
        alone.append([m,z[0],w[0],str(ticks)])
    m=8192
    p=15000
    a=[16384,0]
    w=[4*Q*m]*2
    hold=0
    for _ in range(m):
        a,w,choice=cell(op,a,w,p,m)
        hold+=1-choice[0]
    _,_,chosen=cell(op,a,w,p,m)
    # Discarding the remainder each step keeps the initial state fixed.
    cold=[16384,0]
    ref,_,naive=cell(op,cold,[4*Q*m]*2,p,m)
    check(ref==cold and naive[0]==1 and a[0]<p and chosen[0]==0)
    # The exact first loss satisfies x' <= -x/8.
    check(hi*16384<p)
    counterexample=dict(m=m,price=p,baseline=cold,proposal=a,raw=naive[0],
           compensated=chosen[0],hold_steps=hold,continuous=0)
    return dict(source=sha(Path(__file__).read_bytes()),elf=ELF,score=TARGET,counterexample=counterexample,
        checked_signs=total,one_state=alone,calls=op.calls,bad=bad,terminal=story)
def expbounds():
    x=Fraction(1)
    total=x
    for k in range(1,11):
        x*=-Fraction(1,8*k)
        total+=x
    return total-x,total
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
