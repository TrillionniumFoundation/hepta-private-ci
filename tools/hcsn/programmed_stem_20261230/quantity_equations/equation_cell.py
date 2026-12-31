"""Typed equation closure over frozen relation words plus a native HIA quantity cell."""
from collections import Counter,defaultdict
from pathlib import Path
import threading
import sys
D=Path(__file__).resolve().parent
Q=D.parent/"quantity_hia"
sys.path[:0]=[str(D),str(Q)]
from equation_fields import Field,NAMES,OPS,from_tape,from_layers,sha
if sha((Q/"quantity_cell.py").read_bytes())!="15975cba763a7f72978cbf9b62128c8eba0db56d8b7e872117356b8a28254c0a":
    raise ValueError("wrong quantity API")
from quantity_cell import QuantityCell,valid_id,sequence,REASONS
for name,folder in (("quantity_cell",Q),("equation_fields",D)):
    if Path(sys.modules[name].__file__).resolve().parent!=folder:raise ValueError("wrong module")

LIMIT=256
STATES=("waiting","produce","check","conflict","unit_mismatch","undefined")

class Decline(Exception):pass

def dimension(u):
    if not sequence(u,6) or any(type(k) is not int or not -8<=k<=8 for k in u):
        raise Decline("invalid")
    return tuple(u)


