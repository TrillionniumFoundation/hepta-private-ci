"""Read-only, call-local differential observation of the stock HIA evaluator on CPython 3.12."""
from collections import Counter
from contextlib import contextmanager
import sys


class Lockstep:
    def __init__(self,v,src,n):
        self.v=v
        self.need=v.s.need
        self.source=src
        self.sink=bytearray([165])*n
        self.block='entry'
        self.args=[src,self.sink]
        self.steps=self.rounds=self.stores=0
        self.cursor=0
        self.max_left={}
        self.store_ticks=[]
        self.lines=Counter()
        self.edges=Counter()
        self.status,self.correct,self.terms=v.e.specification(src,n)
        self.bound={}

    def equals(self,word,model):
        if isinstance(model,(bytes,bytearray)):
            mutable=type(model) is bytearray
            rt=self.v.rt
            self.need(type(word) is rt._View and word.mutable is mutable and word.active,'view')
            root=word.parent
            self.need(type(root) is rt._Owner and root.active and root.data==model,'live root content')
            self.need(self.bound.setdefault(mutable,root) is root,'owner substitution')
            if len(self.bound)==2:
                self.need(self.bound[False] is not self.bound[True] and
                          self.bound[False].data is not self.bound[True].data,'owner alias')
        else:
            self.need(type(word) is type(model) and word==model,'scalar result')

    def callback(self,code,offset,retval):
        frame=sys._getframe(1)
        local=frame.f_locals
        if local['depth']==0:
            return
        self.need(local['depth']==1 and code is frame.f_code and retval is None,'call context')
        p=self.v.p
        key=self.block
        row=p.code[key][self.cursor]
        env=local['env']
        if self.cursor==0:
            self.env=dict(zip(p.args[key],self.args,strict=True))
            if key=='entry':
                # Check both buffers on return from the first length instruction.
                for name,value in self.env.items():
                    self.equals(env[name],value)
                self.need(len(self.bound)==2,'both owners')
            for name,value in self.env.items():
                if not isinstance(value,(bytes,bytearray)):
                    self.equals(env[name],value)
            if key=='divide':
                k=self.args[1]
                N,W=self.terms
                self.need(k==130-self.rounds and self.v.e.number(self.args[2:7])==N and
                          self.v.e.number(self.args[7:10])==W,'loop operands')
                self.need((self.v.e.number(self.args[10:13]),self.v.e.number(self.args[13:]))==
                          divmod(N>>k,W),'loop prefix')
                self.rounds+=1
        # At the post-store hook the sink already changed in the VM.
        writing=row.op=='buffer.store.u64.be'
        self.need(local['ins']==self.v.copy['functions'][0]['blocks'][self.v.order[key]]['ops'][self.cursor],
                  'operation identity')
        for actual,name in zip(local['args'],row.args,strict=True):
            if not (writing and name==row.args[0]):
                self.equals(actual,self.env[name])
        self.v.e.apply(row,self.env)
        if writing:
            self.equals(local['args'][0],self.sink)
            self.stores+=1
            self.store_ticks.append(local['self'].steps)
            self.need(not local['result'],'empty store result')
        else:
            value=self.env[row.dest]
            self.equals(env[row.dest],value)
            self.equals(local['result'][0],value)
            if row.op=='int.shl.checked':
                self.max_left[row.dest]=max(self.max_left.get(row.dest,0),value.bit_length())
        self.lines[row.line]+=1
        self.steps+=1
        self.cursor+=1
        if self.cursor==len(p.code[key]):
            self.need(self.env.keys()==env.keys(),'SSA environment')
            for name,value in self.env.items():
                self.equals(env[name],value)
            cond,targets=p.edges[key]
            dest,names=targets[0 if cond is None or self.env[cond] else 1]
            self.args=[self.env[k] for k in names]
            self.edges[key+'->'+(dest or 'ret')]+=1
            self.lines[p.control[key][0]]+=1
            if key=='divide' and dest=='roundout':
                N,W=self.terms
                self.need((self.v.e.number(self.args[1:4]),self.v.e.number(self.args[4:]))==divmod(N,W),
                          'last prefix')
            self.block=dest
            self.cursor=0

    def finish(self):
        spec=self.v.ticks[str(self.status)]
        self.need(self.block is None and self.args==[self.status] and self.steps==spec['operations'] and
                  sum(self.edges.values())==spec['blocks'],'path')
        self.need((self.rounds,self.stores)==((0,0) if self.status else (130,3)),'loop and store counts')
        self.need(self.sink==(self.correct if self.correct is not None else bytes([165])*len(self.sink)),
                  'final model sink')

    @contextmanager
    def monitor(self):
        mon=sys.monitoring
        ident=next(k for k in (3,4) if mon.get_tool(k) is None)
        code=self.v.rt._Machine.operation.__code__
        mon.use_tool_id(ident,'HIA isolated return observer')
        event=mon.events.PY_RETURN
        try:
            mon.register_callback(ident,event,self.callback)
            mon.set_local_events(ident,code,event)
            yield self
        finally:
            mon.set_local_events(ident,code,0)
            mon.register_callback(ident,event,None)
            mon.free_tool_id(ident)
