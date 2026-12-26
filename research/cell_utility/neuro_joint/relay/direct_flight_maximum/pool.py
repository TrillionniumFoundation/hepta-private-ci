"""All eight workers authorize from their own previously installed public state."""
from ..direct_flight.simulator import check
from ..direct_flight_witness.price import INF
from ..direct_flight_meter.counter import START
from ..direct_flight_meter.codec import eligible,transmit
from .envelope import Counter,after,absent

FIELDS = ("raw","overwide","prior_suppressed","deferred_sent","lost_collision","inactive_rounds",
          "exhausted_rounds","held","debit","slack","balance","changed","distinct_bidders","public_ties",
          "bonus","clipped","post_room","simultaneous","unit_price")


def run(frames,width,rule,reverse,mode):
    c = 2+width//8
    offset = 4 if rule == "offset" else 0
    meters = [Counter(c,mode) for _ in range(8)]
    used = [0]*8
    records = {}
    up = down = raw = over = suppressed = replayed = clash = unavailable = no_more = 0
    held = bill = savings = changed = tied = 0
    peers = range(7,0,-1) if reverse else range(1,8)
    simultaneous = units = 0
    stop = None
    for t in sorted(frames):
        if t % 12 == 1:
            pending = [{} for _ in range(8)]
            public = [{} for _ in range(8)]
        approvals = [m.begin(t,offset,state) for m,state in zip(meters,public,strict=True)]
        check(all(x == approvals[0] for x in approvals), "same advance authorization")
        allowed,limit = approvals[0]
        previous = public[0]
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
        held += limit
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
        simultaneous += int(len(changes) > 1)
        units += int(bool(changes) and all(previous.get(k,absent(c))-v == 1 for k,v in changes.items()))
        counts = [None]*8
        for i in [0,*peers]:
            partial = public[i] | proposals[i]
            if i:
                correction = {k:v for k,v in changes.items() if v < partial.get(k,INF)}
                reply,n = transmit(width,t,correction)
                down += n
                boundary += n
            else:
                reply = changes
            partial.update(reply)
            counts[i] = sum(public[i].get(k) != v for k,v in partial.items())
            public[i] = partial
        check(all(p == public[0] for p in public) and set(counts) == {len(changes)}, "same changes")
        charges = [m.finish(t,state) for m,state in zip(meters,public,strict=True)]
        check(len(set(charges)) == len({m.balance for m in meters}) == 1,"same debit")
        debit = charges[0]
        empty = meters[0].balance < 7*c
        check(boundary <= after(c,allowed,previous,public[0]) <= debit <= limit,"actual costs")
        bill += debit
        savings += debit-boundary
        if empty and stop is None:
            stop = t
    check(bill <= START and up+down+savings == bill,"total spend")
    stats = [raw,over,suppressed,replayed,clash,unavailable,no_more,held,bill,savings,START-bill,
             changed,sum(bool(n) for n in used),tied,meters[0].bonus,meters[0].clips,meters[0].released,simultaneous,units]
    return records,dict(up=up,down=down,stopped=stop,counts=stats,senders=used)
