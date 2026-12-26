"""Equal cold and reused exact-update measurements with separate warm-up audits."""
from collections import Counter
from time import perf_counter_ns

from ..direct_line.dyadic import prepare
from ..direct_line.solver import PRIMARY,initial
from ..direct_line.wire import Ledger,wire_plan
from ..direct_roots.search import solve
from ..model import check
from .operations import Native


METHODS = ("integer","hia","c")
REPEATS = 3


class Compare:
    def __init__(self,item):
        self.item = item
        self.residuals = self.gradients = 0

    def residual(self,x,subtract=True):
        actual = self.item.residual(x,subtract)
        check(actual==self.item.source.residual(x,subtract),"local residual")
        self.residuals += 1
        return actual

    def gradient(self,residual):
        actual = self.item.gradient(residual)
        check(actual==self.item.source.gradient(residual),"local gradient")
        self.gradients += 1
        return actual


def prepare_all(rows,call):
    if call is None:
        return [prepare(a,y) for a,y in rows]
    return [Native(a,y,call) for a,y in rows]


def run_once(rows,encoded,cap,center):
    start = perf_counter_ns()
    plan = wire_plan(8,8,True,cap)
    link = Ledger(plan)
    anchor,d = initial(rows,link,8,True)
    setup = perf_counter_ns()
    model,bill,trajectory,values,stages = solve(rows,encoded,link,anchor,d,center,"diagonal")
    end = perf_counter_ns()
    timing = dict(initial=setup-start,engine=stages[-2],independent=stages[-1],
                  training=setup-start+stages[-2],with_audit=end-start)
    return (model,bill,trajectory,values),timing


def verify(result,expected,model):
    begin = perf_counter_ns()
    beta,bill,trajectory,values = result
    check(beta.tobytes()==model.tobytes(),"model")
    check(bill["costs"]==expected["costs"] and bill["spent"]==expected["spent"],"bill")
    check(trajectory==expected["steps"],"all steps")
    check(values[1:4]==[expected[k] for k in ("loss","gap","distance")],"training metrics")
    return perf_counter_ns()-begin


def counters(items):
    clock,cost = Counter(),Counter()
    for row in items:
        if isinstance(row,Native):
            clock.update(row.clock)
            cost.update(row.cost)
            row.clock.clear()
            row.cost.clear()
    return dict(clock),dict(cost)


def pair(rows,cap,center,call,expected,model):
    start = perf_counter_ns()
    data = prepare_all(rows,call)
    prepared = perf_counter_ns()
    out,first = run_once(rows,data,cap,center)
    first["verification"] = verify(out,expected,model)
    first["preparation"] = prepared-start
    first["standalone"] = first["preparation"]+first["training"]
    first["stages"],cost = counters(data)
    out,again = run_once(rows,data,cap,center)
    again["verification"] = verify(out,expected,model)
    again["stages"],repeat = counters(data)
    check({k:v for k,v in cost.items() if k!="retained_bytes"}==repeat,"reused counts")
    return dict(cold=first,reused=again),cost


def benchmark(rows,index,center,old,model,calls):
    expected = old["variants"][PRIMARY]
    cap = old["cap"]
    records,timing = {},{}
    for i in range(3):
        name = METHODS[(i+index)%3]
        start = perf_counter_ns()
        data = prepare_all(rows,calls.get(name))
        if name!="integer":
            data = [Compare(row) for row in data]
        result,_ = run_once(rows,data,cap,center)
        verify(result,expected,model)
        timing[name] = dict(warm=perf_counter_ns()-start,pairs=[])
        records[name] = ({} if name=="integer" else
                    dict(residuals=sum(v.residuals for v in data),gradients=sum(v.gradients for v in data)))
    for j in range(REPEATS):
        for i in range(3):
            name = METHODS[(i+j+index)%3]
            clocks,cost = pair(rows,cap,center,calls.get(name),expected,model)
            timing[name]["pairs"].append(clocks)
            if j==0:
                records[name]["cost"] = cost
            check(cost==records[name]["cost"],"repeat counts")
    check(records["hia"]==records["c"],"native frames")
    out = dict(methods=records,spent=expected["spent"],cap=cap,steps=len(expected["steps"]),
               accepted=sum(s[1] for s in expected["steps"]),gap=expected["gap"])
    return out,timing
