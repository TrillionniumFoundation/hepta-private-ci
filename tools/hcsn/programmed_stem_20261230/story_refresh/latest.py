"""An additional integer certificate. Latest feasible pre-step refresh under arbitrary ordered increments."""
import json,sys,tempfile,itertools
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from cell import Kernel,Cell,sense,LOW,HIGH,READ,RESIDUAL,UNIT,MARGIN,Q,MAX_STEPS,need
from experiment import panel,faults,cases
START=62*Q//1000
END=int((MARGIN+2*READ)*Q)
LOSS=int(2*RESIDUAL*Q)
class Latest(Cell):
    """No source ID. Store one Q24 lower gap. Evaluate the current tick before changing the latch."""
    def __init__(self,k,x,profile='greedy',**kw):
        need(profile in ('greedy','host','every9','every10'))
        super().__init__(k,x,'none',**kw)
        self.z=START
        self.profile=profile
        self.native=0
        if profile=='greedy':need(self.k._fn is not None)
    def renew(self,i):
        self.b,self.a=self.k.start(self.k.excite(i))
        return True
    def lower(self,z,u):
        if self.profile=='greedy':
            self.native+=1
            return self.k.tick(z,Q-u)-LOSS
        return z*u//Q-LOSS
    def advance(self,now,*,kick=None,probe=None):
        if self.failure:return False
        if type(now)!=int or not LOW<=now-self.age<=HIGH:return self._stop('missing_or_invalid_time')
        if now>self.ttl or self.steps>=MAX_STEPS:return self._stop('expired')
        if probe is not None and (type(probe)!=np.ndarray or probe.shape!=self.a.shape
                or probe.dtype!=self.a.dtype or not np.isfinite(probe).all()):
            return self._stop('invalid_probe')
        u=int(self.k.t[now-self.age-LOW,1])
        proved=self.profile in ('greedy','host')
        try:
            pending=self.lower(self.z,u) if proved else START
            if proved:due=pending<END
            else:due=self.run>=int(self.profile[5:])
            if due:
                if self.gen>=self.limit:return self._stop('generation_limit')
                i,gap=sense(self.a,probe)
                if i is None:return self._stop('ambiguous_refresh')
                if not self.renew(i):return self._stop('pulse_guard')
                self.local=self.run=0
                self.gen+=1
                pending=self.lower(START,u) if proved else START
            need(pending>=END)
        except ValueError:return self._stop('certificate_fault')
        if not super().advance(now,kick=kick,probe=probe):return False
        self.z=pending
        return True

def finish(seq,lookup):
    z=START
    for i in seq:z=(z*int(lookup[i-LOW,1]))//Q-LOSS
    return z

def dp(seq,lookup):
    # Deliberately independent policy solver. Enumerate every admissible contiguous interval.
    n=len(seq)
    partitions=[0]+[n+1]*n
    for first in range(n):
        z=START
        for last in range(first,n):
            z=(z*int(lookup[seq[last]-LOW,1]))//Q-LOSS
            if z<END:break
            partitions[last+1]=min(partitions[last+1],partitions[first]+1)
    need(1<=partitions[-1]<=n)
    return partitions[-1]-1

def lengths(k):
    def limit(d):
        seq=[]
        while finish(seq,k.t)>=END:seq.append(d)
        return len(seq)-1
    lo,hi=limit(HIGH),limit(LOW)
    need(lo==9 and hi==17)
    g=[finish([HIGH]*i,k.t) for i in range(11)]
    total=18176
    variants={}
    for n in (9,17):
        a,b=divmod(total,n)
        seq=[a]*(n-b)+[a+1]*b
        variants[n]=dict(duration=total,steps=seq,z=finish(seq,k.t),edits=dp(seq,k.t))
    need(variants[9]['edits']==0 and variants[17]['edits']==1)
    return dict(lower=lo,upper=hi,worst=HIGH,history=g,threshold=END,partition=variants)
def clock_evidence(k,x):
    # Same sum threshold as in the first experiment can disagree with the unit-mode clock.
    a,b=Cell(k,x),Cell(k,x,'sum')
    for _ in range(7):
        need(a.advance(a.age+2030) and b.advance(b.age+2030))
    need(a.gen==1 and b.gen==0)
    return dict(steps=7,increment=2030,age=a.age/UNIT,hia=a.gen,summed=b.gen)
def actual(k,x,y,base):
    kick,probe=faults()
    records={}
    for label,seq in cases():
        lower=dp(seq,k.t)
        rec={}
        c=Latest(k,x,'greedy')
        d=Latest(k,x,'host')
        least=1.
        for j,length in enumerate(seq):
            need(c.advance(c.age+length,kick=kick,probe=probe))
            need(d.advance(d.age+length,kick=kick,probe=probe))
            need((c.z,c.gen)==(d.z,d.gen))
            need(np.array_equal(c.a,d.a) and np.array_equal(c.b,d.b))
            raw,gap=sense(c.a)
            need(gap>=c.z/Q)
            source,gap=sense(c.a,probe)
            need(np.array_equal(source,np.arange(len(x))) and gap>=MARGIN)
            least=min(least,gap)
        need(c.gen==lower and c.native==len(seq)+c.gen)
        need(np.array_equal(c.read(c.age,y,probe=probe),base))
        fixed=Latest(k,x,'every9')
        for dt in seq:need(fixed.advance(fixed.age+dt,kick=kick,probe=probe))
        need(np.array_equal(fixed.read(fixed.age,y,probe=probe),base))
        records[label]=dict(steps=len(seq),dp=lower,hcsn_greedy=c.gen,host_greedy=d.gen,
             fixed9=fixed.gen,minimum_read_gap=least,native=c.native)
    return records
def negative(k,x,y):
    bad=Latest(k,x,'every10')
    for _ in range(10):need(bad.advance(bad.age+HIGH))
    idx,gap=sense(bad.a)
    need(idx is None and bad.read(bad.age,y) is None and not bad.advance(bad.age+HIGH))
    return dict(steps=10,raw_gap=gap,read='ambiguous',next=bad.failure)
def run():
    k=Kernel()
    x,y,base=panel(k)
    return dict(bounds=lengths(k),programs=actual(k,x,y,base),failure10=negative(k,x,y),
                timing_disagreement=clock_evidence(k,x))
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tempfile.tempdir=tmp
        print(json.dumps(run(),indent=1,sort_keys=True))
