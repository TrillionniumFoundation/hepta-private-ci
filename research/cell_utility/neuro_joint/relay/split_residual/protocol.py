"""Prepaid two-wave high-bit responses, optional low bits, then exact answers."""
import numpy as np

from ..model import check,sigmoid
from ..gradient_bounds.codec import accepted,allocation,receive,send
from ..gradient_bounds.protocol import base_cost
from ..reduction.tree import readout
from ..reduction.range.decision.verifier import receive as full_reply
from ..reduction.range.decision.refine.budget.protocol import (
    ABSTAIN,packed,prefix,selected,status_frame,status_read)
from ..reduction.range.decision.refine.budget.floor.protocol import control,order,read_count
from .codec import high,low,packet,ranks


class Endpoint:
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
            self.phase = "high"
        if self.phase=="full":
            ix = self.active[:self.offset][selected(request,self.offset)]
            self.done = True
            return self.x[ix].astype("<f8").tobytes()
        count = read_count(request[:2],len(self.active)-self.offset)
        if count:
            check(self.waves<2 and len(request)==2,"wave")
            ix = self.active[self.offset:self.offset+count]
            self.offset += count
            self.waves += 1
            return packet(ranks(self.x[ix],self.center[ix],self.half[ix])>>5,3)
        check(self.waves>=1,"premature end")
        self.phase = "full"
        ix = self.active[:self.offset][selected(request[2:],self.offset)]
        return packet(ranks(self.x[ix],self.center[ix],self.half[ix])&31,5)


def quote(base,waves,m,l,k):
    return base+14*(waves+int(waves>0))+14*m+14*((m+7)//8)+28*l+280*k


def guarantee(base,cap,uncertain):
    m = min(uncertain,max(0,(cap-base-28)//294))
    while m and quote(base,1,m,0,m)>cap:
        m -= 1
    return m


def affordable(base,cap,uncertain,wave,need):
    m = min(uncertain,max(0,(cap-base-14*(wave+1)-280*need)//14))
    while m and quote(base,wave,m,0,need)>cap:
        m -= 1
    return m


def decide(local,power,p,cap,exchange):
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
    tops = np.empty((7,n,5),np.uint8)
    total = local.copy()
    radius = np.zeros_like(total)
    for i,f in enumerate(communicate(None,4*n),1):
        y,h = receive(f,power[i],n,width)
        centers.append(y)
        radii.append(h)
        total += y
        radius += h
    uncertain,decision = accepted(total,radius,p,True)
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
        check(quote(base,wave,upper,0,need)<=cap,"wave debit")
        cmd = control(upper-m)
        requests += 7*len(cmd)
        replies = communicate((bitmap if wave==1 else b"")+cmd,2*(upper-m))
        take = chosen[m:upper]
        subtotal = local[take].copy()
        half = np.zeros_like(subtotal)
        for i,frame in enumerate(replies):
            y,h,top = high(frame,centers[i][take],radii[i][take])
            tops[i,take] = top
            subtotal += y
            half += h
        pending,answer = accepted(subtotal,half,p,True)
        status[take] = np.where(pending,ABSTAIN,answer.astype(int))
        resolved += int((~pending).sum())
        m,waves = upper,wave
    check(m>=floor and bool(waves)==bool(len(chosen)),"wave start")
    active = chosen[:m]
    after_high = status[active]==ABSTAIN
    need = max(0,floor-resolved)
    escrow = quote(base,waves,m,0,need)
    check(escrow<=cap,"guarantee")
    ask = packed(prefix(after_high,(cap-escrow)//28))
    take = active[selected(ask,m)]
    l = len(take)
    check(quote(base,waves,m,l,need)<=cap,"low debit")
    if waves:
        cmd = control(0)+ask
        requests += 7*len(cmd)
        replies = communicate(cmd,4*l)
        if l:
            subtotal = local[take].copy()
            half = np.zeros_like(subtotal)
            for i,frame in enumerate(replies):
                y,h = low(frame,centers[i][take],radii[i][take],tops[i,take])
                subtotal += y
                half += h
            pending,answer = accepted(subtotal,half,p,True)
            status[take] = np.where(pending,ABSTAIN,answer.astype(int))
            resolved += int((~pending).sum())
    escrow = quote(base,waves,m,l,0)
    check(escrow+280*max(floor-resolved,0)<=cap,"guaranteed debit")
    after = status[active]==ABSTAIN
    second = packed(prefix(after,(cap-escrow)//280))
    exact = active[selected(second,m)]
    check(escrow+280*len(exact)<=cap,"exact debit")
    if waves:
        requests += 7*len(second)
        replies = communicate(second,40*len(exact))
        if len(exact):
            result = local[exact].copy()
            for frame in replies:
                result += full_reply(frame,len(exact))
            status[exact] = (sigmoid(readout(result,p)[0])>.5).astype(int)
    wire = status_frame(status)
    cost = requests+28*n+14*m+28*l+280*len(exact)+len(wire)
    got = status_read(wire,n)
    tally = int(np.count_nonzero(got[uncertain]!=ABSTAIN))
    check(cost==quote(base,waves,m,l,len(exact))<=cap,"total")
    check(tally==resolved+len(exact)>=floor,"floor failure")
    return wire,dict(accepted=True,debit=cost,first=initial,refined=m,low=l,
                     after_high=int(after_high.sum()),remaining=int(after.sum()),
                     exact=len(exact),requests=requests,status=len(wire),
                     abstain=int((got==ABSTAIN).sum()),floor=floor,secured=tally,waves=waves)


def run(values,power,p,cap):
    width = allocation(p)
    remotes = [Endpoint(values[i],power[i],width) for i in range(1,8)]
    def exchange(request):
        return [e.exchange(request) for e in remotes]
    wire,log = decide(values[0],power,p,cap,exchange)
    n = values.shape[1]
    if not log["accepted"]:
        return np.full(n,ABSTAIN),log
    check(all(e.done for e in remotes),"incomplete")
    return status_read(wire,n),log
