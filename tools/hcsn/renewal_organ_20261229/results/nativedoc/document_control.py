"""Ordinary explicit ages and intervening wrong-slot controls against HIA retention."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from document_app import *
from statistics import median
class Two:
    def __init__(self):self.microsteps=0;self.reset()
    def reset(self):self.ages=[0,0];self.v=[0,0]
    def operate(self,dt,side=None,value=0,denied=False):
        self.microsteps+=1
        for i,end in enumerate((16,48)):
            if self.v[i]:
                self.ages[i]+=dt
                if self.ages[i]>end:self.v[i]=self.ages[i]=0
        if side is not None and not denied:self.v[side]=value;self.ages[side]=0
        return self.v[0],self.ages[0],self.v[1],self.ages[1]
class Offset(Two):
    def __init__(self,slot):
        super().__init__();self.which=slot
    def operate(self,dt,side=None,value=0,denied=False):
        if self.which==side and value:value=1+value%16
        return super().operate(dt,side,value,denied)
def run(dep):
    with tempfile.TemporaryDirectory(dir=ROOT)as d:
        p=Path(d);items=data(p)
        build(program(),'dual',dep,p)
        build((ROOT/'route.hepta').read_text(),'route',dep,p)
        route_fn=function(p/'route.so','route')
        h=Dual(maps(1024),function(p/'dual.so','dual'))
        two=Two()
        w=patch(PRIOR,'Azure',5,60,True)
        correct,proof=infer(two,route_fn,items,w)
        hit=lambda q:sum(a==b for x,y in zip(q,correct,strict=True)for a,b in zip(x,y,strict=True))
        charges={'native':[],'explicit':[]}
        for j in range(14):
            for name in (['native','explicit']if j%2 else ['explicit','native']):
                obj=h if name=='native'else two
                t=time.perf_counter_ns()
                batch,r=infer(obj,route_fn,items,w)
                charges[name].append((time.perf_counter_ns()-t)//1000)
                assert r['trace']==proof['trace']and batch==correct
        # Neither a stale nor an off-by-one but valid address is detectable from the
        # signed range alone. Preserve all wrong results instead of abstaining.
        shifted={}
        for slot in range(2):
            batch,r=infer(Offset(slot),route_fn,items,w)
            shifted[str(slot)]=dict(accepted=r['admitted'],ordered_rows_correct=hit(batch))
        return dict(explicit_rows=64,crossed_rows=64*14,runtimes_us={n:dict(low=min(t),median=median(t),high=max(t))for n,t in charges.items()},
                    same_trace=proof['trace'],offset_injected=shifted,
                    note='Kernel plus host and route. Excludes compilation, table generation and document I/O.')
if __name__=='__main__':print(json.dumps(run(sys.argv[1]),sort_keys=True))
