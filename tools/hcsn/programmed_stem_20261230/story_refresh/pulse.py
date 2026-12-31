"""A second implementation retains both continuous HCSN states across every refresh pulse."""
import json,sys,tempfile
from pathlib import Path
from fractions import Fraction as F
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from cell import Kernel,sense,need,UNIT,HIGH,MAX_GEN,Q,RESIDUAL
from latest import Latest,dp
from experiment import panel,cases,faults
from crossing import I,start,hit,expminus

class Pulse(Latest):
    def renew(self,i):
        if self.run<8 or self.local<2*UNIT or self.a.min()<.5:return False
        b,a=self.k.start(self.k.excite(i),state=(self.b,self.a))
        j,gap=sense(a)
        if j is None or not np.array_equal(i,j) or gap<.062 or not np.all((b>=0)&(b<=1)):return False
        self.b,self.a=b,a
        return True

def certify():
    h0=hit(0)
    h1=hit(F(4,5))
    arm=I(F(1,2))+h0
    eq=F(1,2)/arm
    need(h1.lo>h0.hi)
    start_bound=eq+(I(F(1,4))-eq)*expminus(2*arm)-17*(F(RESIDUAL)+F(1,Q))
    need(start_bound.lo>F(1,2))
    g=start(0)[1]-start(F(4,5))[1]
    pulse=g-2*F(RESIDUAL)
    need(pulse.lo>F(62,1000))
    return dict(pre_lower=start_bound.show()[0],exact_gap_lower=g.show()[0],
              perturbed_gap_lower=pulse.show()[0],pulse_guard=.062)

def run():
    k=Kernel()
    x,y,expected=panel(k)
    kick,probe=faults()
    report={}
    initial=k.start(x)
    for key,seq in [*cases(),('full',[HIGH]*(9*MAX_GEN+1))]:
        p=Pulse(k,x)
        pre=post=1.
        regenerated=0
        checks=0
        for j,d in enumerate(seq):
            last=p.gen
            lo=float(p.a.min())
            need(p.advance(p.age+d,kick=kick,probe=probe))
            i,gap=sense(p.a,probe)
            need(np.array_equal(i,np.arange(11)))
            post=min(post,gap)
            if p.gen>last:
                pre=min(pre,lo)
                regenerated+=1
                # Active dynamics have continued and differ from a fresh pulse followed by this increment.
                control=Latest(k,x,'host')
                need(control.advance(d,kick=kick))
                need(not np.array_equal(p.b,control.b) and not np.array_equal(p.a,control.a))
                if regenerated%16==1 or key!='full':
                    need(np.array_equal(p.read(p.age,y,probe=probe),expected))
                    checks+=1
        need(np.array_equal(p.read(p.age,y,probe=probe),expected))
        expected_count=dp(seq,k.t)
        need(regenerated==expected_count==p.gen)
        report[key]=dict(regenerations=regenerated,steps=len(seq),different_both=regenerated,
                       minimum_a_before_pulse=pre,minimum_read_gap=post,native=p.native,readbacks=checks+1)
    return dict(certificate=certify(),traces=report)
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tempfile.tempdir=tmp
        print(json.dumps(run(),indent=1,sort_keys=True))
