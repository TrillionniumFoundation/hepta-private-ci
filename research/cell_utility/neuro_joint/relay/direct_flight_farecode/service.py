"""No altered schedule or oracle labels. All price exposure follows publication."""
from ..direct_flight.simulator import check,digest
from ..direct_flight_meter.counter import START,Meter
from ..direct_flight_meter.pool import run as old_meter
from ..direct_flight_meter.study import events
from ..direct_flight_prior.compare import candidates
from ..direct_flight_511.register import buyers,prices,HOLD
from ..direct_flight_grant.grant import visible,run as awards
from ..direct_flight_short.transfer import history,directories,reports
from ..direct_flight_witness.price import INF


def transform(frames,codec):
    fresh = {}
    raw = lost = narrow = rounded = merged = 0
    for t,rows in sorted(frames.items()):
        if t%12==1:
            prior = [{} for _ in range(8)]
        current = [{} for _ in range(8)]
        for i,row in enumerate(rows):
            for k,x in row.items():
                raw += 1
                if x>=65536:
                    narrow += 1
                    continue
                v = codec.project(k,x) if codec else x
                if v is None:
                    lost += 1
                else:
                    check(v>=x,"honest ceiling")
                    rounded += int(v>x)
                    if v==prior[i].get(k):
                        merged += 1
                    else:
                        check(v<prior[i].get(k,INF),"improvement")
                        current[i][k] = v
                        prior[i][k] = v
        fresh[t] = current
    return fresh,[raw,narrow,lost,rounded,merged]


def run(frames,codec,reverse):
    c = codec.debit
    meters = [Meter(c) for _ in range(8)]
    peers = range(7,0,-1) if reverse else range(1,8)
    published = {}
    sent = up = down = records = escaped = debit = changed = 0
    stopped = 0
    for t in sorted(frames):
        if t%12==1:
            pending = [{} for _ in range(8)]
            public = [{} for _ in range(8)]
        masks = [m.begin(t,0) for m in meters]
        check(all(m==masks[0] for m in masks),"agreement")
        old = up+down
        proposals = [{} for _ in range(8)]
        for i,row in enumerate(frames[t]):
            pending[i].update(row)
            if i not in masks[i]:
                continue
            k = min((k for k,x in pending[i].items() if x<public[i].get(k,INF)),default=None)
            if k is not None:
                proposals[i][k] = pending[i][k]
        incoming = [proposals[0]]+[None]*7
        for i in peers:
            incoming[i],n = codec.transmit(t,proposals[i])
            records += len(incoming[i])
            up += n
            escaped += int(n>codec.width*len(incoming[i]))
        published[t] = incoming
        sent += sum(map(len,incoming))
        changes = {}
        for row in incoming:
            for k,v in row.items():
                check(v<public[0].get(k,INF),"earlier quote")
                changes[k] = min(v,changes.get(k,INF))
        changed += len(changes)
        fees = []
        for i in [0,*peers]:
            after = public[i] | proposals[i]
            if i:
                correction = {k:v for k,v in changes.items() if v<after.get(k,INF)}
                received,n = codec.transmit(t,correction)
                records += len(received)
                down += n
                escaped += int(n>codec.width*len(received))
                after.update(received)
            else:
                after.update(changes)
            count = sum(public[i].get(k)!=v for k,v in after.items())
            fees.append(meters[i].finish(t,count))
            public[i] = after
        check(all(p==public[0] for p in public) and len(set(fees))==1,"publication")
        check(up+down-old<=fees[0]<=7*c*len(masks[0]),"step debit")
        debit += fees[0]
        if not stopped and meters[0].balance<7*c:
            stopped = t
    check(up+down<=debit<=START and all(m.balance==START-debit for m in meters),"pool")
    return published,[up,down,debit,debit-up-down,sent,changed,records,escaped,stopped]


def legacy(prices_by_time,reverse):
    sent,t = old_meter(prices_by_time,16,"cycle",reverse)
    c = t["counts"]
    n = sum(len(row) for rows in sent.values() for row in rows)
    records = 0
    for step,rows in sent.items():
        changes = {}
        for row in rows:
            for k,v in row.items():
                changes[k] = min(changes.get(k,INF),v)
        for i in range(1,8):
            records += len(rows[i])+sum(v<rows[i].get(k,INF) for k,v in changes.items())
    return sent,[t["up"],t["down"],c[8],c[9],n,c[11],records,0,t["stopped"] or 0]


def settle(sent,requests,outcomes):
    notices = candidates(requests,prices(sent))
    selected = buyers(notices,prices(sent),True,False)[0]
    hidden = {i:[] for i in range(1,8)}
    _,_,amounts,seen,removed = reports("context",selected,hidden,directories(history(sent)),{})
    check(seen==selected and removed==hidden,"disclosure")
    days = visible(sent,seen)
    subset = events(seen)
    check(subset<=set(outcomes),"paid improvement")
    route = awards(days,{k:outcomes[k] for k in subset},"first")
    actual = {e.number:s for e,s in zip((e for day,_ in days for e in day),route["owners"],strict=True)}
    check(set(actual)==subset and sum(route["wins"])==len(subset),"one grant")
    writes = 5*sum(int(k%8!=0)+int(v!=0) for k,v in actual.items())
    check(18*writes==5*sum(route["wire"]),"grant confirmation")
    return actual,len(events(notices)),sum(amounts),route["wire"],writes


FIELDS = ("raw","over16","outside","rounded","merged",
          "up","down","debit","slack","sent","changed","records","escaped","stopped",
          "pre","transmitted","sales","fee","grants","writes","background","net","net8","net32",
          "lost","recovered","moved")


def measure(frames,requests,outcomes,codec,reverse,reference):
    offered,info = transform(frames,codec)
    before = events(candidates(requests,prices(offered)))
    if codec:
        sent,wire = run(offered,codec,reverse)
    else:
        sent,wire = legacy(offered,reverse)
    owners,exposed,fee,grants,writes = settle(sent,requests,outcomes)
    check(set(owners)<=before<=set(outcomes),"no invented ceiling")
    total = wire[0]+wire[1]+fee
    background = total+grants[0]
    check(fee<=84 and background<=HOLD,"fixed hold")
    net = 1000*len(owners)-total-sum(grants)
    if not codec:
        old = reference
        check(wire[:4]==[old["up"],old["down"],*old["counts"][8:10]],"old debit")
        check([len(before),exposed,len(owners),fee,grants,writes,background,net] ==
              [old[k] for k in ("pre","transmitted","sales","fee","wire","writes","background","net")],"old receipt")
        check([digest(sent),digest(owners)] == [old["messages"],old["chosen"]],"old identities")
        control = owners
    else:
        control,prior = reference
        if codec.wide:
            check(owners==control and sent==prior,"identical wide contracts")
    a,b = set(control),set(owners)
    diff = [len(a-b),len(b-a),sum(control[k]!=owners[k] for k in a&b)]
    row = info+wire+[len(before),exposed,len(b),fee,sum(grants),writes,background,net,net-8*writes,
                     net-32*writes]+diff
    check(len(row)==len(FIELDS),"schema")
    return row,(owners,sent)
