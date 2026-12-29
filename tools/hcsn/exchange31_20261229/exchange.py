"""Frozen M/I exchange on two independently reset task streams."""
import argparse
from collections import deque
from hashlib import sha256
import json
from math import sqrt, sumprod
import os
from pathlib import Path
import resource
import time

from family import Context, TRIALS, Tape, augment, experts
from linear import Agent, H, VARIANTS, check, clip, direction, dot, mean, ridge_stats, squash
from source import develop, dump, metadata, raw, row_score, sha

TOL = 1e-10
BASE = ("last","mean144","day","week","fourweek","level","own","shared","ar","var","leader","fast")
CONTROL = ("frozen","reset","cold","fixed","fixed1","search0","search1","static")
TAGS = ("M0","M1")
HERE = Path(__file__).resolve().parent


def inputs():
    cli = argparse.ArgumentParser()
    for opt in ("old","energy","future","docs","private"):
        cli.add_argument("--"+opt, type=Path, required=True)
    return cli.parse_args()


def manifest(docs):
    names = ["linear.py","source.py","family.py","exchange.py","test_exchange.py"]
    versions = {k:sha(raw(HERE/k,60000)) for k in names}
    versions.update({k:sha(raw(docs/k,30000)) for k in ["INPUTS.json","PLAN_ZH.md"]})
    return versions


def panel(rules):
    def agent(kind,k):
        if kind in ("cold","fixed","frozen"):
            return Agent(kind,ridge_stats())
        idx = 0 if kind in ("I0","search0") else 1
        source = "search1" if kind.startswith("search") else "I1"
        return Agent(kind,rules[idx][source][k])
    return {m+"."+kind:[agent(kind,k) for k in range(3)]
            for m in TAGS for kind in VARIANTS}


def anchors(model,arm,old):
    baseline = [[] for _ in H]
    physical = [[] for _ in H]
    edited = [[] for _ in H]
    worst = [0.]*3
    for row in old:
        for k,(features,z,y,source) in enumerate(row):
            held = row_score(model[k],features)
            b = (clip(held)-y)**2
            p = (clip(dot(held,arm[k].w,z))-y)**2
            arm[k].costs["raw_revisits"] += 1
            baseline[k].append(b)
            edited[k].append(p)
            physical[k].append((source-y)**2)
            worst[k] = max(worst[k],p-b)
    b,v,p = [[mean(t) for t in a] for a in (baseline,edited,physical)]
    return dict(held=b,current=v,original_physical=p,peak_positive_gap=worst,
                within_two_percent=all(x<=1.02*y+1e-15 for x,y in zip(v,b)),
                within_original_two_percent=all(x<=1.02*y+1e-15 for x,y in zip(v,p)),
                no_point_degraded=max(worst)<=TOL)


def summary(records):
    def reduce(rows):
        v = [mean(x) for x in zip(*[r[:3] for r in rows],strict=True)]
        return [*v,mean(v)]
    return dict(full=reduce(records),first=reduce(records[:32]),after=reduce(records[32:]),
                rmse=[sqrt(mean(x)) for x in zip(*[r[3:] for r in records],strict=True)])


def inverse(x,mu,s):
    w = 2*x-1
    return mu+s*w/(1-abs(w))


def gates(scores,mem):
    def test(x,y):
        return all(a+TOL<b for a,b in zip(scores[x]["full"],scores[y]["full"],strict=True))
    result = {}
    for tag in TAGS:
        target = tag+".I1"
        arms = {k:test(target,tag+"."+k) for k in ("I0",*CONTROL)}
        simple = {k:test(target,k) for k in BASE}
        early = {k:scores[target]["first"][3]+TOL < scores[tag+"."+k]["first"][3]
                 for k in ("I0","search1","frozen")}
        result[tag] = dict(comparisons=arms, simple=simple, early=early,
            primary=all(arms.values()), retention=mem[target]["within_two_percent"],
            original_retention=mem[target]["within_original_two_percent"])
    result["joint"] = test("M1.I1","M0.I0")
    result["qualifies"] = (result["joint"] and
        all(result[t]["primary"] and all(result[t]["early"].values()) and result[t]["retention"] and result[t]["original_retention"]
            for t in TAGS))
    return result


def one(task,path,meta,models,rules,old,private):
    tape = Tape(path,meta)
    cache = [deque(maxlen=28) for h in H]
    sides = {(m,v):[Context() for h in H] for m in TAGS for v in (False,True)}
    all_agents = panel(rules)
    vals = {k:[] for k in (*BASE,*all_agents,"M0.static","M1.static")}
    file = private/(task+".sealed")
    state = sha256()
    with file.open("xb") as f:
        for j in range(TRIALS):
            mu,scale,raw_x = experts(tape.observe(j))
            is_anchor = j%32==31
            x = [augment(r,q) for r,q in zip(raw_x,cache)]
            probes = {name:[] for name in all_agents}
            predicted = {name:[r[k] for r in x] for k,name in enumerate(BASE)}
            hints = {}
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
                        for kind in VARIANTS:
                            name = tag+"."+kind
                            probes[name].append(all_agents[name][k].issue(j,base,z))
            predicted.update({name:[clip(v[0]) for v in rows] for name,rows in probes.items()})
            check(set(vals)==set(predicted),"panel")
            # The digest contains all model coefficients and optimizer state even for failed arms.
            state.update(dump({k:[[a.w,a.gain,a.stats] for a in aa] for k,aa in all_agents.items()}))
            obs = tape.settle(j,[mu,scale,predicted,probes,state.hexdigest()],f)
            y = [squash(v,mu,scale) for v in obs]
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
    return dict(receipt=readback,model_chain=state.hexdigest(),scores=scores,old_tasks=mem,
                counts=cost,terminal=terminal,gates=gates(scores,mem))


def run(args):
    os.umask(0o077)
    start = time.perf_counter()
    cpu = time.process_time()
    meta = metadata(args.docs)
    identity = manifest(args.docs)
    args.private.mkdir(mode=0o700)
    models,rules,old,dev = develop(args.energy,args.old,meta)
    # Explicitly persist and reload the four exchangeable inputs before opening future task files.
    checkpoints = args.private/"exchange.json"
    payload = dump(dict(models=models,rules=rules))
    with checkpoints.open("xb") as f:
        check(f.write(payload)==len(payload),"checkpoint")
        f.flush()
        os.fsync(f.fileno())
    readback = raw(checkpoints,len(payload))
    check(payload==readback,"checkpoint replay")
    saved = json.loads(readback)
    tasks = {}
    for task in ("server","mentions"):
        tasks[task] = one(task,args.future/(task+".csv"),meta["tasks"][task],
                          saved["models"],saved["rules"],old,args.private)
        check(dump(saved)==payload,"exchange mutation")
    return dict(schema="hcsn.exchange31.1",implementation=identity,
                development=dev, checkpoint_sha256=sha(payload),tasks=tasks,
                complete_exchange=all(v["gates"]["qualifies"] for v in tasks.values()),
                cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-start,
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                full_model_runs=0,independent_external_issuer=False,online=False)


if __name__ == "__main__":
    try:
        print(dump(run(inputs())).decode(),end="")
    except (ValueError,OSError,TypeError,KeyError,IndexError,ArithmeticError) as err:
        raise SystemExit("exchange rejected ("+type(err).__name__+")") from None
