"""Per-query preflight. No gallery distance is evaluated before the route is fixed."""
import numpy as np
from event_retrieve import EventBank, FIELDS, check

class GuardedBank:
    def __init__(self,engine,bank,frames,choose=None,forward=None,workers=1):
        if forward is None:
            from film_span_direct import forward
        check(len(bank)>=640)
        self.event=EventBank(engine,bank,frames,choose,workers)
        self.bank,self.forward=bank,forward
    def route(self,clips):
        raw=self.event.frames(clips,1)
        packed=self.event.ev.events(raw,self.event.h)
        eligible=(~packed.clipped)&(packed.original_count>=3)
        a,p=raw
        b,q=packed.data
        for i in np.flatnonzero(eligible):
            part=slice(q[i],q[i+1])
            y=np.repeat(b[part],packed.end[part]-packed.start[part],axis=0)
            residual=a[p[i]:p[i+1]].astype('f8')-y
            if np.max((residual*residual).sum(axis=1))>.12**2:
                eligible[i]=False
        return eligible
    def propose(self,clips,details=False,event_bounds=True):
        check(1<=len(clips)<=256)
        gate=self.route(clips)
        result={}
        for accept in (True,False):
            idx=np.flatnonzero(gate==accept)
            if not len(idx):continue
            subset=[clips[i] for i in idx]
            block=(self.event.propose(subset,event_bounds=event_bounds) if accept else
                   self.forward(self.event.engine,subset,self.bank,self.event.frames))
            for k in FIELDS:
                if k not in result: result[k]=np.empty((len(clips),16),block[k].dtype)
                result[k][idx]=block[k]
        if details:return result,gate
        return result
    def batches(self,clips,batch_size=64,event_bounds=True):
        check(len(clips)>0 and type(batch_size)==int and 1<=batch_size<=256)
        chunks=[self.propose(clips[i:i+batch_size],event_bounds=event_bounds)
                for i in range(0,len(clips),batch_size)]
        return {k:np.concatenate([r[k] for r in chunks]) for k in FIELDS}
