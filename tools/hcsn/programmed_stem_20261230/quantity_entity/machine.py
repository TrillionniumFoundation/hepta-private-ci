"""A sparse, request-local entity ledger. Host extracts participants. HIA executes all quantities."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
R=D.parent/"quantity_roles"
sys.path[:0]=[str(D),str(R)]
from role_logic import (RoleBind,Bank,Read,LinearCell,from_layers,image,goal_slot,storage_event,
                        memory_index,question,need,Stop,KEEP,ASSIGN,UP)
from entity_field import *
from surface import (Outside,found,asks,device_event,owner_event,symbolic,machines,Ref)

class Slot:
    def __init__(self,name):
        self.name=name
        self.count=None
        self.mask=0
        self.storage=[None,None,None]
        self.pending=[]

class Ledger(RoleBind):
    def __init__(self,f,bank,entities):
        super().__init__(f,bank)
        self.entities=entities
        self.slots={}
        self.focus=None
        self.words=[]
        self.bindings=[]
        self.noun=""
    def command(self,address):
        w=self.entities.lookup(address)
        self.words.append((address,w))
        need(w,"unbound_reference" if address>=2048 else "unbound_event")
        return w
    def resolve(self,ref,create):
        candidates=list(self.slots.values())
        if ref.kind==NAME:candidates=[s for s in candidates if s.name==ref.name]
        clean=ref.kind!=NONE and (ref.kind!=NAME or bool(ref.name))
        i=selection(ref.kind,len(candidates),clean,create,self.focus is not None,
                    0<ref.rank<=len(candidates))
        mode=self.command(i)
        if mode==NEW:
            need(len(self.slots)<12,"entity_limit")
            obj=Slot(ref.name)
            self.slots[ref.name]=obj
        elif mode in (FIRST,SELECT):obj=candidates[0]
        elif mode==LAST:obj=candidates[-1]
        elif mode==FOCUS:obj=self.focus
        elif mode==POSITION:obj=candidates[ref.rank-1]
        elif mode==ALL:return candidates
        else:raise Stop("reference_code")
        if self.entities.mode=="flat":obj=next(iter(self.slots.values()))
        self.bindings.append(list(self.slots).index(obj.name))
        return obj
    def change(self,v,x,increasing):
        result=self.g.move(v,x,1 if increasing else -1)
        if not increasing:self.guard(result)
        return result
    def earlier(self,s,base,free=False):
        # A measured endpoint grounds the unresolved prefix, including intermediate guards.
        current=base
        for positive,x in reversed(s.pending):
            current=self.change(current,x,positive==free)
        s.pending.clear()
    def quantity(self,s,op,x):
        if op==VISIT:return
        if op in (OBS,REFERENCE):
            if s.count is None:
                s.count=x if op==OBS else self.guard(self.g.new("N"))
                self.earlier(s,s.count)
            elif op==OBS:self.g.equal(s.count,x)
        else:
            need(op in (INC,DEC),"count_opcode")
            if s.count is None:s.pending.append((op==INC,x))
            else:s.count=self.change(s.count,x,op==INC)
    def space(self,s,op,x):
        if op==VISIT:
            if x is not None and s.storage[2]:self.guard(self.g.move(s.storage[2],x,-1))
            return
        if op in (4,5) and not s.mask:
            s.pending.append((op==4,x))
            return
        if op==1 and s.pending:raise Stop("unmeasured_capacity_prefix")
        word=self.fetch(memory_index(s.mask,op,0,True))
        for j in range(3):
            cmd=(word>>(3+j*2))&3
            v=s.storage[j]
            if cmd==ASSIGN:
                if v:self.g.equal(v,x)
                else:s.storage[j]=x
            elif cmd!=KEEP:
                need(v,"empty_slot")
                s.storage[j]=self.change(v,x,cmd==UP)
        if word&(1<<9):
            for j in range(3):
                if s.storage[j] is None:s.storage[j]=self.guard(self.g.new("B"))
            self.g.steps+=1
        s.mask=word&7
        if s.mask==7:self.g.bind(12,s.storage[1],s.storage[2],s.storage[0])
        if s.pending:self.earlier(s,x,op==2)
    def dispatch(self,e,item):
        a=self.resolve(e.left,True)
        b=self.resolve(e.right,True) if e.right else None
        coherent=not self.noun or not e.noun or self.noun==e.noun
        self.noun=self.noun or e.noun
        command=self.command(address(e.op,self.device,True,b is not None,a is b,
                      item.x.a==("B" if self.device else "N"),e.certain,coherent))
        update=self.space if self.device else self.quantity
        update(a,command&15,item.x)
        if b:update(b,(command>>4)&15,item.x)
        rel=command>>8
        if rel:
            need(b,"pair")
            if rel==12:self.g.bind(rel,a.count,b.count,item.x)
            else:self.g.bind(rel,b.count,item.x,a.count)
            self.g.steps+=1
        self.focus=a
    def read(self,query):
        total=self.has("TOTAL",query) or found(r"\beveryone\b|所有|各自合计",query)
        ref=asks(query,self.slots,self.device,total)
        pick=self.resolve(ref,False)
        if not isinstance(pick,list):pick=[pick]
        goal=goal_slot(query) if self.device else 0
        if self.device:need(goal,"storage_goal")
        elif ref.kind==ORDINAL and self.goal and self.goal[0]=="T" and "second" in query:self.goal=("N","1")
        value=None
        for s in pick:
            cmd=self.command(address(READ,self.device,True,False,False,True,True,True))
            need(cmd==VISIT,"read")
            part=s.storage[goal-1] if self.device else s.count
            need(part is not None and not s.pending,"unmeasured_entity")
            value=part if value is None else self.g.move(value,part)
        return value
    def plan(self,z):
        if self.entities.mode=="previous" or self.check:return super().plan(z)
        query=question(self.q)
        self.device=all(v.x.a=="B" for v in z)
        if not self.device and not all(v.x.a=="N" for v in z):return super().plan(z)
        if self.device and not machines(self.s):return super().plan(z)
        try:
            events=[device_event(v.t,storage_event) if self.device else owner_event(v.t) for v in z]
        except Outside:
            if self.device:raise Stop("unparsed_device")
            return super().plan(z)
        if not self.device and not any(e.op in (GIVE,GET,TOTAL) for e in events):
            # Do not read a statement of shared total as a fact about the last speaker.
            if self.has("TOTAL",z[0].t.before+" "+z[0].t.right):return super().plan(z)
            if not any(e.op==FACT for e in events):return super().plan(z)
            if not any(e.left.kind==NAME for e in events):return super().plan(z)
        self.channel="entity_storage" if self.device else "entity_owner"
        self.path=self.channel
        for e,item in zip(events,z):self.dispatch(e,item)
        return self.read(query)
