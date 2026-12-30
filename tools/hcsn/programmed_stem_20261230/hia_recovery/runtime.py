"""Cold, immutable schedule reconstructible from raw text plus pinned direct weights."""
from package import HERE,TREE,Refused,need,sha,stamp
import journal


def integer(x,high):
    return type(x) is int and 0<=x<=high


class Plan:
    def __init__(self,modules,task,text,generation):
        engine,candidates,project = modules
        need(integer(generation,(1<<63)-1),'generation')
        n,h,pos = candidates(task,text)
        need(1<=n<=engine.LIMIT and len(pos)==n,'request')
        self.engine,self.project,self.text,self.positions = engine,project,text,pos
        self.tape = engine.prepare(n,h)
        self.hits = h
        self.n,self.m,self.total = n,len(h),len(self.tape)
        self.forward = n+len(h)
        layout = dict(length=n,positions=pos,rows=[
            [v.left,v.right,v.slot,v.weight,v.row] for v in h],
            schema='LE-u64[x,b,w,hit,tag,rev]',control=self.prefix(self.total))
        sources = {file:sha((HERE/file).read_bytes())
                   for file in ('package.py','runtime.py','journal.py','worker.py')}
        self.binding = dict(input=stamp([task,text]),plan=stamp(layout),total=self.total,
                            version=stamp(['clock-recovery.v1',TREE,sources,generation]))

    def prefix(self,tick):
        return sha(self.tape[:tick].astype('<u8',copy=False).tobytes())

    def ready(self,tick):
        if tick==0:
            return 0
        return self.n if tick>=self.forward else int(self.tape[tick-1,1])

    def validate(self,tick,state,reverse):
        # Structural checks supplement the trusted digest. They do not certify optimality.
        n,m,z = self.n,self.m,self.n+1
        need(integer(tick,self.total),'position')
        need(type(state) is list and len(state)==3*z+2 and
             all(integer(x,1<<24) for x in state),'register_words')
        need(type(reverse) is list and len(reverse)==max(0,tick-self.forward)
             and all(integer(x,m) for x in reverse),'pulse_words')
        d,a,idx = state[:z],state[z:2*z],state[2*z:3*z]
        need((d[0],a[0],idx[0])==(1,0,0),'origin')
        ready = self.ready(tick)
        for j in range(1,z):
            if j<=ready:
                need(1<=d[j]<=1+(8*1025-1)*j and a[j]<j and idx[j]<=m,'path_bound')
                if idx[j]:
                    row = self.hits[idx[j]-1]
                    need((row.left,row.right)==(a[j],j),'tag_link')
                else:
                    need(a[j]==j-1,'skip_link')
            else:
                need((d[j],a[j],idx[j])==(0,0,0),'future_cell')
        cursor = n
        for pulse in reverse:
            need(pulse==idx[cursor],'pulse_trace')
            cursor = a[cursor]
        need(state[-2:]==[cursor,reverse[-1] if reverse else 0],'cursor')
        need(tick<self.total or cursor==0,'incomplete')

    def output(self,reverse):
        ids = [i-1 for i in reversed(reverse) if i]
        return dict(ids=ids,spans=self.project(self.text,self.positions,[self.hits[i] for i in ids]))

    def response(self,head,reverse):
        result = dict(ticket=journal.token(head),binding=self.binding)
        if head['tick']==self.total:
            result.update(self.output(reverse))
        return result

    def create(self,home):
        head = journal.publish(home,self,None,0,self.engine.state0(self.n).tolist(),[])
        return self.response(head,[])

    def status(self,home):
        head,data = journal.fetch(home,self)
        return self.response(head,data['reverse'])

    def advance(self,home,ticket,claim,start,stop,budget=None,*,hook=lambda point:None,
                trace=False):
        need(type(ticket) is dict,'ticket')
        need(claim==self.binding['plan'],'wrong_plan')
        old,p = journal.fetch(home,self,ticket)
        need(integer(start,self.total) and start==old['tick'] and integer(stop,self.total)
             and start<stop,'interval')
        need(budget is None or integer(budget,(1<<64)-1),'budget')
        import numpy as np
        state = np.array(p['registers'],dtype=np.uint64)
        segment = self.tape[start:stop]
        backend = self.engine.Batch()
        job = (self.n,self.m,start,self.ready(start),segment,state)
        try:
            run, = backend._dispatch([job],collect=trace,budget=budget)
        except self.engine.DispatchError as exc:
            raise Refused('operator_rejected',status=exc.code,calls=list(exc.calls)) from None
        offset = max(0,self.forward-start)
        need(not run.pulses[:offset].any(),'premature_pulse')
        reverse = p['reverse']+run.pulses[offset:].tolist()
        new = journal.publish(home,self,old,stop,run.final.tolist(),reverse,hook)
        result = self.response(new,reverse)
        result.update(calls=[backend.gates,backend.masses])
        if trace:
            result.update(trace=run.trace.tolist(),pulses=run.pulses.tolist())
        return result
