"""Evaluate the same actual E6 actions under four fixed simulation laws."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import time

import e6_policy as setup
from registered_replay import pin,verify

FRESH = "522e4af38a52fa747b17faab8b2e414ed4332a18fee14e9bf522cb01b9bb4953"
HERE = Path(__file__).resolve().parent
SCALE = 1 << 64
LAWS = ("own","neutral","aligned","reversed")


def tail(distribution,t):
    p = distribution["payoff"]
    mean = sum((x*w for x,w in p.items()),F(0))
    above = sum((w for x,w in p.items() if -x>t),F(0))
    at_least = sum((w for x,w in p.items() if -x>=t),F(0))
    excess = sum((w*(-x-t) for x,w in p.items() if -x>t),F(0))
    return [mean,distribution["calls"],above,at_least,excess]


def certificate(api,parts):
    whole = api.pool(parts)
    direct = api.metrics(whole)
    t = direct["optimal_eta"]
    rows = [tail(part,t) for part in parts]
    m,n,p,q,h = [sum(col,F(0))/len(parts) for col in zip(*rows)]
    verify(p<=F(1,20)<=q and direct["cvar"]==t+20*h,"tail")
    verify(m==direct["mean"] and n==direct["calls"],"averages")
    return dict(t=str(t),shards=[[int(x*SCALE//1) for x in row] for row in rows],
                exact=setup.exact_id(direct),j=float(direct["J"]))


def outputs(ev,ctx,base,model,raws,publics):
    actors = {k:ev.real_actor.make_actor(ctx,base,r) for k,r in
              {"e6":base,"zero147":base,**raws}.items()}
    ident = {k:pin(r)["sha256"] for k,r in {"e6":base,"zero147":base,**raws}.items()}
    _,_,table,enumerate_states = ev.context.load_model_context(model)
    own = table.__class__(actors["e6"],ctx)
    others = {name:ev.context.load_independent([0,0,g,0,0,0,0,0],31)
              for name,g in zip(LAWS[1:],(0,1,-1))}
    counts = Counter()
    aggregate = {law:{k:[] for k in actors} for law in LAWS}
    stream = sha256()
    for offset in range(0,128,32):
        part = {law:{k:[] for k in actors} for law in LAWS}
        for public in publics[offset:offset+32]:
            old = ev.worlds.prepare(ctx,actors["e6"],own,enumerate_states,public,model,F(1),
                                    counts,teacher=False)
            actions = ev.real_actor.family_actions(old,actors,ident,counts)
            verify(actions["zero147"]==actions["e6"],"control")
            for k in sorted(actions):
                stream.update(len(actions[k]).to_bytes(4,"little"))
                stream.update(actions[k])
            for name in LAWS:
                if name=="own":
                    view = ev.iohelper.as_world(old)
                else:
                    _,law,post,_ = ev.worlds.graph(ctx,None,others[name],enumerate_states,
                                                   public,model,existing_states=old["states"])
                    verify(law["masks"]==old["law"]["masks"],"same actions")
                    view = ev.iohelper.as_world(old,law,post)
                ev.cert.validate_world(view)
                counts["graphs_"+name] += 1
                # Equal policies in a world reuse only the same-law payoff distribution.
                cache = {}
                for key,action in actions.items():
                    if action not in cache:
                        d = ev.cert.distribution(view,action)
                        cache[action] = dict(payoff=d["payoff"],calls=d["calls"])
                        counts["physical_distributions"] += 1
                    part[name][key].append(cache[action])
        for law in LAWS:
            for k in actors:
                aggregate[law][k].append(ev.cert.pool(part[law][k]))
    return aggregate,counts,stream.hexdigest()


def run(hia,cc,path,source,archive,folder):
    start = time.process_time_ns()
    with tempfile.TemporaryDirectory() as vendor:
        setup.supply(archive,Path(vendor))
        ev,inputs,train,sealed = setup.registration(archive,folder)
        verify(ev.iohelper.runtime()==sealed["runtime"],"runtime")
        lock = (HERE/"e6_hard.json").read_bytes()
        model,base,raws = setup.models(hia,cc,path,source,archive,inputs,lock)
        groups = setup.populations(ev,inputs,True)
        public = sum((groups["block"+str(i)] for i in range(4)),[])
        verify(pin(ev.iohelper.canonical(public))["sha256"]==FRESH,"population")
        ctx,_,_,_ = ev.context.load_model_context(model)
        totals,counts,digest = outputs(ev,ctx,base,model,raws,public)
        laws = {name:{k:certificate(ev.cert,parts) for k,parts in data.items()}
                for name,data in totals.items()}
        old = json.loads((HERE/"e6_policy_fresh.json").read_bytes())["fresh"]["rows"]
        verify(set(old)==set(laws["own"]) and all(old[k][10]==r["exact"] for k,r in laws["own"].items()),
               "paired replication")
        verify(all(a["e6"]==a["zero147"] for a in laws.values()),"zero")
        setup.verify_sources(folder,sealed["source_manifest"])
        return dict(schema="e6-fixed-law-shards.research.1",action_table=digest,population=FRESH,
                    counts=dict(counts),scale=SCALE,shard_sizes=[32]*4,rows=laws,
                    historical_matches=len(old),production=False,cpu_ns=time.process_time_ns()-start)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
