"""Independent sender state and root. The channel transports only byte strings."""
import numpy as np

from ..model import check,sigmoid
from ..reduction.tree import readout
from ..reduction.range.decision.verifier import receive as full_reply
from ..reduction.range.decision.refine.budget.protocol import (
    ABSTAIN,packed,prefix,selected,status_frame,status_read)
from ..reduction.range.decision.refine.budget.floor.protocol import (
    affordable,control,guarantee,order,quote,read_count)
from .codec import accepted,allocation,rank,receive,refined,send


class Endpoint:
    """One snapshot for one batch. The application binds session and sequence."""
    def __init__(self,values,power,width):
        self.x,self.power,self.width = values,power,width
        self.n = len(values)
        self.phase = "initial"
        self.done = False
        self.offset = self.waves = 0

    def exchange(self,request):
        check(not self.done,"closed")
        if self.phase=="initial":
            check(request is None,"initial")
            raw = send(self.x,self.power,self.width)
            self.center,self.half = receive(raw,self.power,self.n,self.width)
            self.phase = "bitmap"
            return raw
        check(isinstance(request,bytes),"request")
        if self.phase=="bitmap":
            size = (self.n+7)//8
            self.active = order(request[:size],self.n,True)
            request = request[size:]
            if not len(self.active):
                check(not request,"extra")
                self.done = True
                return b""
            self.phase = "counts"
        count = read_count(request[:2],len(self.active)-self.offset)
        if count:
            check(self.waves<2 and len(request)==2,"wave")
            chosen = self.active[self.offset:self.offset+count]
            self.offset += count
            self.waves += 1
            return rank(self.x[chosen],self.center[chosen],self.half[chosen])
        check(self.waves>=1,"premature end")
        final = self.active[:self.offset][selected(request[2:],self.offset)]
        self.done = True
        return self.x[final].astype("<f8").tobytes()


def base_cost(n):
    check(type(n) is int and 0<n<=512,"batch")
    return 28*n+7*((n+7)//8)+(n+3)//4


def decide(local,power,p,cap,tight,exchange):
    """The root knows its own contribution only. No labels or remote values."""
    n = len(local)
    base = base_cost(n)
    check(type(cap) is int and cap>=0,"cap")
    if cap<base:
        return None,dict(accepted=False,debit=0)
    def communicate(request,size):
        frames = exchange(request)
        check(len(frames)==7 and all(type(f) is bytes and len(f)==size for f in frames),"reply")
        return frames
    width = allocation(p)
    centers,radii = [],[]
    total = local.copy()
    radius = np.zeros_like(total)
    for i,f in enumerate(communicate(None,4*n),1):
        y,h = receive(f,power[i],n,width)
        centers.append(y)
        radii.append(h)
        total += y
        radius += h
    uncertain,decision = accepted(total,radius,p,tight)
    status = np.where(uncertain,ABSTAIN,decision.astype(int))
    initial = int(uncertain.sum())
    floor = guarantee(base,cap,initial)
    start = affordable(base,cap,initial,1,floor)
    bitmap = packed(uncertain if start else np.zeros(n,bool))
    chosen = order(bitmap,n,True)
    requests = 7*len(bitmap)
    resolved = waves = m = 0
    if not start:
        communicate(bitmap,0)
    for wave in (1,2):
        need = max(0,floor-resolved)
        upper = affordable(base,cap,len(chosen),wave,need)
        if upper<=m:
            break
        check(quote(base,wave,upper,need)<=cap,"wave debit")
        cmd = control(upper-m)
        requests += 7*len(cmd)
        replies = communicate((bitmap if wave==1 else b"")+cmd,5*(upper-m))
        take = chosen[m:upper]
        subtotal = local[take].copy()
        half = np.zeros_like(subtotal)
        for i,frame in enumerate(replies):
            y,h = refined(frame,centers[i][take],radii[i][take])
            subtotal += y
            half += h
        pending,answer = accepted(subtotal,half,p,tight)
        status[take] = np.where(pending,ABSTAIN,answer.astype(int))
        resolved += int((~pending).sum())
        m,waves = upper,wave
    check(m>=floor and bool(waves)==bool(len(chosen)),"wave start")
    escrow = quote(base,waves,m,0)
    check(escrow+280*max(floor-resolved,0)<=cap,"guaranteed debit")
    active = chosen[:m]
    after = status[active]==ABSTAIN
    second = packed(prefix(after,(cap-escrow)//280))
    exact = active[selected(second,m)]
    check(escrow+280*len(exact)<=cap,"exact debit")
    if waves:
        end = control(0)+second
        requests += 7*len(end)
        replies = communicate(end,40*len(exact))
        if len(exact):
            result = local[exact].copy()
            for frame in replies:
                result += full_reply(frame,len(exact))
            status[exact] = (sigmoid(readout(result,p)[0])>.5).astype(int)
    wire = status_frame(status)
    cost = requests+28*n+35*m+280*len(exact)+len(wire)
    got = status_read(wire,n)
    tally = int(np.count_nonzero(got[uncertain]!=ABSTAIN))
    check(cost==quote(base,waves,m,len(exact))<=cap,"total")
    check(tally==resolved+len(exact)>=floor,"floor failure")
    return wire,dict(accepted=True,debit=cost,first=initial,refined=m,
                     remaining=int(after.sum()),exact=len(exact),requests=requests,status=len(wire),
                     abstain=int((got==ABSTAIN).sum()),floor=floor,secured=tally,waves=waves)


def run(values,power,p,cap,tight=True):
    width = allocation(p)
    remotes = [Endpoint(values[i],power[i],width) for i in range(1,8)]
    def exchange(request):
        return [e.exchange(request) for e in remotes]
    wire,log = decide(values[0],power,p,cap,tight,exchange)
    n = values.shape[1]
    if not log["accepted"]:
        return np.full(n,ABSTAIN),log
    check(all(e.done for e in remotes),"incomplete")
    return status_read(wire,n),log
