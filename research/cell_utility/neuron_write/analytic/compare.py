"""No scoring text is used by train. All outputs are determined before consulting each label."""
from collections import Counter,defaultdict
from hashlib import sha256
import json

import torch

from ..joint.bank import observe
from ..locality.radial import gap
from ..replay import check,save,timed
from ..scope.evaluate import examples,held
from ..scope.registry import words
from ..scope.score import POS,KEEP,tally
from ..semantic.gate import forward
from ..solve import batch,need
from .enroll import HERE,OLD,args,train
from .score import METHODS,outputs,qualify,cost

GATES = ("member","strict")


def fresh_rows():
    return {k:{m:{s:Counter() for s in POS+KEEP} for m in METHODS} for k in GATES}


def check_panel(panel):
    flags = qualify(panel)
    return dict(flags=flags,complete=all(flags.values()))


def grade(out,raw,ids,group,truth,new,old,failed):
    use = ids>=0
    a = tally(out,raw,ids,group,truth,new,old)
    distances = gap(out[use].double(),new[ids[use]])
    a.update(short=int((distances<1-1.e-10).sum()),failed=int((use&failed).sum()))
    return a,float(distances.min()) if use.any() else None


@torch.no_grad()
def run(folder,lock,assets):
    net,snapshot,tok,banks,prior,patterns,table = assets
    ext,signature = held(folder)
    need(signature==json.loads((OLD/"results.json").read_bytes())["examples"])
    oldseed = json.loads((OLD/"sealed.json").read_bytes())["seed"]
    previous = set()
    for cases in prior:
        for part in examples(cases,ext,patterns,table,oldseed).values():
            previous.update(words(text) for text,_ in part)
    totals = fresh_rows()
    banks_summary = []
    groups = defaultdict(set)
    minimum = {k:None for k in METHODS}
    clocks = Counter()
    drift = 0.
    verified = 0
    step = 0
    def time(name,fn):
        out,clock = timed(fn)
        clocks[name] += clock["cpu_ms"]
        return out
    for num,(cases,gate,main,control,analytic) in enumerate(banks):
        stats = fresh_rows()
        new = torch.tensor([q.new for q in cases])
        old = torch.tensor([q.old for q in cases])
        for kind,rows in examples(cases,ext,patterns,table,lock["seed"]).items():
            groups[kind].update(words(text) for text,_ in rows)
            for start in range(0,len(rows),8):
                q = rows[start:start+8]
                texts = [t for t,_ in q]
                x = time("tokenize",lambda:batch(tok,texts))
                need(x["input_ids"].shape[1]<=net.config.max_position_embeddings)
                p = time("trunk",lambda:observe(net,x))
                routes = time("lexical",lambda:[gate.predict(text) for text in texts])
                member,strict = (torch.tensor([v[k] for v in routes]) for k in GATES)
                need(((strict==-1)|(strict==member)).all())
                k = step%len(METHODS)
                order = METHODS[k:]+METHODS[:k]
                step += 1
                (packed,g,failed),wall = timed(lambda:outputs(net,p,member,new,main,control,analytic,time,order))
                clocks["compare_all"] += wall["cpu_ms"]
                full = time("actual",lambda:forward(net,x,g,main))
                raw = p.original
                used = member>=0
                cached = packed.get("analytic",raw)
                drift = max(drift,float((full-cached).abs().max()))
                need(drift<.005 and torch.equal(full.argmax(1),cached.argmax(1)))
                need(torch.equal(full[~used],raw[~used]))
                verified += len(q)
                truth = torch.tensor([i for _,i in q])
                for m in METHODS:
                    z = packed.get(m,raw)
                    alt = raw.clone().to(z.dtype)
                    alt[strict>=0] = z[strict>=0]
                    actual = full if m=="analytic" else z
                    for method,out,ids in (("member",actual,member),("strict",alt,strict)):
                        vals,smallest = grade(out,raw,ids,kind,truth,new,old,
                                              failed if m=="analytic" else torch.zeros_like(failed))
                        if smallest is not None and method=="member":
                            minimum[m] = smallest if minimum[m] is None else min(minimum[m],smallest)
                        stats[method][m][kind].update(vals)
        for method in stats:
            for m in METHODS:
                for k in POS+KEEP:
                    totals[method][m][k].update(stats[method][m][k])
        summary = {}
        for name,d in stats.items():
            summary[name] = dict(check_panel(d),main=d["analytic"],
                                 adam={k:v["hits" if k in POS else "kept"] for k,v in d["adam"].items()})
        banks_summary.append(summary)
        check(net,snapshot)
        print("scored",num,summary["member"]["complete"],drift,flush=True)
    flags = {k:check_panel(v) for k,v in totals.items()}
    identity = sha256((HERE/"sealed.json").read_bytes()).hexdigest()
    positive = groups["registered"]|groups["rewrite"]
    overlaps = {k:len(group & previous) for k,group in groups.items()}
    collisions = {k:len(groups[k]&positive) for k in KEEP}
    unique = {k:len(group) for k,group in groups.items()}
    return dict(lock=identity,examples=signature,drift=drift,checked=verified,summary=flags,
                banks=banks_summary,rows=totals,minimum=minimum,overlap=overlaps,
                unique=unique,collisions=collisions,adoptions=0),clocks


if __name__=="__main__":
    a,m,r,o = args()
    saved,training,assets = train(a,m,r)
    need(saved==json.loads((HERE/"sealed.json").read_bytes()))
    (data,steps),total = timed(lambda:run(a,saved,assets))
    costs = cost(training,steps)
    save(o/"results.json",data)
    save(o/"time.json",dict(rebuild=training,cpu_ms=steps,score=total,account=costs))
    print(data["summary"],costs["totals"])
