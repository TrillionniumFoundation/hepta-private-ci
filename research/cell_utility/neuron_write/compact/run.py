"""Retest all held inputs after rebuilding the exact enrollment."""
from collections import Counter
from hashlib import sha256
import torch
from ..analytic.compare import grade
from ..joint.bank import observe
from ..replay import check,timed,save
from ..scope.evaluate import examples,held
from ..scope.registry import words
from ..scope.score import POS,KEEP
from ..semantic.gate import forward
from ..solve import batch,need
from .train import HERE,OLD,args,train,read,ALL,BASES
from .score import apply,flags,account


@torch.no_grad()
def score(folder,lock,assets):
    net,tok,base,banks,history,patterns,table = assets
    ext,signature = held(folder)
    need(signature==read(OLD/"results.json")["examples"])
    prior = {words(s) for blocks,seed in history for block in blocks
             for pairs in examples(block,ext,patterns,table,seed).values() for s,_ in pairs}
    groups = {k:set() for k in POS+KEEP}
    steps = {u:Counter() for u in ("cpu_ms","wall_ms")}
    def charge(name,fn):
        val,clock = timed(fn)
        for u in steps:
            steps[u][name] += clock[u]
        return val
    totals = {m:{k:Counter() for k in POS+KEEP} for m in ALL}
    minimum = {m:None for m in ALL}
    count = step = 0
    drift = 0.
    details = []
    for i,(cases,gate,main,models,series) in enumerate(banks):
        stats = {m:{k:Counter() for k in POS+KEEP} for m in ALL}
        new,old = (torch.tensor([getattr(c,k) for c in cases]) for k in ("new","old"))
        for kind,rows in examples(cases,ext,patterns,table,lock["seed"]).items():
            groups[kind].update(words(s) for s,_ in rows)
            for offset in range(0,len(rows),8):
                part = rows[offset:offset+8]
                text = [s for s,_ in part]
                data = charge("tokens",lambda:batch(tok,text))
                panel = charge("trunk",lambda:observe(net,data))
                ids = charge("gate",lambda:torch.tensor([gate.predict(s)["member"] for s in text]))
                active = ids>=0
                before = panel.original
                j = step%len(ALL)
                step += 1
                collected = {}
                for m in ALL[j:]+ALL[:j]:
                    collected[m] = charge(m,lambda:apply(net,panel,ids,new,main,models,series,m))
                cached,scale,fail = collected["sparse"]
                g = torch.zeros(len(ids),len(new))
                if scale is not None:
                    g[torch.where(active)[0],ids[active]] = scale/8.
                full = charge("actual",lambda:forward(net,data,g,main))
                drift = max(drift,float((full-cached).abs().max()))
                need(torch.equal(full.argmax(1),cached.argmax(1)) and drift<.005)
                need(torch.equal(full[~active],before[~active]))
                count += len(ids)
                truth = torch.tensor([t for _,t in part])
                for m,(out,_,failed) in collected.items():
                    actual = full if m=="sparse" else out
                    need(torch.isfinite(actual).all())
                    row,low = grade(actual,before,ids,kind,truth,new,old,failed)
                    stats[m][kind].update(row)
                    totals[m][kind].update(row)
                    if low is not None:
                        minimum[m] = low if minimum[m] is None else min(minimum[m],low)
        check(net,base)
        detail = dict(primary=flags(stats["sparse"],stats["adam32"]),rows=stats["sparse"],
                      controls={k:flags(stats[k]) for k in ALL})
        details.append(detail)
        print("scored",i,all(detail["primary"].values()),flush=True)
    quality = {k:flags(v) for k,v in totals.items()}
    primary = flags(totals["sparse"],totals["adam32"])
    small = all(v["tables"]["sparse"]["size"]<512*1024 for v in lock["banks"])
    eligible = [k for k in BASES if all(quality[k].values())]
    complete = all(primary.values()) and small
    info = dict(complete=complete,small=small,primary=primary,absolute=quality,eligible=eligible)
    return dict(lock=sha256((HERE/"sealed.json").read_bytes()).hexdigest(),examples=signature,checked=count,
                drift=drift,summary=info,minimum=minimum,rows=totals,banks=details,adoptions=0,
                unique={k:len(g) for k,g in groups.items()},overlap={k:len(g&prior) for k,g in groups.items()}),steps


if __name__=="__main__":
    f,m,r,o = args()
    lock,clocks,assets = train(f,m,r)
    need(lock==read(HERE/"sealed.json"))
    (report,steps),duration = timed(lambda:score(f,lock,assets))
    costs = account(clocks,steps)
    save(o/"results.json",report)
    save(o/"time.json",dict(rebuild=clocks,steps=steps,score=duration,account=costs))
    print(report["summary"]["complete"],report["summary"]["eligible"],costs["cpu_ms"]["faster"])
