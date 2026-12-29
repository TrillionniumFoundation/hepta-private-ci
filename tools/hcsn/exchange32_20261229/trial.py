"""Single-thread standard-library driver for the controlled exchange."""
import argparse
from collections import deque
from hashlib import sha256
import json
from math import sqrt, sumprod
import os
from pathlib import Path
import resource
import sys
import time

HERE = Path(__file__).resolve().parent
PREVIOUS = Path(os.environ.get("EXCHANGE31_ROOT",HERE.parents[2]))
SRC = PREVIOUS/"tools"/"hcsn"/"exchange31_20261229"
OLD = PREVIOUS/"research"/"hcsn_exchange31_20261229"
PINS = {
    "INPUTS.json": "b2d3f9ff9de21b246355cddfcc5a48f7db155af1f5bf9af19fe81ee8928d8791",
    "RESULT.json": "4a892bdad9ef7ab8abb3a15125fbb142a72a67b19db132b39936c3a3dde13cb8",
    "exchange.py": "fdbb99a532049d02ade6007a9823d89a7f57efdd05906db0b0f4e90726fc5a2b",
    "family.py": "4978dfe68a9b4bd8093deff5d8d98a4978c54b8c1154a469d5d37653cc576fe4",
    "linear.py": "194d03beb2db470a880bcf2aa79a5bea02b152365b88ae501f3a9eda82d0efa1",
    "source.py": "559b906e4ddeaeab7b5a3276cdb80ee52c2b9b1a6f3ece303c66bb35ba1b40af",
    "test_exchange.py": "a22ed58e0cfa2df97367c08af11d140124dba393fa439b71a135d0298d1ffc40",
    "verify.py": "3d630cadbc2a55e8551996089e01ae78c74a4c85957b2aaec62926cf7e6eb5f0"
}
for name,sig in PINS.items():
    p = (SRC if name.endswith(".py") else OLD)/name
    if p.is_symlink() or sha256(p.read_bytes()).hexdigest()!=sig:
        raise ValueError("previous version")
sys.path.insert(0,str(SRC))

from exchange import BASE, CONTROL, TAGS, TOL, anchors, gates, inverse, panel, summary
from family import Context, TRIALS, Tape, augment, experts
from linear import H, VARIANTS, check, clip, direction, mean, squash
from source import develop, dump, metadata, raw, row_score, sha
from protection import Risk, Shield, Store


def arguments():
    cli = argparse.ArgumentParser()
    for opt in ("old","energy","future","private"):
        cli.add_argument("--"+opt, type=Path, required=True)
    cli.add_argument("--development",action="store_true")
    return cli.parse_args()


def acceptance(new,scores,mem):
    result = {}
    def wins(a,b):
        return all(x+TOL<y for x,y in zip(a["full"],b["full"],strict=True))
    for tag in TAGS:
        key = tag+".I1"
        a = new[key]
        guarded = {k:wins(a,new[tag+"."+k]) for k in ("I0",*CONTROL) if k!="static"}
        plain = {k:wins(a,scores[tag+"."+k]) for k in ("I0",*CONTROL)}
        quick = {k:wins(a,scores[k]) for k in BASE}
        early = {k:a["first"][3]+TOL<new[tag+"."+k]["first"][3]
                 for k in ("I0","search1","frozen")}
        short = {k:a["first"][3]+TOL<scores[tag+"."+k]["first"][3]
                 for k in ("I0","search1","frozen")}
        # Every checked row restores the original anchor outputs exactly at F32 precision.
        b = mem[key]
        dual = all(x<=1.02*y+1e-15 for x,y in zip(b["original_physical"],b["held"],strict=True))
        passed = all(all(v.values()) for v in (guarded,plain,early,short))
        result[tag] = dict(guarded=guarded,raw=plain,experts=quick,early=early,early_raw=short,
                           predictive=passed,restored_within_held=dual,qualifies=passed and dual)
    result["joint"] = wins(new["M1.I1"],new["M0.I0"])
    result["qualifies"] = result["joint"] and all(result[t]["qualifies"] for t in TAGS)
    return result


