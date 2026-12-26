"""All eight workers authorize from their own previously installed public state."""
from ..direct_flight.simulator import check
from ..direct_flight_witness.price import INF
from .counter import Meter, START, static_limit
from .codec import eligible,transmit

FIELDS = ("raw","overwide","prior_suppressed","deferred_sent","lost_collision","inactive_rounds",
          "exhausted_rounds","held","debit","slack","balance","changed","distinct_bidders","public_ties")


def run(frames,width,rule,reverse):
    c = 2+width//8
    pooled = rule in ("cycle","offset")
    offset = 4 if rule == "offset" else 0
    meters = [Meter(c) for _ in range(8)]
    used = [0]*8
    records = {}
    up = down = raw = over = suppressed = replayed = clash = unavailable = no_more = 0
    held = bill = savings = changed = tied = 0
    peers = range(7,0,-1) if reverse else range(1,8)
    stop = None
    for t in sorted(frames):
        if t % 12 == 1:
            pending = [{} for _ in range(8)]
            public = [{} for _ in range(8)]
        if pooled:
            masks = [m.begin(t,offset) for m in meters]
            check(all(mask == masks[0] for mask in masks), "same authorization")
            allowed = masks[0]
        else:
            allowed = {i for i in range(8) if used[i] < static_limit(rule,c,i)}
        proposals = [{} for _ in range(8)]
        for i,row in enumerate(frames[t]):
            for k,v in row.items():
                raw += 1
                if not eligible(width,v):
                    over += 1
                elif v >= public[i].get(k,INF):
                    suppressed += 1
                else:
                    pending[i][k] = (v,t)
            opts = [k for k,(v,_) in pending[i].items() if v < public[i].get(k,INF)]
            if not opts:
                continue
            if i in allowed:
                k = min(opts)
                x,when = pending[i][k]
                proposals[i] = {k:x}
                used[i] += 1
                replayed += int(when < t)
            else:
                unavailable += 1
                no_more += int(not allowed)
        a = len(allowed)
        held += 7*c*a
        boundary = 0
        incoming = [proposals[0]]+[None]*7
        for i in peers:
            incoming[i],n = transmit(width,t,proposals[i])
            up += n
            boundary += n
        records[t] = incoming
        changes = {}
        for row in incoming:
            for k,v in row.items():
                check(v < public[0].get(k, INF),"strict improvement")
                changes[k] = min(v,changes.get(k,INF))
        for k,v in changes.items():
            tied += int(sum(row.get(k) == v for row in incoming) > 1)
        changed += len(changes)
        count = sum(map(len,incoming))
        clash += count-len(changes)
        counts = [None]*8
        for i in [0,*peers]:
            after = public[i] | proposals[i]
            if i:
                correction = {k:v for k,v in changes.items() if v < after.get(k,INF)}
                reply,n = transmit(width,t,correction)
                down += n
                boundary += n
            else:
                reply = changes
            after.update(reply)
            counts[i] = sum(public[i].get(k) != v for k,v in after.items())
            public[i] = after
        check(all(p == public[0] for p in public) and set(counts) == {len(changes)}, "same changes")
        if pooled:
            charges = [m.finish(t,n) for m,n in zip(meters,counts,strict=True)]
            check(len(set(charges)) == len({m.balance for m in meters}) == 1,"same debit")
            debit = charges[0]
            empty = meters[0].balance < 7*c
        else:
            debit = 7*c*count
            empty = all(used[i] == static_limit(rule,c,i) for i in range(8))
        check(boundary <= debit <= 7*c*a,"no overspend")
        bill += debit
        savings += debit-boundary
        if empty and stop is None:
            stop = t
    check(bill <= START and up+down+savings == bill,"total spend")
    stats = [raw,over,suppressed,replayed,clash,unavailable,no_more,held,bill,savings,START-bill,
             changed,sum(bool(n) for n in used),tied]
    return records,dict(up=up,down=down,stopped=stop,counts=stats,senders=used)
