"""Compare active and full direct and block-recursive proposals in a shared transaction."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns

import numpy as np

import rolling as r
import rolling_run as z
from rolling import D,require

OPERATORS = ("active_direct","full_recursive","active_recursive","full_direct")
ORDERS = ((0,1,3,2),(1,2,0,3),(2,3,1,0),(3,0,2,1))


class Matched(r.Online):
    def __init__(self,mode):
        require(mode in OPERATORS,"method")
        region,kind = mode.split("_")
        super().__init__(kind)
        self.compressed = region=="active"
        self.timing = Counter()

    def _estimate(self,active,a,h,x,y):
        tic = process_time_ns()
        if self.kind=="recursive":
            if self.compressed:
                view = np.ix_(active,active)
                p,w,xw = self.p[view],self.w[active],x[:,active]
            else:
                p,w,xw = self.p,self.w,x
            start = process_time_ns()
            if len(xw):
                p,w = r.recursive(p,w,xw,y)
            end = process_time_ns()
            if self.compressed:
                self.p[view] = p
            else:
                self.p = p
                inactive = self.g.diagonal()==0
                require(not w[inactive].any(),"inactive update")
                w = w[active]
        else:
            if self.compressed:
                system,rhs = a,h
            else:
                system,rhs = self.g.copy(),self.h
                system.flat[::D+1] += 4
            start = process_time_ns()
            w = r.chol(system,rhs)
            end = process_time_ns()
            if not self.compressed:
                inactive = self.g.diagonal()==0
                require(not w[inactive].any(),"inactive solve")
                w = w[active]
        bound = process_time_ns()
        q,norm = r.attempt(a,h,w)
        finish = process_time_ns()
        self.timing["selection"] += start-tic+bound-end
        self.timing["kernel"] += end-start
        self.timing["validation"] += finish-bound
        return w,q,norm,0


def trial(mode,stream,truth):
    instance = Matched(mode)
    check = sha256()
    sizes = Counter()
    clock = Counter()
    for i,(packet,item) in enumerate(zip(stream,truth,strict=True)):
        pred,stats = r.transaction(instance,i,packet)
        expected,labels,table,g,h,q = item
        require(table==instance.map and labels==instance.labels and z.digest(instance.g)==g and
                z.digest(instance.h)==h,"statistics")
        sizes["steps"] += 1
        sizes["coefficient_diff"] += int((q!=instance.q).sum())
        sizes["decision_diff"] += sum(a!=b for a,b in zip(expected,pred,strict=True))
        sizes["fallback"] += stats["retry"]
        sizes["active"] += stats["active"]
        sizes["positions"] += len(packet)
        sizes["coefficients"] += q.size
        sizes["accepted"] += int(stats["residual"]<=(r.Q//64)**2)
        require(not instance.q[instance.g.diagonal()==0].any(),"silent coefficients")
        check.update(bytes([stats["retry"]]))
        check.update(z.digest(instance.q).encode())
        check.update(json.dumps(pred).encode())
        for field in z.CLOCKS:
            clock[field] += stats[field]
    clock.update(instance.timing)
    clock["other"] = clock["cpu"]-clock["selection"]-clock["kernel"]-clock["validation"]
    return dict(sizes,digest=check.hexdigest()),dict(clock)


def run(tele,folder,take=6):
    original = json.loads(Path(z.__file__).with_name("rolling_time.json").read_bytes())
    result = []
    for topic,target,stream in z.streams(tele,folder):
        ref = original["streams"][len(result)]
        require(ref["held"]==topic and ref["target"]==target,"locked order")
        truth,_ = z.reference(topic,target,stream)
        records = {}
        for order in ORDERS:
            for rank,j in enumerate(order):
                mode = OPERATORS[j]
                metrics,times = trial(mode,stream,truth)
                data = records.setdefault(mode,dict(result=metrics,clock=[]))
                require(metrics==data["result"],"repeat")
                data["clock"].append(dict(rank=rank,**times))
        result.append(dict(topic=topic,target=target,methods=records,
                           aligned=all(r["result"]["digest"]==ref["methods"]["direct"]["results"]["digest"]
                                       for r in records.values())))
        if len(result)==take:
            break
    return dict(orders=ORDERS,operators=OPERATORS,streams=result,production=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
