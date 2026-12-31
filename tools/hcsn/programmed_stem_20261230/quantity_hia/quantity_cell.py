"""Typed SSA quantity graphs. No natural language or host arithmetic fallback."""
from collections import Counter
from pathlib import Path
import sys
import threading

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/"field_fraction"
sys.path[:0]=[str(HERE),str(PRIOR)]
from unit_hia import UnitMachine,sha
from fraction_cell import FractionCell
from integer_kernel import _BUILD_LOCK,Refuse
for name,directory in (("unit_hia",HERE),("integer_kernel",PRIOR),("fraction_cell",PRIOR)):
    if Path(sys.modules[name].__file__).resolve().parent!=directory:
        raise ValueError("wrong module "+name)
OPS=("add","sub","mul","div")
REASONS=("ok","invalid","unit_mismatch","exponent_overflow","native")
LIMIT=256


def valid_id(key):
    return type(key) is int and 0<=key<2**31


def sequence(obj,n):
    return type(obj) in (tuple,list) and len(obj)==n


class QuantityCell:
    """Single-assignment, no retained graph. Only run statistics and the last status trace persist."""
    def __init__(self,deps,checkpoint=None,base=None):
        self._lock=threading.RLock()
        self._counts=Counter()
        self.trace=[]
        self.last_status=None
        with _BUILD_LOCK:
            self._units=UnitMachine(deps)
            self._numbers=FractionCell(deps,checkpoint,base=base)
        self.identity={"unit":dict(self._units.identity),"number":dict(self._numbers.identity)}
        self._bound=self._snapshot()
        if tuple(map(sha,self._bound))!=tuple(self.identity[k]["model"] for k in ("unit","number")):
            raise ValueError("wrong model binding")

    def _snapshot(self):
        # Both v9 images own a mutable header, read-only coefficient region, and four tail bytes.
        return self._units.src.raw[24:-4],self._numbers._engine.src.raw[396:-4]

    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def close(self):
        with self._lock:
            if self._units is not None:
                self._numbers.close()
                self._units=None
                self._bound=None

    def _source(self,entry):
        if not sequence(entry,2) or not sequence(entry[1],6):raise Refuse("invalid")
        x,u=entry
        unit=tuple(u)
        if any(type(k) is not int or not -8<=k<=8 for k in unit):raise Refuse("invalid")
        canonical=self._numbers.canonical(x)
        if canonical is None:raise Refuse(self._numbers.last_status)
        return canonical,unit

    def _graph(self,values,events,output):
        if type(values) is not dict or type(events) not in (list,tuple):raise Refuse("invalid")
        if len(values)>LIMIT or len(events)>LIMIT:raise Refuse("capacity")
        if output is not None and not valid_id(output):raise Refuse("invalid")
        if any(not valid_id(i) for i in values):raise Refuse("invalid")
        store={i:self._source(v) for i,v in values.items()}
        last=None
        for step,event in enumerate(events):
            row={"step":step}
            self.trace.append(row)
            if not sequence(event,4):raise Refuse("invalid")
            dst,op,l,r=event
            if (not all(valid_id(i) for i in (dst,l,r)) or type(op) is not str or op not in OPS):
                raise Refuse("invalid")
            row.update(dst=dst,op=op,left=l,right=r)
            if dst in store:raise Refuse("conflict")
            if l not in store or r not in store:raise Refuse("unknown")
            a,x=store[l]
            b,y=store[r]
            self._counts["gates"]+=1
            status,kind,out=self._units.gate(OPS.index(op),x,y)
            if status:raise Refuse(REASONS[status])
            self._counts["issued"]+=1
            result=self._numbers.run(OPS[kind],a,b)
            if result is None:raise Refuse(self._numbers.last_status)
            store[dst]=(result,out)
            last=dst
            row.update(status="ok",unit=out)
            self._counts["nodes_ok"]+=1
        index=last if output is None else output
        if index not in store:raise Refuse("unknown")
        return store[index]

    def run(self,values,events,output=None):
        with self._lock:
            if self._units is None:raise RuntimeError("closed")
            self.trace=[]
            self._counts["graphs"]+=1
            try:
                if self._bound!=self._snapshot():raise Refuse("model_changed")
                answer=self._graph(values,events,output)
                if self._bound!=self._snapshot():raise Refuse("model_changed")
            except Refuse as exc:
                why=exc.args[0]
                self.last_status=why
                self._counts[why]+=1
                if self.trace and "status" not in self.trace[-1]:self.trace[-1]["status"]=why
                return None
            self.last_status="ok"
            self._counts["ok"]+=1
            return answer

    def apply(self,op,left,right):
        return self.run({0:left,1:right},[(2,op,0,1)])

    def stats(self):
        with self._lock:
            return {"graphs":self._counts["graphs"],"accepted":self._counts["ok"],
                "gates":self._counts["gates"],"issued":self._counts["issued"],
                "nodes_ok":self._counts["nodes_ok"],
                "failures":{k:self._counts[k] for k in REASONS[1:]+("unknown","conflict","capacity","zero","model_changed")},
                "number":self._numbers.stats()}
