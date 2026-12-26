"""Compare distinct endpoint views against the previously frozen exact ledger."""
from fractions import Fraction as F
from ..direct_flight.simulator import check,digest
from ..direct_flight_phasebank.phase import picks
from ..direct_flight_regret.wire import receive
from ..direct_flight_solvent.funding import exercise,table,boundary
from ..direct_flight_solvent.run import EVENTS,LIMITS,masks
from .receipt import PRICE,Root,Permission,Amount

FIELDS = ("paths","opportunities","asks","denied","failures","status_bytes","replies","write_fee",
          "savings","gain","missed","missed_gain","closed")


def link(trials,order,bits,clock,layout,capital,mode):
    root = Root(capital)
    peer = Permission(capital>=PRICE) if mode=="permit" else Amount(capital)
    events = []
    deferred = []
    asks = denied = spent = failures = observed = accepted_amount = 0
    for i,mask,rule in zip(order,bits,layout,strict=True):
        for j,(t,size,reply,value) in enumerate(trials[i]):
            yes,active = peer.choose(t,size,reply,rule,clock)
            check(root.choose(t,size,reply,rule,clock)==(yes,active),"same purchase")
            events.append((t,yes,active))
            observed += 1
            if not active:
                denied += int(yes)
                deferred.append((i,j,mask))
                continue
            z = (mask>>j)&1
            gross = z*value
            raw = root.answer(mode,t+1,z,gross)
            peer.accept(t+1,raw)
            check(root.previous==peer.previous and root.authorized()==peer.authorized(),"receipt")
            if mode=="amount":
                check(peer.balance==root.balance,"full balance")
            asks += 1
            failures += 1-z
            accepted_amount += gross
            spent += len(raw)
            events.append((z,root.balance,peer.authorized()))
        root.reset()
        peer.reset()
    # No unselected outcome is consulted by the actors.
    missed = lost = 0
    for i,j,mask in deferred:
        would = max(0,((mask>>j)&1)*trials[i][j][3]-PRICE)
        missed += would>0
        lost += would
    net = accepted_amount-asks*PRICE
    check(spent==asks and root.balance==capital+net and root.low>=0,"bill")
    logged = [net,asks,denied,failures,accepted_amount,0,PRICE*asks,root.low,
              root.balance,missed,lost]
    counts = [1,observed,asks,denied,failures,spent,asks*2,asks*8,accepted_amount,
              net,missed,lost,int(not peer.authorized())]
    return logged,counts,events


def compare(trials,clock,bank,p,previous):
    logs = []
    count = [0]*len(FIELDS)
    graph = table(trials,clock,bank,"implicit")
    for h,arrangement in enumerate(picks(p,len(trials))):
        schedule = [bank[j] for j in arrangement]
        fixed = boundary(graph,trials,clock,bank,arrangement,"implicit",False)
        sharp = boundary(graph,trials,clock,bank,arrangement,"implicit",True)
        check(fixed[0]==previous["fixed"][h] and sharp[0]==previous["worst"][h],"witness")
        traces = []
        for debt,order,pattern in (fixed,sharp):
            for credit in (debt,debt-1):
                if credit>=0:
                    traces.append((order,pattern,credit))
        for reverse in (0,1):
            order = list(range(len(trials)))
            if reverse:
                order.reverse()
            for name in EVENTS:
                stream = masks(trials,order,name)
                for credit in (*LIMITS,sharp[0]):
                    traces.append((order,stream,credit))
        digest_rows = []
        for indices,pattern,capital in traces:
            baseline = exercise(trials,indices,pattern,clock,schedule,"implicit",capital)
            a = link(trials,indices,pattern,clock,schedule,capital,"amount")
            b = link(trials,indices,pattern,clock,schedule,capital,"permit")
            check(a==b and a[0]==baseline,"action and cash equivalence")
            for j,v in enumerate(a[1]):
                count[j] += v
            digest_rows.append((capital,baseline,a[2]))
        logs.append(digest(digest_rows))
    return dict(count=count,paths=digest(logs))


def evaluate(rows,old,ref,cash,clock,method):
    if method=="phase":
        items = ref["certificate"]["support"]
        p = F(items[0]["probability"])
        routes = [set(receive(bytes.fromhex(t["route"]),clock,i+1)[0]) for i,t in enumerate(items)]
        if len(routes)==1:
            routes.append(routes[0])
    else:
        p,routes=F(1),[method]*2
    return {part:compare(group,clock,routes,p,cash[method]["implicit"][part])
            for part,group in (("fit",rows),("old",[old]))}
