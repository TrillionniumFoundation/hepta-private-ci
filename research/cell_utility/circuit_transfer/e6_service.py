"""Price deployable immediate decisions separately from informed simulation references."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import json
from pathlib import Path
import struct
import sys
import tempfile
import time

import e6_policy as setup
from e6_laws import FRESH,LAWS
from registered_native import snapshots
from registered_replay import verify,pin
from terminal_fast_hia import build
from terminal_integer_hia import batch

HERE = Path(__file__).resolve().parent


def root(p,eta):
    """Value in excess of the fixed-t utility of a zero outcome, and optimal action."""
    verify(0<=p<=1 and eta in (-1,0,1),"root input")
    right = max(p,1-p)
    gain = {-1:6*(2*right-1),0:7*right-6,1:2*right-1}[eta]
    if gain<=0:
        return F(0),0
    return gain,5 if p>F(1,2) else 4


def terminal(ev,posterior,action):
    pay = defaultdict(F)
    for r,p in ev.cert.terminal_atoms(F(0),posterior,action):
        pay[r] += p
    return dict(payoff={k:v for k,v in pay.items() if v},calls=F(1))


def route(ctx,actor,publics,kernel):
    signals = []
    for public in publics:
        initial = ctx.initial(public)
        x = actor.predict(public,initial)
        verify(len(x["bank"])==9 and list(actor.mask.shape)[1]==3,"forecast bank")
        signals.append((x["belief"],x["bank"][-2]))
    routes = {}
    for index,name in enumerate(("belief","bank")):
        for t in (0,1):
            data = b"".join(struct.pack("<3d",p[index],0.,t) for p in signals)
            code,raw = batch(kernel,data)
            actions = struct.unpack("<128Q",raw)
            verify(code==0 and actions==tuple(root(F(u[index]),t)[1] for u in signals),"native")
            routes[name+str(t)] = actions
    return routes


def full(ev,old,graph,post,t,counts):
    weights = dict(old["augmented"])
    weights["edges"] = ev.worlds.risk.rebind(graph,weights["keys"],weights["index"])
    actions,_,value = ev.worlds.risk.teacher(graph,post,weights,F(t),counts)
    view = ev.iohelper.as_world(old,graph,post)
    dist = ev.cert.distribution(view,actions)
    expected = sum((p*ev.cert.utility(r,F(t)) for r,p in dist["payoff"].items()),F(0))
    verify(expected-ev.cert.COST*dist["calls"]==value,"Bellman payoff")
    mass = sum((p for a,p in zip(actions,dist["occupancy"]) if a in (4,5)),F(0))
    verify(0<=mass<=1,"coverage")
    mem = dict(payoff=dist["payoff"],calls=dist["calls"])
    return mem,mass,actions[0]


def collect(ev,model,publics,ctx,actor,own,enum,routes):
    conditions = {k:ev.context.load_independent([0,0,g,0,0,0,0,0],31)
                  for k,g in zip(LAWS[1:],(0,1,-1))}
    counts = Counter()
    records = {k:defaultdict(list) for k in LAWS}
    zero = F(0)
    for i,p in enumerate(publics):
        old = ev.worlds.prepare(ctx,actor,own,enum,p,model,F(1),counts,teacher=False)
        for name in LAWS:
            if name=="own":
                graph,posterior = old["law"],old["posterior"]
            else:
                _,graph,posterior,_ = ev.worlds.graph(ctx,None,conditions[name],enum,p,model,
                                                       existing_states=old["states"])
            q = posterior[0]
            data = records[name]
            for label,actions in routes.items():
                a = actions[i]
                data[label].append((terminal(ev,q,a),F(a!=0),a))
            data["stop"].append((terminal(ev,q,0),zero,0))
            for t in (-1,0,1):
                gain,a = root(q,t)
                dist = terminal(ev,q,a)
                check = ev.cert.metrics(dist,F(t))["support"]
                origin = ev.cert.utility(zero,F(t))-ev.cert.RISK*t-ev.cert.COST
                verify(check==origin+gain,"immediate formula")
                data["informed"+str(t)].append((dist,F(a!=0),a))
            for t in (0,1):
                data["full"+str(t)].append(full(ev,old,graph,posterior,t,counts))
    return records,counts


def summarize(ev,data):
    scores = {}
    upper = []
    tracked = []
    for label,rows in data.items():
        n = len(rows)
        dist = ev.cert.pool([a for a,_,_ in rows])
        t = -1 if label.endswith("-1") else int(label.endswith("1"))
        m = ev.cert.metrics(dist,F(t))
        if label.startswith("informed"):
            upper.append(m["support"])
        if not label.startswith("full"):
            tracked.append(m["J"])
        scores[label] = dict(j=float(m["J"]),gain_over_stop=float(m["J"]+ev.cert.COST),
              coverage=float(sum((p for _,p,_ in rows),F(0))/n),calls=float(m["calls"]),
              initial_actions=dict(Counter(a for _,_,a in rows)),
              fixed_support=float(m["support"]),identity=setup.exact_id(m))
    verify(len(upper)==3 and max(upper)==max(tracked),"immediate optimum")
    scores["immediate_optimal_J"] = float(max(upper))
    return scores


def run(hia,cc,path,source,archive,folder):
    start = time.process_time_ns()
    with tempfile.TemporaryDirectory() as vendor,tempfile.TemporaryDirectory() as tmp:
        setup.supply(archive,Path(vendor))
        ev,inputs,_,sealed = setup.registration(archive,folder)
        verify(ev.iohelper.runtime()==sealed["runtime"],"runtime")
        codec,bag = snapshots(source,archive)
        model = codec.decode_checkpoint(bag["original_complete_e6"].checkpoint)
        ctx,actor,own,enum = ev.context.load_model_context(model)
        groups = setup.populations(ev,inputs,True)
        public = sum((groups["block"+str(i)] for i in range(4)),[])
        verify(pin(ev.iohelper.canonical(public))["sha256"]==FRESH,"population")
        h,meta = build(hia,cc,path,Path(tmp))
        routes = route(ctx,actor,public,h)
        values,counts = collect(ev,model,public,ctx,actor,own,enum,routes)
        report = {k:summarize(ev,v) for k,v in values.items()}
        setup.verify_sources(folder,sealed["source_manifest"])
        return dict(native=meta,counts=dict(counts),laws=report,public_sha=FRESH,
                    training=False,exposed=True,cpu_ns=time.process_time_ns()-start)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