def one(task,path,meta,models,rules,old,private,shields):
    tape = Tape(path,meta)
    cache = [deque(maxlen=28) for h in H]
    sides = {(m,v):[Context() for h in H] for m in TAGS for v in (False,True)}
    all_agents = panel(rules)
    vals = {k:[] for k in (*BASE,*all_agents,"M0.static","M1.static")}
    file = private/(task+".sealed")
    state = sha256()
    gateset = {key:[Risk(key.endswith(".reset")) for _ in H] for key in all_agents}
    physical = private/(task+".rows")
    guarded = {name:[] for name in all_agents}
    with file.open("xb") as f, physical.open("xb") as blocks, (private/(task+".slot")).open("x+b",buffering=0) as slot:
        store = Store(blocks,slot)
        for j in range(TRIALS):
            mu,scale,raw_x = experts(tape.observe(j))
            is_anchor = j%32==31
            x = [augment(r,q) for r,q in zip(raw_x,cache)]
            probes = {name:[] for name in all_agents}
            predicted = {name:[r[k] for r in x] for k,name in enumerate(BASE)}
            hints = {}
            contexts = {m:[] for m in TAGS}
            for tag,model in zip(TAGS,models,strict=True):
                hints[tag] = []
                predicted[tag+".static"] = []
                for static in (False,True):
                    for k,c in enumerate(sides[tag,static]):
                        a = augment(raw_x[k],[]) if static else x[k]
                        credit = sumprod(model[k][:12],a)
                        m = c.observe(a,credit)
                        # No auxiliary measurements or fresh hidden states in either test family.
                        features = [u-.5 for u in a]+m+[0.]*16
                        base = row_score(model[k],features)
                        if static:
                            predicted[tag+".static"].append(clip(base))
                            continue
                        hints[tag].append(credit)
                        z = direction(a,m)
                        contexts[tag].append((features,z))
                        for kind in VARIANTS:
                            name = tag+"."+kind
                            probes[name].append(all_agents[name][k].issue(j,base,z))
            predicted.update({name:[clip(v[0]) for v in rows] for name,rows in probes.items()})
            check(set(vals)==set(predicted),"panel")
            # The digest contains all model coefficients and optimizer state even for failed arms.
            state.update(dump({k:[[a.w,a.gain,a.stats] for a in aa] for k,aa in all_agents.items()}))
            issued,policy = {},{}
            for name,aa in all_agents.items():
                tag = name.split(".")[0]
                ref = tag+".I0"
                issued[name],policy[name] = [],[]
                for k,a in enumerate(aa):
                    control = all_agents[ref][k]
                    risk = gateset[name][k]
                    w,log = risk.propose(j,probes[ref][k][0],probes[name][k][0],control.w,a.w)
                    r = store.issue(shields[k],models[TAGS.index(tag)][k],w,*contexts[tag][k])
                    risk.approve(r)
                    issued[name].append(r)
                    policy[name].append(log)
            digest = store.sync()
            check(all(predicted[m+".I0"]==issued[m+".I0"] for m in TAGS),"reference changed")
            record = [mu,scale,predicted,probes,state.hexdigest(),issued,policy,digest]
            obs = tape.settle(j,record,f)
            y = [squash(v,mu,scale) for v in obs]
            for key,ps in issued.items():
                for gate,p,t in zip(gateset[key],ps,y,strict=True):
                    gate.settle(j,p,t)
                loss = [(p-v)**2 for p,v in zip(ps,y,strict=True)]
                units = [(inverse(p,mu,scale)-v)**2 for p,v in zip(ps,obs,strict=True)]
                guarded[key].append(loss+units)
            for key,ps in predicted.items():
                loss = [(p-v)**2 for p,v in zip(ps,y,strict=True)]
                units = [(inverse(p,mu,scale)-v)**2 for p,v in zip(ps,obs,strict=True)]
                vals[key].append(loss+units)
            for aa in all_agents.values():
                for a,label in zip(aa,y,strict=True):
                    a.settle(j,label,is_anchor)
            for k,label in enumerate(y):
                if not is_anchor:
                    cache[k].append([(v-label)**2 for v in raw_x[k]])
                for tag in TAGS:
                    sides[tag,False][k].err = 0. if is_anchor else label-hints[tag][k]
    readback = tape.close(file)
    mem = {name:anchors(models[TAGS.index(name.split(".")[0])],aa,old) for name,aa in all_agents.items()}
    cost = {name:[a.finish() for a in aa] for name,aa in all_agents.items()}
    terminal = {name:[dict(gain=a.gain,model=sha(dump(a.w)),improver=sha(dump(a.stats)))
                      for a in aa] for name,aa in all_agents.items()}
    for name,rows in cost.items():
        for v in rows:
            check(v["deployed_reads"]==156 and v["anchor_scores"]==4 and v["supervised_scores"]==152
                  and v["raw_revisits"]==19,"supervision")
            if name.endswith(".frozen"):
                check(v["writes"]==v["probe_rows"]==0,"frozen")
            else:
                check(v["writes"]==152 and v["probe_rows"]==608 and v["probe_reads"]==604
                      and v["probe_scores"]==588 and v["stats_updates"]==147,
                      "matched outcome budget")
                if name.split(".")[1] in ("I0","I1","search0","search1"):
                    check(v["grid_scores"]==735 and
                          v["quadratic_evaluations"]+v["grid_evaluations"]==760,
                          "parameter selection budget")
    scores = {k:summary(rows) for k,rows in vals.items()}
    rowinfo = store.report()
    check(rowinfo["rows"]==TRIALS*len(all_agents)*3 and
          sha(raw(physical,rowinfo["bytes"]))==rowinfo["sha256"],"protected row chain")
    new = {k:summary(rows) for k,rows in guarded.items()}
    budgets = {k:[a.finish() for a in aa] for k,aa in gateset.items()}
    tests = acceptance(new,scores,mem)
    return dict(rowinfo=rowinfo,protected=new,risk=budgets,tests=tests,
                receipt=readback,model_chain=state.hexdigest(),scores=scores,old_tasks=mem,
                counts=cost,terminal=terminal,gates=gates(scores,mem))


