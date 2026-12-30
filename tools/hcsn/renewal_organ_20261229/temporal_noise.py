"""A family of Q38 heads for a trusted minimum one-step duration and larger read errors."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import temporal_decode as core


def declared(eps):
    step=core.reliable_step(eps)
    core.need(2*core.T+step<=core.Q//2,'coefficient range')
    factor=core.S//(core.Q//2)
    head=tuple((i,8+i,core.T*factor,(core.T+step)*factor,0) for i in range(8))
    return dict(eps=eps,required_us=step,threshold=2*core.T+step,
                rows=head+((0,0,0,0,0),)*12)


class SingleStep:
    def __init__(self,eps):
        self.spec=declared(eps)
        self.engine=core.h.CarryAssembly()

    def decide(self,x,y,dt,jitter=0):
        """For one confirmed update only. A lower bound for elapsed time is required."""
        core.need(type(dt) is int and dt>0 and type(jitter) is int and jitter>=0,'timestamp')
        e=self.spec['eps']
        a=core.vector(x,e)
        b=core.vector(y,e)
        if max(1,dt-jitter)<self.spec['required_us']:return None
        inputs=tuple(core.Q-z for z in a)+b+(0,)*16
        y,_=self.engine.step(inputs,self.spec['rows'],core.ZERO)
        scores=y[:8]
        return core.unique(scores) if sum(z>=self.spec['threshold'] for z in scores)==1 else None
