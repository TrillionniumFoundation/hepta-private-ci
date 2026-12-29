"""Separate conditional mode scores from clock odds to isolate rounding paths."""
import numpy as np
from clock import Bank as JointBank, Stream as JointStream, step, softmax, MODES, check


class Bank(JointBank):
    def __init__(self,n,op=step,prior=None):
        super().__init__(n,op,prior)
        self.clock_log=np.zeros((n,2),dtype=np.float64)

    def posterior(self):
        return softmax(self.clock_log)

    def assimilate(self,count,ms,y):
        z=np.broadcast_to(np.asarray(y),(self.n,))
        check(z.dtype.kind in 'iu' and np.isin(z,[0,1]).all(),'binary outcome')
        forecasts,b,p=self.view(count,ms)
        event=z[:,None,None]==1
        high=p*np.where(event,MODES[:,2],1-MODES[:,2])
        likelihood=high+(1-p)*np.where(event,MODES[:,1],1-MODES[:,1])
        logs=self.logmass+np.log(likelihood)
        clock_log=self.clock_log+np.log(np.where(z[:,None],forecasts[:,:2],1-forecasts[:,:2]))
        self.clock_log=clock_log-clock_log.max(axis=1,keepdims=True)
        # Normalize inside each hypothesis, never across its competitors.
        self.logmass=logs-logs.max(axis=2,keepdims=True)
        self.b,self.a=b,self.encode(high/likelihood)
        return forecasts


class Stream(JointStream):
    def __init__(self,op=step):
        super().__init__(op)
        self.bank=Bank(1,op)