def prepare(args):
    args.private.mkdir(mode=0o700)
    prior = metadata(OLD)
    models,rules,old,dev = develop(args.energy,args.old,prior)
    checkpoints = args.private/"exchange.json"
    payload = dump(dict(models=models,rules=rules))
    with checkpoints.open("xb") as f:
        check(f.write(payload)==len(payload),"checkpoint")
        f.flush()
        os.fsync(f.fileno())
    saved = json.loads(raw(checkpoints,len(payload)))
    result = json.loads(raw(OLD/"RESULT.json",150000))
    check(dump(saved)==payload and sha(payload)==result["checkpoint_sha256"]
          and dev==result["development"],"historical exchange")
    shields = [Shield([(r[k][0],r[k][1],r[k][3]) for r in old]) for k in range(3)]
    return saved,old,shields,dev,prior,result


def run(args):
    os.umask(0o077)
    start = time.perf_counter()
    cpu = time.process_time()
    saved,old,shields,dev,prior,result = prepare(args)
    payload = dump(saved)
    if args.development:
        feeds = prior["tasks"]
    else:
        data = raw(HERE.parents[2]/"research"/"hcsn_exchange32_20261229"/"INPUTS.json",8192)
        check(sha(data)=="d9587c0ba737779eedab837519088e72a753bf3962aeaf46694bdc6d9513d6ad","new inputs")
        feeds = json.loads(data)["tasks"]
    tasks = {}
    for task,info in feeds.items():
        v = one(task,args.future/(task+".csv"),info,saved["models"],saved["rules"],
                old,args.private,shields)
        check(dump(saved)==payload,"exchange mutation")
        if args.development:
            previous = result["tasks"][task]
            for k in ("model_chain","scores","counts","old_tasks","terminal","gates"):
                check(dump(previous[k])==dump(v[k]),"differing historical result "+k)
        tasks[task] = v
    return dict(schema="hcsn.exchange32.1",checkpoint_sha256=sha(payload),
                development=args.development,min_pivots=[min(v.pivots) for v in shields],
                tasks=tasks,complete_exchange=all(v["tests"]["qualifies"] for v in tasks.values()),
                cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-start,
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                full_model_runs=0,independent_external_issuer=False,online=False)


if __name__ == "__main__":
    print(dump(run(arguments())).decode(),end="")
