"""Reconcile every diagonal and context before any optimization."""
from ..direct_cancel_wealth18.replay import select,ORDERS,SCOPES,schedule,LABELS,points
from ..direct_cancel_context8.ledger import Context,FEATURES
from ..direct_cancel_read.task import CLOCK
from ..direct_repeated.study import check
from .witness import Q,dot


FIELDS = ("base","multiple","before","today")
ALL = FEATURES+FIELDS


def slots(current,options,case):
    visible = current.observe(options)
    date = CLOCK.date().isoformat()
    tags = tuple(day for flight,day in case.keys)
    check(tags and type(case.base) is bool,"reservation")
    bits = case.base,len(tags)>1,any(v<date for v in tags),date in tags
    for name,bit in zip(FIELDS,bits,strict=True):
        visible[name] = visible["none"]+int(bit)
    return visible


def gram(rows,label):
    residual = [[p-Q*int(k==label) for k,p in zip(LABELS,r,strict=True)] for r in rows]
    g = [[dot(a,b) for a in residual] for b in residual]
    check([r[i] for i,r in enumerate(g)]==[points(v,label) for v in rows],"diagonal")
    return g


def empty():
    return {name:[[[0]*4 for i in range(4)] for j in range(8)] for name in ALL}


def audit(fx,reverse,base,sync,prior,previous,old):
    choice,records,_ = select(fx,reverse,base,sync,prior)
    check(choice==previous["choice"] and choice["commitment"]==old["commitment"],"freeze")
    streams,billed = schedule(fx,reverse)
    check(billed==choice["details"],"same reservation details")
    result = {}
    for order in ORDERS:
        for scope,members in SCOPES.items():
            key = order+"/all/"+scope
            oldrow = old["rows"][key]
            data = empty()
            visits = {k:[0]*8 for k in ALL}
            for panel in members:
                for receiver,rows in enumerate(records[order,panel]):
                    details = streams.get((panel,receiver),[])
                    if order=="reverse":
                        details = details[::-1]
                    current = Context()
                    for (k,y,_,options,_),(_,u,_,case) in zip(rows,details,strict=True):
                        check(u==k,"order")
                        indexes = slots(current,options,case)
                        if indexes["none"]<4:
                            check(options[:2]==options[2:],"no increments yet")
                        g = gram(options,y)
                        for name,j in indexes.items():
                            visits[name][j] += 1
                            matrix = data[name][j]
                            for a in range(4):
                                for b in range(4):
                                    matrix[a][b] += g[a][b]
                        current.settle(y,LABELS[(LABELS.index(y)+1)%3])
            for name in ALL:
                counts = visits[name]
                diag = [[r[i] for i,r in enumerate(g)] for g in data[name]]
                check(list(map(sum,zip(*diag,strict=True)))==oldrow["points"],"loss parity")
                check([a+b for a,b in zip(counts[::2],counts[1::2],strict=True)]==
                      oldrow["visits"]["none"][::2],"clock and norms")
                if name in FEATURES:
                    check(diag==oldrow["loss"][name] and counts==oldrow["visits"][name],"slot ledger")
            result[key] = dict(grams=data,visits=visits,**{k:oldrow[k] for k in
                                ("joint","panels","points","standalone")})
    return dict(commitment=choice["commitment"],rows=result,detail_replay=billed)
