"""Authorize a minimum number of exact answers before spending on more residuals."""
import numpy as np

from .......model import check,sigmoid
from ......tree import readout
from ....verifier import receive
from ...codec import decode,encode,first
from ..protocol import ABSTAIN,accepted,packed,prefix,reserve,selected,status_frame,status_read


REVERSE = np.array([int(f"{i:09b}"[::-1],2) for i in range(512)])


def order(request,n,spread):
    ix = np.flatnonzero(selected(request,n))
    return ix[np.argsort(REVERSE[ix])] if spread else ix


def control(count):
    check(type(count) is int and 0<=count<=512,"count")
    return count.to_bytes(2,"little")


def read_count(raw,remaining):
    check(len(raw)==2,"counter length")
    k = int.from_bytes(raw,"little")
    check(k<=remaining<=512,"counter exceeds selection")
    return k


def quote(base,waves,m,k):
    """Include one end count when any wave is issued."""
    return base+14*(waves+int(waves>0))+35*m+7*((m+7)//8)+280*k


def guarantee(base,cap,uncertain):
    check(base<=cap and 0<=uncertain<=512,"guarantee")
    m = min(uncertain,max(0,(cap-base-28)//315))
    while m and quote(base,1,m,m)>cap:
        m -= 1
    return m


def affordable(base,cap,uncertain,wave,need):
    m = min(uncertain,max(0,(cap-base-14*(wave+1)-280*need)//35))
    while m and quote(base,wave,m,need)>cap:
        m -= 1
    return m


def run(values,power,p,cap,spread=True):
    n = values.shape[1]
    base,limit = reserve(n,cap)
    if limit<0:
        return np.full(n,ABSTAIN),dict(accepted=False,debit=0)
    center,radii,cost = first(values,power)
    total = center[0].copy()
    for t in center[1:]:
        total += t
    pending,decision = accepted(total,radii.sum(axis=0),p)
    status = np.where(pending,ABSTAIN,decision.astype(int))
    initial = int(pending.sum())
    floor = guarantee(base,cap,initial)
    # A zero mask closes the protocol if the cheapest residual wave
    # cannot be afforded. Otherwise the complete uncertainty set is sent.
    begin = affordable(base,cap,initial,1,floor)
    request = packed(pending if begin else np.zeros(n,bool))
    cost += 7*len(request)
    chosen = order(request,n,spread)
    resolved = waves = m = 0
    for wave in (1,2):
        need = max(0,floor-resolved)
        upper = affordable(base,cap,len(chosen),wave,need)
        if upper<=m:
            break
        check(quote(base,wave,upper,need)<=cap,"wave debit")
        ask = control(upper-m)
        cost += 7*len(ask)
        take = chosen[m:upper]
        subtotal = center[0,take].copy()
        remaining = np.zeros((upper-m,1))
        for i in range(1,8):
            count = read_count(ask,len(chosen)-m)
            sender = order(request,n,spread)[m:m+count]
            y,r = center[i,sender],radii[i,sender]
            msg,_ = encode(values[i,sender],y,r,8)
            got,radius = decode(msg,center[i,take],radii[i,take],8)
            subtotal += got
            remaining += radius
            cost += len(msg)
        unresolved,answer = accepted(subtotal,remaining,p)
        status[take] = np.where(unresolved,ABSTAIN,answer.astype(int))
        resolved += int((~unresolved).sum())
        m,waves = upper,wave
    check(m>=floor and bool(waves)==bool(len(chosen)),"wave start")
    if waves:
        end = control(0)
        check(read_count(end,len(chosen)-m)==0,"end")
        cost += 7*len(end)
    escrow = quote(base,waves,m,0)
    check(escrow+280*max(floor-resolved,0)<=cap,"guaranteed debit")
    active = chosen[:m]
    after = status[active]==ABSTAIN
    second = packed(prefix(after,(cap-escrow)//280))
    exact = active[selected(second,m)]
    cost += 7*len(second)
    check(escrow+280*len(exact)<=cap,"exact debit")
    if len(exact):
        result = values[0,exact].copy()
        for i in range(1,8):
            sender = order(request,n,spread)[:m][selected(second,m)]
            raw = values[i,sender].astype("<f8").tobytes()
            result += receive(raw,len(exact))
            cost += len(raw)
        status[exact] = (sigmoid(readout(result,p)[0])>.5).astype(int)
    wire = status_frame(status)
    cost += len(wire)
    got = status_read(wire,n)
    tally = int(np.count_nonzero(got[pending]!=ABSTAIN))
    check(cost==quote(base,waves,m,len(exact))<=cap,"total")
    check(tally==resolved+len(exact)>=floor,"floor failure")
    return got,dict(accepted=True,debit=cost,first=initial,refined=m,
                    remaining=int(after.sum()),exact=len(exact),
                    abstain=int((got==ABSTAIN).sum()),floor=floor,secured=tally,waves=waves)
