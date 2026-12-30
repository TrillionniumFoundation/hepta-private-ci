"""A future gate, no deployment actions. One site and one fixed scoring criterion per gate."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from aggregate_core import COST,LIMIT,FX,POINTS,check,frozen,emit,avg,probabilities
from aggregate_plan import main as plan
SCALE=1<<60

class Gate:
    def __init__(self,origin,mode='risk'):
        design=plan()[origin][mode]
        self.site=origin
        self.mode=mode
        self.coeffs=[tuple(1+design['gain']['eta']*(score-COST)for score in (FX if mode=='risk' else POINTS)),
                     tuple(1+design['harm']['eta']*(LIMIT-h)for h in (0,1,0))]
        self.state=[SCALE]*3
        self.upper=[SCALE]*3
        self.log=[[],[],[]]
        self.fired=[None]*3
        self.seen=set()
    def ingest(self,group,n,win,loss,missing=0):
        check(type(group)is str and group and group not in self.seen,'duplicate or invalid group')
        check(all(type(a)is int and a>=0 for a in (n,win,loss,missing)) and
               n and win+loss+missing<=n,'paired report')
        weights=(F(win,n),F(loss+missing,n),F(n-win-loss-missing,n))
        growth=[avg(weights,z) for z in self.coeffs]+[F(100*(n-missing),99*n)]
        self.seen.add(group)
        for j,t in enumerate(growth):
            if self.fired[j] is not None:continue
            self.log[j].append(t)
            self.state[j]=self.state[j]*t.numerator//t.denominator
            self.upper[j]=-((-self.upper[j]*t.numerator)//t.denominator)
            if self.state[j]>=20*SCALE:self.fired[j]=len(self.seen)
            elif self.upper[j]>=20*SCALE:
                # A narrow interval may straddle the threshold. Compare the exact integer products.
                factors=self.log[j]
                while len(factors)>1:
                    factors=[factors[k]*factors[k+1] for k in range(0,len(factors)-1,2)]+factors[-1:]*(len(factors)%2)
                if factors[0]>=20:self.fired[j]=len(self.seen)
                else:
                    self.state[j]=factors[0]*SCALE//1
                    self.upper[j]=-((-factors[0]*SCALE)//1)
        return all(self.fired)
def examples():
    data=frozen()
    out={}
    for site in ('audio','fsdd'):
        row=data[site+'/negative1/parent']
        for mode in ('raw','risk'):
            g=Gate(site,mode)
            probs=probabilities(row)
            fixed=[avg(probs,z) for z in g.coeffs]+[F(100,99)]
            finite_max=[str((b**60*10000//1)/10000) for b in fixed]
            # Repeated mathematical unit test: identical proportions, no new observational evidence.
            done=False
            for i in range(1,25000):
                done=g.ingest('synthetic-'+str(i),row['n'],row['wins'],row['losses'])
                if done:break
            check(done,'matching arithmetic')
            try:g.ingest('synthetic-1',300,0,0)
            except ValueError:duplicate=True
            else:raise ValueError('duplicate accepted')
            out[site+'/'+mode]=dict(geometric_bound_60_approx=finite_max,synthetic_first_pass=g.fired,
                                     duplicate_rejected=duplicate)
    t=Gate('audio','risk')
    for i in range(500):check(not t.ingest(str(i),100,90,0,10),'low coverage')
    out['insufficient'] = t.fired
    return out
if __name__=='__main__':emit(examples())
