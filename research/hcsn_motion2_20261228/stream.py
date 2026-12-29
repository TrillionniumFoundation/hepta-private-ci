"""Explicit non-dispatching V2 child. Causal trailing window, 50 Hz, 64 sample hop."""
from pathlib import Path
import numpy as np
if __package__:
    from . import motion2 as m
    from .replay2 import check_freeze
else:
    import motion2 as m
    from replay2 import check_freeze


class MotionStream:
    """One source per instance. Provide a consecutive local sample index starting at zero."""
    def __init__(self,patch,size):
        m.require(size in m.DIMS,'model size')
        check_freeze(Path(patch))
        self.rows = m.edit(Path(patch),size)[1]
        for data in self.rows.values():
            data.setflags(write=False)
        self.samples = np.zeros((128,6),dtype=float)
        self.next = 0

    def clear(self):
        self.samples.fill(0)
        self.next = 0

    def update(self,index,value):
        m.require(isinstance(index,int) and type(index)!=bool and index==self.next,'missing or repeated sample')
        point = np.asarray(value,dtype=float)
        m.require(point.shape==(6,) and np.isfinite(point).all(),'one synchronized frame')
        # Process each complete window before accepting any sample to its right.
        self.samples[index%128] = point
        self.next += 1
        if self.next<128 or self.next%64:
            return None
        view = self.samples[(np.arange(128)+self.next)%128]
        v = m.codes(view[None])
        scores = m.score(*m.snap(*m.project(v,self.rows)))
        order = np.argsort(-scores[0],kind='stable')
        return dict(start=self.next-128,end=index,class_id=int(order[0])+1,
                    gap=float(scores[0,order[0]]-scores[0,order[1]]))


def synthetic(patch):
    t = np.arange(384)/50
    prefix = np.stack([1+.18*np.sin(9*t),np.sin(2*t)*.12,.05*np.cos(t),
                       .7*np.cos(10*t),.6*np.sin(10*t),.55*np.cos(11*t)],axis=1)
    out = {}
    for size in m.DIMS:
        stream = MotionStream(patch,size)
        def collect(x):
            stream.clear()
            return [rec for i,point in enumerate(x) if (rec:=stream.update(i,point)) is not None]
        values = collect(prefix)
        suffix = prefix.copy()
        suffix[256:] = 0.
        alt = collect(suffix)
        m.require(values[:3]==alt[:3] and values[-1]!=alt[-1],'future dependence test')
        m.require(len(values)==5,'hop')
        for rec in values:
            x = prefix[rec['start']:rec['end']+1]
            s = m.score(*m.ideal(m.codes(x[None])))
            m.require(int(m.choose(s)[0])+1==rec['class_id'],'window alignment')
        stream.clear()
        for i,frame in [(1,prefix[0]),(0,np.full(6,np.nan)),(0,np.zeros(5))]:
            try:
                stream.update(i,frame)
            except ValueError:
                continue
            raise AssertionError('invalid frame accepted')
        m.require(stream.next==0,'state changed on rejection')
        out[size] = dict(complete=len(values),invariant_prefix=3,rejections=3)
    return out


if __name__=='__main__':
    import argparse,json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('patch',type=Path)
    print(json.dumps(synthetic(p.parse_args().patch),indent=2,sort_keys=True))
