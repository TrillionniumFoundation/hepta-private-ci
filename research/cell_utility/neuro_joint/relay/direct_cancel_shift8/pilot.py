"""The catalogue is used only for the public key census before forecast."""
from collections import Counter
from hashlib import sha256
from prefix import encoded
from ..direct_cancel_read.task import digest,reason,acquire,account_split
from ..direct_cancel_read.replay import sample
from ..direct_cancel_graph.replay import PANELS
from ..direct_cancel_graph.edges import CELLS,summarize
from ..direct_cancel_cells.model import key
from ..direct_cancel_value.replay import panel
from ..direct_cancel_memory.replay import fit
from ..direct_repeated.study import check
from .rows import SETUP


def sender(flight):
    return digest("shift8-owner/"+flight)[0]%8


def position(pair):
    return digest("shift8-order/"+pair[0]+"/"+pair[1]),pair


def prepare(fx,reverse,baseline):
    training,tables,known = fit(fx,reverse,baseline)
    # Already queried all pilot itineraries in fit. Only pilot labels enter its tables.
    booked = {k for local,t in tables["full"] for k in local}
    _,held = account_split(fx.accounts)
    pilot_keys = len(booked)
    n = training["details"]
    for k,u in sample(fx,held,reverse):
        case,error = acquire(fx.tools,u,k,reason(k))
        check(not error,"reservation")
        booked.update(case.keys)
        n += 1
    # This stage may inspect keys, never the values of flight.dates.
    catalogue = {(a,d) for a,f in fx.tools.db.flights.items() for d in f.dates}
    check(booked<=catalogue,"outside calendar")
    queries = catalogue-booked
    check((len(catalogue),len(booked),len(queries))==(9000,3448,5552),"census")
    check(n==2000 and training["status"]==3320 and pilot_keys==2553,"pilot")
    check({a for a,d in queries}<={a for a,d in booked},"prior flight numbers")
    receipts,streams,priors = {},{},{}
    for name in PANELS:
        check(training["wire"][name]=={a:SETUP[a] for a in ("ring","dense")},"pilot charge")
        priors[name] = [dict(isolated=summarize(local),**v) for local,v in tables[name]]
        rows = [[] for i in CELLS]
        ordered = sorted(queries,key=position)
        for pair in ordered:
            if name=="full" or str(panel(pair[0]))==name:
                rows[sender(pair[0])].append(pair)
        streams[name] = rows
        flights = {a for r in rows for a,d in r}
        overlap = len(flights&known[name])
        if name!="full":
            check(overlap==0,"number overlap")
        totals = Counter(key(day,"period") for row in rows for flight,day in row)
        receipts[name] = dict(count=sum(map(len,rows)),loads=list(map(len,rows)),periods=totals,
                       flights=len(flights),number_overlap=overlap,route=sha256(encoded(rows)).hexdigest())
    check(receipts["full"]["count"]==receipts["0"]["count"]+receipts["1"]["count"]==5552,"panels")
    return dict(training=training,details=n,pilot_keys=pilot_keys,booked=len(booked),new=len(queries),
                dates=len({d for f,d in queries}),panels=receipts),priors,streams
