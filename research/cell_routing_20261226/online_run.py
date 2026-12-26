"""Lock stream outcomes before seeing new terminal results."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
from time import process_time_ns as cpu

from ticket_env import runtime,body,need,play,scenario
from ticket_fit import SEEDS
from ticket_online import (HERE,STREAMS,HORIZON,WIDTHS,RULES,METRICS,setup,stream_cases,stream,
                           descriptor,name,check_train,restore,inspect,message,apply_batch)
from ticket_run import FIELDS,bits,complete

TEST = ("id","dev","long","retry")
TRAIN = ("runs","success","questions","sent","trace","model")


def save(dest,n,obj):
    with (dest/n).open("xb") as out:
        out.write(body(obj)+b"\n")


def train(api,dest):
    t = cpu()
    rows,mapper,bench = setup(api)
    elapsed = {"baseline_ns":cpu()-t}
    cases = [stream_cases(j) for j in range(STREAMS)]
    ids = [c.public_key() for group in cases for c in group]
    need(len(set(ids))==len(ids),"duplicate")
    models = {}
    by_schedule = {}
    stamps = {}
    for seed in (*SEEDS,0):
        fixed = bench[seed]
        groups = {}
        used = {}
        for rule in (("none",) if seed==0 else RULES):
            for width in ((1,) if rule=="none" else WIDTHS):
                key = rule+"_"+str(width)
                runs = []
                start = cpu()
                for i,c in enumerate(cases):
                    state,row,ledger = stream(api,c,fixed,mapper,rule,width)
                    desc = descriptor(seed,rule=="linear",state)
                    code = name(desc)
                    need(code not in models or desc==models[code]["state"],"collision")
                    if code not in models:
                        models[code] = dict(state=desc,affected=check_train(rows,desc),
                                            proof=inspect(restore(desc,bench,mapper)))
                    runs.append(row+[code])
                    if rule!="linear":
                        need(apply_batch({},ledger[::-1])==state,"idempotence")
                        need(sum(len(message(m)) for m in ledger)==10*row[0][METRICS.index("coords")],
                             "coordinate payload")
                    if rule=="active":
                        by_schedule[f"{seed}_{width}_{i}"] = [
                            [[j,d] for j,d in sorted(e.items())] for e in ledger]
                used[key] = cpu()-start
                groups[key] = runs
        elapsed[str(seed)] = used
        filename = f"online_sessions_{seed}.json"
        save(dest,filename,groups)
        stamps[filename] = sha256((dest/filename).read_bytes()).hexdigest()
    filename = "online_sources.json"
    save(dest,filename,by_schedule)
    stamps[filename] = sha256((dest/filename).read_bytes()).hexdigest()
    lock = dict(metrics=list(METRICS),fields=list(TRAIN),keys=sorted(mapper.keys),
                models=models,files=stamps,training=sha256(body(ids)).hexdigest())
    save(dest,"online_lock.json",lock)
    save(dest,"online_train_times.json",elapsed)
    print(len(models),len(ids),len(mapper.keys))


def locked(api):
    _,mapper,bench = setup(api)
    lock = json.loads((HERE/"online_lock.json").read_bytes())
    need(sorted(mapper.keys)==lock["keys"],"basis")
    for n,d in lock["files"].items():
        need(Path(n).name==n and n.startswith("online_") and
             sha256((HERE/n).read_bytes()).hexdigest()==d,"training")
    seen = {}
    for code,entry in lock["models"].items():
        need(name(entry["state"])==code,"identity")
        read = restore(entry["state"],bench,mapper)
        need(inspect(read)==entry["proof"],"certificate")
        seen[code] = read
    return seen,lock


def select(read):
    return lambda x:int(read(x).argmax())


def panel_cases(panel):
    need(panel in TEST,"panel")
    return [scenario(panel,50000+i) for i in range(256)]


def evaluate(api,dest,panel):
    t = cpu()
    policies,lock = locked(api)
    cases = panel_cases(panel)
    keys = [c.public_key() for c in cases]
    train = {c.public_key() for i in range(STREAMS) for c in stream_cases(i)}
    need(len(set(keys))==256 and not train.intersection(keys),"overlap")
    report = {}
    times = {}
    for code,read in policies.items():
        t0 = cpu()
        history = sha256()
        hits = []
        tally = Counter()
        for c in cases:
            stat,actions,_ = play(api,c,select(read))
            tally.update(stat)
            hits.append(stat["success"])
            history.update(body([actions,complete(stat)]))
        need(tally["outside"]==0,"bad mutation")
        if lock["models"][code]["proof"]["strict"]:
            need(tally["success"]==len(keys),"soundness")
        report[code] = [complete(tally),bits(hits),history.hexdigest()]
        times[code] = cpu()-t0
    result = dict(ids=sha256(body(keys)).hexdigest(),fields=list(FIELDS),summary=report)
    save(dest,"online_"+panel+".json",result)
    save(dest,"online_"+panel+"_cost.json",dict(total=cpu()-t,policies=times))
    print(panel,len(report),sorted(Counter(v[0][1] for v in report.values()).items()))


def main(src,dest,mode):
    dest.mkdir(mode=0o700)
    api = runtime(src)
    if mode=="train":
        train(api,dest)
    else:
        evaluate(api,dest,mode)


if __name__=="__main__":
    main(sys.argv[1],Path(sys.argv[2]),sys.argv[3])