class EquationCell:
    """One solver, private HIA buffers. Returns a value only after every fact passes."""
    def __init__(self,deps,controller=None,units=None,checkpoint=None,base=None):
        self._field=Field(controller,units)
        self._q=QuantityCell(deps,checkpoint,base)
        self.identity={**self._field.identity,**self._q.identity}
        self._lock=threading.RLock()
        self._calls=Counter()
        self._failures=Counter()
        self.last_status=None
        self.dimensions={}
        self.trace=[]

    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def close(self):
        with self._lock:
            if self._q is not None:
                self._q.close()
                self._q=None

    def _read(self,index,step,phase,rel,ids,table):
        known=sum(1<<i for i,name in enumerate(ids) if name in table)
        units=[table[name] if phase=="unit" else table[name][1] for name in ids if name in table]
        same=int(len(set(units))<=1)
        zero=0 if phase=="unit" else sum(1<<i for i,name in enumerate(ids)
                                           if name in table and table[name][0]=="0")
        key=rel|(known<<4)|(same<<7)|(zero<<8)
        status,op,i,j,k=self._field.control(key)
        row=dict(phase=phase,round=step,index=index,key=key,status=STATES[status])
        if status in (1,2):row.update(op=OPS[op],inputs=(ids[i],ids[j]),target=ids[k])
        self.trace.append(row)
        self._calls[phase+"_words"]+=1
        return key,status,op,i,j,k

    def _conflict(self,phase,step,index,key):
        collision=key|2048
        status=self._field.control(collision)[0]
        self._calls[phase+"_words"]+=1
        self.trace.append(dict(phase=phase,round=step,index=index,key=collision,status=STATES[status]))
        if status!=3:raise Decline("controller")
        raise Decline("unit_mismatch" if phase=="unit" else "conflict")

    def _apply(self,phase,op,left,right):
        x,y=(left,right) if phase=="unit" else (left[1],right[1])
        projected=self._field.unit(op,x,y)
        self._calls["unit_reads"]+=1
        # Confirm the joint table's dimension decision independently in the F32-derived v9 gate.
        if phase=="unit":
            if self._q._units.gate(op,x,y)!=projected:raise Decline("unit_readback")
            if projected[0]:raise Decline(REASONS[projected[0]])
            return projected[2]
        self._calls["quantities"]+=1
        result=self._q.apply(OPS[op],left,right)
        if projected[0]:
            if result is not None or self._q.last_status!=REASONS[projected[0]]:raise Decline("unit_readback")
            raise Decline(self._q.last_status)
        if result is None:raise Decline(self._q.last_status)
        if result[1]!=projected[2]:raise Decline("unit_readback")
        return result

    def _pass(self,phase,table,facts,adj,dims):
        # One immutable frame per round. Competing proposals must agree before any commits.
        active=set(range(len(facts)))
        pending={}
        step=0
        while active:
            batch=defaultdict(list)
            for index in sorted(active):
                rel,*ids=facts[index]
                key,status,op,i,j,k=self._read(index,step,phase,rel,ids,table)
                if status in (0,5):
                    pending[index]=status
                    continue
                if status not in (1,2):raise Decline(STATES[status])
                value=self._apply(phase,op,table[ids[i]],table[ids[j]])
                node=ids[k]
                if status==2:
                    if value!=table[node]:self._conflict(phase,step,index,key)
                    pending.pop(index,None)
                    self._calls[phase+"_checked"]+=1
                else:
                    if phase=="number" and node in dims and value[1]!=dims[node]:
                        self._conflict("unit",step,index,key)
                    pending[index]=status
                    batch[node].append((value,index,key))
            active=set()
            for node,rows in sorted(batch.items()):
                value=rows[0][0]
                for candidate,index,key in rows[1:]:
                    if value!=candidate:self._conflict(phase,step,index,key)
                    self._calls[phase+"_extra_paths"]+=1
                table[node]=value
                self._calls[phase+"_inferred"]+=1
                active.update(adj[node])
            step+=1
        # Unit propagation may be incomplete. The numeric pass must close every constraint.
        if phase=="number" and pending:
            raise Decline("undefined" if 5 in pending.values() else "unresolved")

    def _solve(self,values,facts,output,dimensions):
        if dimensions is None:dimensions={}
        if (type(values) is not dict or type(dimensions) is not dict or type(facts) not in (list,tuple)
                or not valid_id(output)):raise Decline("invalid")
        if max(len(values),len(facts),len(dimensions))>LIMIT:raise Decline("capacity")
        if any(not valid_id(i) for i in (*values,*dimensions)):raise Decline("invalid")
        graph=[]
        adj=defaultdict(set)
        for index,f in enumerate(facts):
            if (not sequence(f,4) or type(f[0]) is not int or not 0<=f[0]<len(NAMES)
                    or not all(valid_id(i) for i in f[1:])):raise Decline("invalid")
            graph.append(tuple(f))
            for name in f[1:]:adj[name].add(index)
        variables=set(values)|set(adj)|set(dimensions)
        if len(variables)>LIMIT:raise Decline("capacity")
        if output not in variables:raise Decline("unknown")
        units={name:dimension(u) for name,u in dimensions.items()}
        table={}
        for name,entry in values.items():
            v=self._q.run({0:entry},[],output=0)
            if v is None:raise Decline(self._q.last_status)
            if units.setdefault(name,v[1])!=v[1]:raise Decline("unit_mismatch")
            table[name]=v
        if self._q._bound!=self._q._snapshot():raise Decline("model_changed")
        self._pass("unit",units,graph,adj,None)
        self._pass("number",table,graph,adj,units)
        if output not in table:raise Decline("unresolved")
        if self._q._bound!=self._q._snapshot():raise Decline("model_changed")
        self.dimensions=dict(units)
        return table[output]

    def solve(self,values,facts,output,dimensions=None):
        with self._lock:
            if self._q is None:raise RuntimeError("closed")
            self._calls["solves"]+=1
            self.trace=[]
            self.dimensions={}
            try:
                answer=self._solve(values,facts,output,dimensions)
            except Decline as exc:
                self.last_status=exc.args[0]
                self._failures[self.last_status]+=1
                return None
            self._calls["accepted"]+=1
            self.last_status="ok"
            return answer

    def stats(self):
        with self._lock:
            return {"calls":dict(self._calls),"failures":dict(self._failures),
                    "quantity":None if self._q is None else self._q.stats()}
