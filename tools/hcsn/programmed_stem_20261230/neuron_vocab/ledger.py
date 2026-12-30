"""Local, versioned, exact-address edits. No deployment capability."""
from bridge import *

def sha_table(t):return sha(C.snapshot(t))
class Journal:
    def __init__(self,t):
        self.model=t.copy()
        self.generation=1
        self.stack=[]
        self.history=[]
    def write(self,changes):
        delta={k:y for k,y in changes.items() if self.model.get(k)!=y}
        need(delta and all(1<=a<=N and r in REL and ys and tuple(sorted(set(ys)))==ys
             and all(type(y) is int and 1<=y<=N for y in ys) for (a,r),ys in delta.items()))
        before=sha_table(self.model)
        inverse={k:self.model.get(k) for k in delta}
        new={**self.model,**delta}
        after=sha_table(new)
        ticket=object()
        self.history.append(['write',self.generation+1,before,after,sha_table(delta),len(delta)])
        self.stack.append((ticket,before,after,inverse))
        self.model=new
        self.generation+=1
        return ticket
    def undo(self,ticket):
        need(self.stack and self.stack[-1][0] is ticket)
        _,before,after,inverse=self.stack[-1]
        need(sha_table(self.model)==after)
        new=self.model.copy()
        for k,v in inverse.items():
            if v is None:del new[k]
            else:new[k]=v
        need(sha_table(new)==before)
        self.history.append(['undo',self.generation+1,after,before,'',len(inverse)])
        self.stack.pop()
        self.model=new
        self.generation+=1
    def deny(self,ticket):
        current=self.generation,sha_table(self.model),len(self.stack),len(self.history)
        try:self.undo(ticket)
        except ValueError:
            need(current==(self.generation,sha_table(self.model),len(self.stack),len(self.history)))
            return
        raise ValueError('inadmissible ticket accepted')

def branch(t,u):
    existing=[k for k,v in u.items() if k in t and len(t[k])==len(v)==1 and t[k]!=v]
    # Structural stress, independent of prompt text, reference targets and QA outcomes.
    fan=Counter(v[0] for v in t.values() if len(v)==1)
    pivot=min(existing,key=lambda k:(-fan[k[0]],k))
    a=Journal(t)
    one=a.write({pivot:u[pivot]})
    first=a.model
    two=a.write({k:v for k,v in u.items() if k!=pivot})
    full=a.model
    need(full=={**t,**u} and len(a.stack)==2)
    other=Journal(t)
    foreign=other.write({pivot:u[pivot]})
    a.deny(one)
    a.deny(foreign)
    a.undo(two)
    a.deny(two)
    a.deny(foreign)
    back=a.model
    need(back==first)
    a.undo(one)
    a.deny(one)
    a.deny(two)
    need(a.model==t and not a.stack and a.generation==5)
    # Byte drift check on a separate sandbox branch only.
    other.model[pivot]=t[pivot]
    other.deny(foreign)
    states=[t,first,full,back,a.model,u]
    meta={'pick':list(pivot),'incoming':fan[pivot[0]],'history':a.history,'ticket_denials':7,
          'unchanged_requests':sum(t.get(k)==v for k,v in u.items()),
          'inserts':sum(k not in t for k in u),'overwritten':sum(k in t and t[k]!=v for k,v in u.items()),
          'rows':[len(z) for z in states],'multi':[sum(len(v)>1 for v in z.values()) for z in states]}
    return states,pivot,meta

def addresses(t,pivot):
    # Every successful simple path touching the selected row, plus the attempted hop if cyclic.
    arcs=defaultdict(list)
    for (a,r),v in t.items():
        if len(v)==1:arcs[a].append((r,v[0]))
    def visit(prev,rs,seen):
        if len(rs)>=4:return
        a=prev[-1]
        for r,b in arcs.get(a,()):
            touched=seen or (a,r)==pivot
            if touched and (b not in prev or (a,r)==pivot):yield C.query(prev[0],*rs,r)
            if b not in prev:yield from visit((*prev,b),(*rs,r),touched)
    return {q for a in arcs for q in visit((a,),(),False)}
def stress(t,one,pivot):
    addr=sorted(addresses(t,pivot)|addresses(one,pivot))
    a,r=pivot
    direct=C.query(a,r)
    need(direct in addr)
    incoming=sorted(C.query(v,k,r) for (v,k),ys in t.items() if ys==(a,) and v!=a)
    neg=[C.query(0,r),C.query(N+1,r),C.query(a,2047),(a,0,0,0,0,0),(a,1,r,17,0,0),
        C.query(*min(k for k,v in t.items() if len(v)>1))]
    pos=list(dict.fromkeys([direct,*incoming,*addr]))[:18]
    return addr,pos+neg+[NULL]*(18-len(pos)),len(pos)
