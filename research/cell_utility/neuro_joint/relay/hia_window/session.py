"""Keep the original four-slot receipt implementation. Replace the projection loop."""
from time import perf_counter_ns

import numpy as np

from ..model import check
from ..task_mix.mix import K,forecast
from ..window_gate.kernel import formula
from ..window_gate.session import LIMIT,MAX_KEY,SLOT,WIDTH,Window,upward
from .kernel import compare,scalar


ARMS = ("batch","scalar","host")


class Benchmark:
    def __init__(self,batch,native):
        self.methods = (batch.convert,lambda p,q,b:scalar(p,q,b,native),
                        lambda p,q,b:scalar(p,q,b,formula))
        self.records = []

    def run(self,p,q,b):
        calls = self.methods
        out = calls[0](p,q,b)
        compare(out,calls[1](p,q,b))
        compare(out,calls[2](p,q,b))
        ticks = np.empty((5,3),np.int64)
        for i in range(5):
            for j in range(3):
                k = (len(self.records)+i+j)%3
                fn = calls[k]
                start = perf_counter_ns()
                value = fn(p,q,b)
                end = perf_counter_ns()
                ticks[i,k] = end-start
                compare(out,value)
                del value
        self.records.append((len(p),ticks))
        return out

    def summarize(self):
        sizes = np.array([n for n,_ in self.records])
        ns = np.stack([v for _,v in self.records])
        med = np.median(ns,axis=1)
        def report(i):
            p50,p95,p99 = np.quantile(med[:,i],[.50,.95,.99]).tolist()
            return dict(p50=p50,p95=p95,p99=p99,total_ns=int(ns[:,:,i].sum()),
                        paired_batch_wins=int((med[:,0]<med[:,i]).sum()))
        rows = {k:report(i) for i,k in enumerate(ARMS)}
        for k in ARMS[1:]:
            rows[k]["batch_median_lower"] = rows["batch"]["p50"]<rows[k]["p50"]
            rows[k]["batch_total_lower"] = rows["batch"]["total_ns"]<rows[k]["total_ns"]
        return dict(tasks=len(sizes),rows=int(sizes.sum()),minimum=int(sizes.min()),
                    maximum=int(sizes.max()),passes=5,arms=rows)


class BatchedWindow(Window):
    def __init__(self,benchmark):
        super().__init__(benchmark)
        self.reference = Window(formula)

    def check_state(self):
        other = self.reference
        check((self.closed,self.next,self.balance)==(other.closed,other.next,other.balance)
              and np.array_equal(self.total,other.total) and
              self.slots.tobytes()==other.slots.tobytes(),"state drift")

    def issue(self,key,x):
        check(not self.closed and type(key) is int and key==self.next<=MAX_KEY,"sequence")
        check(type(x) is np.ndarray and x.ndim==2 and x.shape[1]==K and 0<len(x)<=LIMIT
              and np.all((x>=0.)&(x<=1.)),"shape")
        f = np.exp(-2.*(self.total-self.total.min()))
        p,_ = forecast(x,f/f.sum(),"substitution")
        q,b = x[:,-1],self.balance//2
        s,costs,fallback,clipped = self.kernel.run(p,q,b)
        u = upward(int(costs.max(axis=1).sum()),len(x))
        check(0<=u<=b,"reservation")
        index = key%WIDTH
        old = self.slots[index]
        retired = int(old["live"])
        expired = int(old["upper"]) if retired else 0
        check(not retired or int(old["key"])+WIDTH==key,"retired")
        self.slots[index] = np.zeros((),dtype=SLOT)
        row = self.slots[index]
        row["live"],row["key"],row["upper"],row["n"] = True,key,u,len(x)
        row["experts"][:len(x)] = x
        row["costs"][:len(x)] = costs
        self.balance -= u
        self.next += 1
        record = dict(upper=u,expired=expired,retired=retired,fallback=fallback,clipped=clipped,
                      changed=int(np.count_nonzero(s!=q)))
        original,prior = self.reference.issue(key,x)
        check(np.array_equal(s.view("<u8"),original.view("<u8"))
              and all(prior[k]==v for k,v in record.items()),"issue drift")
        self.check_state()
        return s,record

    def acknowledge(self,key,y):
        now = super().acknowledge(key,y)
        old = self.reference.acknowledge(key,y)
        self.check_state()
        check(now["debit"]==old["debit"] and now["forfeit"]==old["forfeit"],"refund drift")
        return now["debit"]

    def close(self):
        result = super().close()
        check(result==self.reference.close(),"retirement drift")
        self.check_state()
        return result
