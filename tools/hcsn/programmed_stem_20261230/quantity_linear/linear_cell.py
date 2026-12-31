"""Bounded dimensioned linear fallback. All numeric row operations use the HIA quantity kernel."""
from collections import Counter,defaultdict
from pathlib import Path
from hashlib import sha256
import sys,threading

D=Path(__file__).resolve().parent
G=D.parent/"quantity_equations"
for path,digest in (
    ("equation_cell.py","eecfcacb8972159091163a59ac1152cf6b52603b8af0b81ed0fd8210d51119cd"),
    ("equation_fields.py","ef63bab618922dd60bfa5ff7bfa80e1049819293bbfffe10bbbfd99d9b1e9ac4")):
    if sha256((G/path).read_bytes()).hexdigest()!=digest:raise ValueError("different solver")
sys.path.insert(0,str(G))
from equation_cell import EquationCell,Decline,NAMES,OPS,from_layers,from_tape
if Path(sys.modules["equation_cell"].__file__).resolve().parent!=G:raise ValueError("wrong solver")

LIMIT_VARS=12
LIMIT_ROWS=32
LIMIT_OPS=4096
Z=(0,)*6
ONE=("1",Z)

def blank(d):return ("0",d)

class LinearCell:
    """Try the frozen solver first. Never return a candidate that lacks a full original-graph replay."""
    def __init__(self,deps,controller=None,units=None,checkpoint=None,base=None):
        self._eq=EquationCell(deps,controller,units,checkpoint,base)
        self.identity=dict(self._eq.identity)
        self._lock=threading.RLock()
        self._counts=Counter()
        self._failures=Counter()
        self.last_status=self.path=self.rank=None
        self.dimensions={}
        self.trace=[]
        self.ops=0

    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def close(self):
        with self._lock:
            if self._eq is not None:
                self._eq.close()
                self._eq=None

    def _op(self,op,x,y):
        if self.ops>=LIMIT_OPS:raise Decline("linear_budget")
        self.ops+=1
        self._counts["row_operations"]+=1
        return self._eq._apply("number",OPS.index(op),x,y)

    def _kind(self,relation):
        # The fully-known nonzero equal-dimension word specifies the forward operator.
        state,kind,i,j,k=self._eq._field.control(relation|240)
        if (state,i,j,k)!=(2,0,1,2):raise Decline("controller")
        return kind

    def _known(self,values,graph,dimensions):
        # Reuse the exact existing propagation code, retaining its deductions only for this solve.
        q=self._eq._q
        known={}
        dims={k:tuple(u) for k,u in (dimensions or {}).items()}
        for k,entry in values.items():
            t=q.run({0:entry},[],output=0)
            if t is None:raise Decline(q.last_status)
            known[k]=t
            if dims.setdefault(k,t[1])!=t[1]:raise Decline("unit_mismatch")
        adj=defaultdict(set)
        for i,(_,x,y,z) in enumerate(graph):
            for v in (x,y,z):adj[v].add(i)
        eq=self._eq
        kinds=[self._kind(r) for r,*_ in graph]
        while True:
            before=len(dims)
            # A single known additive dimension fixes both others, including repeated positions.
            for kind,(_,x,y,z) in zip(kinds,graph):
                if kind>1:continue
                seen={dims[k] for k in (x,y,z) if k in dims}
                if len(seen)>1:raise Decline("unit_mismatch")
                if seen and any(k not in dims for k in (x,y,z)):
                    a=seen.pop()
                    d=eq._apply("unit",kind,a,a)
                    for k in (x,y,z):dims[k]=d
            eq._pass("unit",dims,graph,adj,None)
            if before==len(dims):break
        try:eq._pass("number",known,graph,adj,dims)
        except Decline as exc:
            if exc.args[0] not in ("undefined","unresolved"):raise
        return known,dims,kinds

    def _rows(self,graph,kinds,known,dims):
        result=[]
        for kind,(_,x,y,z) in zip(kinds,graph):
            # Rewrite a quotient x/y=z as y*z=x. The guard y != 0 is independently replayed.
            if kind==3:
                if y in known and known[y][0]=="0":raise Decline("undefined")
                x,y,z=y,z,x
            if kind<=1:
                terms=((x,ONE,1),(y,ONE,1 if kind==0 else -1),(z,ONE,-1))
            else:
                if x in known:terms=((y,known[x],1),(z,ONE,-1))
                elif y in known:terms=((x,known[y],1),(z,ONE,-1))
                else:raise Decline("nonlinear")
            if not all(v in dims for v in (x,y,z)):raise Decline("unit_unknown")
            row={}
            rhs=blank(dims[z])
            for v,c,sign in terms:
                if v in known:
                    term=self._op("mul",c,known[v])
                    rhs=self._op("sub" if sign>0 else "add",rhs,term)
                else:
                    old=row.get(v,blank(c[1]))
                    coef=self._op("add" if sign>0 else "sub",old,c)
                    if coef[0]=="0":row.pop(v,None)
                    else:row[v]=coef
            result.append([row,rhs])
        return result

    def _eliminate(self,rows,variables,dims):
        pivots=[]
        self.rank=0
        for v in variables:
            p=next((i for i in range(self.rank,len(rows)) if v in rows[i][0]),None)
            if p is None:continue
            rows[p],rows[self.rank]=rows[self.rank],rows[p]
            pivot,b=rows[self.rank]
            pivots.append(v)
            self.trace.append(dict(phase="pivot",column=v,row=self.rank,swap=p))
            self.rank+=1
            for i in range(self.rank,len(rows)):
                row,rhs=rows[i]
                if v not in row:continue
                scale=self._op("div",row[v],pivot[v])
                for k,coef in sorted(pivot.items()):
                    amount=self._op("mul",scale,coef)
                    new=self._op("sub",row.get(k,blank(amount[1])),amount)
                    if new[0]=="0":row.pop(k,None)
                    else:row[k]=new
                if v in row:raise Decline("elimination")
                rows[i][1]=self._op("sub",rhs,self._op("mul",scale,b))
        if any(not row and rhs[0]!="0" for row,rhs in rows):raise Decline("inconsistent")
        if self.rank!=len(variables):raise Decline("rank_deficient")
        solved={}
        for i in reversed(range(self.rank)):
            row,rhs=rows[i]
            v=pivots[i]
            for k,c in sorted(row.items()):
                if k!=v:
                    if k not in solved:raise Decline("elimination")
                    rhs=self._op("sub",rhs,self._op("mul",c,solved[k]))
            t=self._op("div",rhs,row[v])
            if t[1]!=dims[v]:raise Decline("unit_mismatch")
            solved[v]=t
        return solved

    def _verify(self,values,graph,output,dims):
        eq=self._eq
        self._counts["final_checks"]+=1
        answer=eq.solve(values,graph,output,dims)
        proofs=[r["index"] for r in eq.trace if r["phase"]=="number" and r["status"]=="check"]
        self.trace.append(dict(phase="verify",status=eq.last_status,checked=len(proofs)))
        if answer is None:raise Decline(eq.last_status)
        if sorted(proofs)!=list(range(len(graph))) or answer!=values[output]:raise Decline("verification")
        return answer

    def _run(self,values,facts,output,dimensions):
        eq=self._eq
        initial=eq.solve(values,facts,output,dimensions)
        self.trace.append(dict(phase="direct",status=eq.last_status))
        if initial is not None:return initial
        if eq.last_status not in ("unresolved","undefined"):raise Decline(eq.last_status)
        self.path="linear"
        self._counts["attempts"]+=1
        graph=sorted(tuple(f) for f in facts)
        names=set(v for f in graph for v in f[1:])
        if len(graph)>LIMIT_ROWS or len(names-values.keys())>LIMIT_VARS:raise Decline("linear_budget")
        if output not in names and output not in values:raise Decline("unresolved")
        if eq._q._bound!=eq._q._snapshot():raise Decline("model_changed")
        known,dims,kinds=self._known(values,graph,dimensions)
        variables=sorted(names-known.keys())
        self.trace.append(dict(phase="matrix",rows=len(graph),columns=len(variables)))
        rows=self._rows(graph,kinds,known,dims)
        solved=self._eliminate(rows,variables,dims)
        if eq._q._bound!=eq._q._snapshot():raise Decline("model_changed")
        return self._verify({**known,**solved},facts,output,dims)

    def solve(self,values,facts,output,dimensions=None):
        with self._lock:
            if self._eq is None:raise RuntimeError("closed")
            self._counts["solves"]+=1
            self.path="direct"
            self.trace=[]
            self.rank=None
            self.ops=0
            self.dimensions={}
            try:
                out=self._run(values,facts,output,dimensions)
            except Decline as exc:
                self.last_status=exc.args[0]
                self._failures[self.last_status]+=1
                return None
            self.dimensions=dict(self._eq.dimensions)
            self.last_status="ok"
            self._counts[self.path+"_accepted"]+=1
            return out

    def stats(self):
        with self._lock:
            return dict(calls=dict(self._counts),failures=dict(self._failures),
                        equation=self._eq.stats() if self._eq is not None else None)
