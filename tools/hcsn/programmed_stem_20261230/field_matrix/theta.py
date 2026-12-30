"""A second native program. Read binary active-set histories with a compiled 27-mode theta kernel."""
from pathlib import Path
from itertools import product
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from program import Program,MAX,OUT
from matrix import Session
sys.path.insert(0,str(D.parent))
from hia_theta import positive_grid,ThetaMemory
import numpy as np
Q=1<<24
DT=.35
TWORDS=OUT+(MAX+1)//8

def coefficients(dt=DT):
    rates,mass,_=positive_grid()
    c=np.exp(-dt*rates)
    step=-np.expm1(-dt*rates)
    return np.asarray([mass@(step*c**j) for j in range(3)])
REAL=coefficients()
W=tuple(map(int,np.rint(Q*REAL)))
SEP=Q//4
PRIOR=W[0]+W[2]//2
assert W[0]<Q//2 and W[0]>SEP>W[1]+W[2] and W[1]>W[2]>1
class Timed(Program):
    output_bytes=TWORDS*8
    shape={**Program.shape,'timed':Program.shape['start']}
    def begin(self):
        self.ctx('start')
        w,=self.param('scratch')
        self.branch(self.cond('lt',self.read(w,12),4),self.j('timed'))
        self.ctx('timed')
    def initialize_extra(self,w):
        self.op('buffer.fill_range',w,self.offset(OUT),self.literal(MAX+1,'usize'),self.literal(0,'u8'),kind=None)
        for i in (13,14,15):self.write(w,i,0)
    def gate(self,w,root,dest,fresh):
        depth,=self.param('depth')
        profile=self.read(w,12)
        loc=self.conv(self.plus(8*OUT,dest),'usize')
        x=self.conv(self.op('buffer.load',w,loc,kind='u8'),'u64')
        # Each destination carries a three-bit trajectory. Missing steps automatically leave a zero.
        now=self.op('bit.or',x,self.op('int.shl.checked',1,depth))
        trail=self.op('int.shl.checked',now,self.minus(2,depth))
        activation=self.plus(*(self.times(self.mask(self.right(trail,2-j),1),v) for j,v in enumerate(W)))
        active=self.cond('ge',activation,self.select(self.cond('eq',profile,3),Q//2,SEP))
        repeated=self.cond('ge',activation,PRIOR)
        test=self.select(self.cond('eq',profile,1),self.select(repeated,1,0),
                self.select(self.cond('eq',profile,2),self.select(repeated,0,1),1))
        keep=self.union(self.cond('lt',depth,2),self.cond('eq',test,1))
        yes=self.intersect(fresh,active,keep)
        self.op('buffer.store',w,loc,self.conv(self.select(yes,now,x),'u8'),kind=None)
        for j,value in [(13,self.select(fresh,activation,0)),(14,self.select(fresh,1,0)),
                        (15,self.select(self.intersect(fresh,repeated,self.cond('eq',depth,2)),1,0))]:
            self.write(w,j,self.plus(self.read(w,j),value))
        return yes
class SessionTheta(Session):
    out_words=TWORDS
    def __init__(self,fn,weights,profile=0):
        if type(profile)!=int or not 0<=profile<4:raise ValueError('temporal profile')
        super().__init__(fn,weights)
        self.work[12]=profile
    def summary(self):return tuple(self.work[13:16])

def produce():
    h=Timed()
    h.emit()
    return ('\n'.join(h.lines)+'\n').encode('ascii')

def verify():
    # Compare all finite binary histories to the old positive-grid recurrence, without any movie inputs.
    rates,mass,_=positive_grid()
    assert np.all(rates>0) and np.all(mass>0) and abs(sum(mass)-1)<1e-13
    maxima=[0.,0.]
    checked=0
    for length in (1,2,3):
        for hist in product([0,1],repeat=length):
            reading=sum(W[i]*v for i,v in enumerate(hist[::-1]))
            assert (reading>=SEP)==bool(hist[-1])
            assert (reading>=PRIOR)==bool(hist[-1] and any(hist[:-1]))
            for j,backend in enumerate(('f64','q24')):
                memory=ThetaMemory(backend=backend)
                for pulse in hist:x=float(memory.step(np.asarray([pulse]),DT)[0])
                maxima[j]=max(maxima[j],abs(x-reading/Q))
                assert abs(x-reading/Q)<=memory.error_bound+1.5/Q+1e-13
            checked+=1
    trials=[]
    for dt in (1e-8,.01,.35,1.,3.):
        w=coefficients(dt)
        trials.append(dict(dt=dt,current=float(w[0]),older=float(sum(w[1:])),
                    threshold_possible=bool(w[0]>sum(w[1:])),quarter_ok=bool(w[0]>=.25>sum(w[1:]))))
    lengths={}
    for key,cut in (('quarter',.25),('any_threshold',float(REAL[0]))):
        for h in range(2,1000):
            upper=float(mass@(np.exp(-DT*rates)-np.exp(-DT*rates*h)))
            if upper>=cut:
                lengths[key]=dict(first_horizon=h,max_old=upper)
                break
    assert len(lengths)==2
    return dict(modes=len(rates),weights=W,real=list(map(float,REAL)),horizon=lengths,dt=DT,
      pulse_cut=SEP,revisit_cut=PRIOR,max_error_vs_f64=maxima[0],max_error_vs_q24_recurrence=maxima[1],
      checked_histories=checked,steps=trials,bytes=TWORDS*8)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('keep assertions')
    target=D/'timed.hepta'
    if target.exists():assert target.read_bytes()==produce()
    else:target.write_bytes(produce())
    print(json.dumps(verify(),sort_keys=True))
