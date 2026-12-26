"""Choose a public denominator on development, then audit the precommitted proportions."""
from pathlib import Path
import json
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from stream import prior, digest, quantized, representations, solve, moments, pool, path, effect, compare
from replay import sha, verified, write, check
from intervals import F, sweep, choose, summarize, at, predict, intersection


def build(folder, dom, reference):
    from compact import development
    cols, initial, spec = prior(folder,dom,reference)
    old = json.loads((ROOT/"stream_prior.json").read_bytes())
    check(json.loads(json.dumps(spec))==old[dom], "old model")
    before = json.loads((ROOT/"stream_play.json").read_bytes())[dom]
    selected, data, dev = development(folder/"taudata",dom)
    check(selected==cols and set(dev.teacher)=={0,1,2}, "preparation")
    fitted = {}
    for variant in ("full","restricted"):
        use = data.teacher==2
        if variant=="restricted":
            use &= (data.group%3!=0)
        extra = data.subset(use)
        for name, m in initial.items():
            expected = before[variant][name]
            d = representations(extra, m.u, m.memory)
            g,b = moments(d,extra.y,extra.actions)
            beta = solve(m.base_g+g,m.base_b+b)
            check(expected["beta"] == digest(beta) and expected["added"]==len(d), "final weights")
            fitted[variant+"_"+name] = m, quantized(beta)
    return cols, dev, fitted


def analyze(m, final, batch):
    x = representations(batch, m.u, m.memory).astype(np.int64)
    a,b = x@m.old,x@final
    grid, proof = sweep(a,b,batch.y,batch.teacher,batch.group)
    return a,b,grid,{"cells":len(grid),"digest":proof}


def text(v):
    return list(map(str,v))


def train(dev, models):
    lock, grids = {},{}
    for name,(m,w) in models.items():
        a,b,g,counts = analyze(m,w,dev)
        t = choose(g)
        lock[name] = {**counts,"chosen":str(t), "gains":text(at(g,t)),
                      "valid":summarize(g,"dev"),"pred":digest(predict(a,b,t).astype("<i8"))}
        grids[name] = g
    return lock, grids


def transfer(folder, dom, cols, models, lock, grids):
    from compact import batch, score
    from prefix import load
    raw = load(folder/"taudata", dom, ("score",))
    outcomes = {(t,g,n):bool(v) for t,g,n,v in zip(raw.source,raw.group,raw.trial,raw.success,strict=True)}
    q = batch(raw,cols)
    blocks = [s for s in q.blocks() if outcomes[q.teacher[s.start],q.group[s.start],q.trial[s.start]]]
    previous = json.loads((ROOT/"stream_transfer.json").read_bytes())[dom]
    report = {}
    for name,(m,w) in models.items():
        a,b,g,c = analyze(m,w,q)
        t = F(lock[name]["chosen"])
        p, old = predict(a,b,t), a.argmax(axis=1)
        case,arm = name.split("_")
        ref = previous[case][arm]
        check(score(q,old)==ref["old"] and score(q,b.argmax(axis=1))==ref["new"], "endpoints")
        paired = compare(q,p,old)
        v = at(g,t)
        check(v==tuple(F(paired[k]["exact"]) for k in ("claude","gpt","mini","o4")), "macro")
        paths = [{s.start:path(q.y,y,s) for s in blocks} for y in (old,p)]
        terms = [pool(z.values()) for z in paths]
        check(terms[0]==ref["successful"][0], "trial baseline")
        report[name] = {**c, "chosen":str(t), "gains":text(v),
                        "pass":t>0 and min(v[0]+v[1],v[3])>=0 and v[2]>0,
                        "strict":t>0 and min(v[0],v[1],v[3])>=0 and v[2]>0,
                        "paired":paired, "before_and_after":terms,
                        "prefix":effect(blocks,q.group,paths[1],paths[0]),
                        "possible":summarize(g,"held"), "individual":summarize(g,"strict"),
                        "overlap":intersection(grids[name],g)}
    return report


def main(mode,folder):
    ref = verified(folder)
    from prefix import DOMAINS
    names = ("PLAN.md","intervals.py","study.py","../stream.py","../cell.py","../stream_prior.json",
             "../stream_play.json","../stream_transfer.json","../../greedy/sequence.py",
             "../../memory/history.py","../../paths/replay_paths.py","../../evaluate.py",
             "../../replay.py","../../interaction.py")
    lock = {"sources":{k:sha(HERE/k) for k in names}}
    inputs = {}
    for dom in DOMAINS:
        cols, dev, models = build(folder, dom, ref[dom])
        lock[dom], grid = train(dev,models)
        inputs[dom] = cols, models, lock[dom], grid
        print(dom, {k: round(float(F(u["chosen"])),6) for k,u in lock[dom].items()},flush=True)
    if mode=="train":
        write(folder/"mixture.json",lock)
        return
    check(mode=="evaluate" and lock==json.loads((HERE/"mixture.json").read_bytes()), "selection")
    measure = {"selection":sha(HERE/"mixture.json")}
    for dom in DOMAINS:
        measure[dom] = transfer(folder,dom,*inputs[dom])
        print(dom, [k for k,v in measure[dom].items() if v["pass"]],flush=True)
    write(folder/"mixture_eval.json",measure)


if __name__ == "__main__":
    main(sys.argv[1],Path(sys.argv[2]).resolve())
