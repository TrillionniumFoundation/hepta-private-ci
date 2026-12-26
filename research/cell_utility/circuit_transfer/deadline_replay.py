"""Verify the frozen one-read policy with the actual registered E6 simulator."""
from collections import Counter,defaultdict
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import tempfile
import time

import deadline as d
import e6_policy as setup
from e6_laws import FRESH,LAWS
from registered_native import snapshots
from registered_replay import verify,pin

SEEDS = tuple(range(20261226071,20261226079))
TOL = F(1,1<<32)
STOP = dict(payoff={F():F(1)},calls=F(1))


def short(ev,ctx,law,p,matrix,choice):
    k,low,slope,u = choice
    s = ctx.initial(p)
    if k is None:
        verify(d.action(None,s)==0,"stop")
        return STOP,F(),F(),F()
    # Only this evaluator sees the law, and only for pricing a fixed policy.
    oracle = ctx.Oracle(p,law,matrix)
    cost = F()
    for t in range(6):
        a = d.action(k,s)
        verify(a==(2 if t==k else 1) and ctx.legal(p,s)[a],"action")
        due = ctx.due_request(p,s,a)
        if t==5:
            verify(due==6,"timing")
            break
        verify(due is None,"early read")
        child = ctx.successor(p,s,a)
        cost += F(float(child["charges"]-s["charges"]))
        s = child
    proba = oracle.belief(s) @ oracle.transitions[5] @ oracle.emissions[5]
    f = p["failure_probability"]
    raw = [F(float(f))]+[F(float((1-f)*proba[y])) for y in (0,1)]
    z = sum(raw)
    verify(min(raw)>=0 and abs(z-1)<F(1,10**11),"normalization")
    completions = [dict(failure=True,observation_tick=6)]+[
                   dict(observation=y,observation_tick=6) for y in (0,1)]
    pmf = defaultdict(F)
    fees = set()
    for prob,c,expected in zip(raw,completions,(0,4,5)):
        child = ctx.successor(p,s,a,c)
        charge = cost+F(float(child["charges"]-s["charges"]))
        fees.add(charge)
        terminal = d.action(k,child)
        verify(terminal==expected and ctx.legal(p,child)[terminal],"final")
        for r,q in ev.cert.terminal_atoms(charge,F(oracle.posterior(child)),terminal):
            pmf[r] += prob*q/z
    verify(len(fees)==1 and sum(pmf.values())==1,"fees")
    error = abs(fees.pop()-F(u,800))
    verify(error<d.GUARD,"charge deviation")
    return dict(payoff={r:q for r,q in pmf.items() if q},calls=F(7)),1-raw[0]/z,abs(z-1),error


def cohort(ev,model,ctx,actor,conditions,enum,public,table,original=False):
    counts = Counter()
    rows = defaultdict(list)
    margins = defaultdict(list)
    coverage = Counter()
    slots = Counter()
    errors = []
    lower = F()
    for p in public:
        choice = d.select(d.encode(p),table)
        k,val,_,_ = choice
        lower += val
        if k is not None:
            slots[str(k)] += 1
        if original:
            base = ev.worlds.prepare(ctx,actor,conditions["own"],enum,p,model,F(1),counts,
                                     teacher=False)
            codes = [d.action(k,base["states"][i]) for i,_ in base["augmented"]["keys"]]
        for name,law in conditions.items():
            dist,sub,norm,err = short(ev,ctx,law,p,model["confusion"],choice)
            errors.append((norm,err))
            if original:
                if name=="own":
                    graph,post = base["law"],base["posterior"]
                else:
                    _,graph,post,_ = ev.worlds.graph(ctx,None,law,enum,p,model,
                                                       existing_states=base["states"])
                view = ev.iohelper.as_world(base,graph,post)
                other = ev.cert.distribution(view,codes)
                mass = sum((w for w,a in zip(other.pop("occupancy"),codes) if a in (4,5)),F())
                verify(other==dist and mass==sub,"full replay")
                counts["all_action_rows"] += len(codes)
                counts["matches"] += 1
            support = ev.cert.metrics(dist,F())["support"]+ev.cert.COST
            verify(support>=val-TOL,"lower bound")
            if k is not None:
                margins[name].append(support-val)
            rows[name].append(dist)
            coverage[name] += sub
    n = len(public)
    out = dict(n=n,read=sum(slots.values()),slots=dict(slots),lower=float(lower/n),
               counts=dict(counts),population=pin(ev.iohelper.canonical(public)),
               max_correction=float(max(x[0] for x in errors)),max_fee_error=float(max(x[1] for x in errors)),
               laws={})
    for name,parts in rows.items():
        m = ev.cert.metrics(ev.cert.pool(parts),F())
        verify(m["calls"]==1+6*F(out["read"],n),"call price")
        out["laws"][name] = dict(coverage=float(coverage[name]/n),calls=float(m["calls"]),
                  support_gain=float(m["support"]+ev.cert.COST),j_gain=float(m["J"]+ev.cert.COST),
                  min_slack=float(min(margins[name])) if margins[name] else None,
                  eta=str(m["optimal_eta"]),exact=setup.exact_id(m))
    return out


def run(source,archive,folder):
    start = time.process_time_ns()
    with tempfile.TemporaryDirectory() as vendor:
        setup.supply(archive,Path(vendor))
        ev,inputs,_,sealed = setup.registration(archive,folder)
        verify(ev.iohelper.runtime()==sealed["runtime"],"runtime")
        codec,bag = snapshots(source,archive)
        model = codec.decode_checkpoint(bag["original_complete_e6"].checkpoint)
        ctx,actor,own,enum = ev.context.load_model_context(model)
        conditions = {"own":own,**{k:ev.context.load_independent([0,0,g,0,0,0,0,0],31)
                     for k,g in zip(LAWS[1:],(0,1,-1))}}
        table = d.calibrate(model["confusion"])
        groups = setup.populations(ev,inputs,True)
        old = sum((groups["block"+str(i)] for i in range(4)),[])
        verify(pin(ev.iohelper.canonical(old))["sha256"]==FRESH,"population")
        fresh = [ev.worlds.sample(seed,128,"deadline-probe-"+str(i)) for i,seed in enumerate(SEEDS)]
        unique = [setup.fingerprint(p) for block in list(groups.values())+fresh for p in block]
        verify(len(unique)==len(set(unique)),"duplicate")
        common = ev,model,ctx,actor,conditions,enum
        report = dict(theory=d.population(table),seeds=SEEDS,
                 exposed=cohort(*common,old,table,True),
                 blocks=[cohort(*common,b,table) for b in fresh],
                 prospective=cohort(*common,sum(fresh,[]),table))
        setup.verify_sources(folder,sealed["source_manifest"])
        report.update(cpu_ns=time.process_time_ns()-start,production=False,training=False)
        return report


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
