"""Single-shard intervention and independently resolved global activation on identical inputs."""
from collections import Counter
from hashlib import sha256
import torch
from ..analytic.compare import grade
from ..compact.score import apply,flags
from ..compact.train import BASES
from ..joint.bank import observe
from ..replay import check,timed,save
from ..scope.evaluate import examples,held
from ..scope.registry import words
from ..scope.score import POS,KEEP
from ..semantic.gate import forward
from ..solve import batch,need
from .route import KEEP as CATEGORIES,global_routes
from .train import HERE,OLD,train,args,read

TIMED = ("sparse",*BASES,"raise")
METHODS = (*TIMED,"member","literal","merged")


def account(train,steps):
    out = {}
    for unit,measured in steps.items():
        parts = Counter()
        for row in train["banks"]:
            parts.update({k:v[unit] for k,v in row.items()})
        common = parts["registration"]+sum(measured[k] for k in ("trunk","gate","tokenize"))
        data = {}
        for m in TIMED:
            fit = parts[m]+(parts["direction"]+parts["affine"] if m=="sparse" else 0.)
            data[m] = dict(fit=fit,apply=measured[m],total=common+fit+measured[m])
        out[unit] = dict(common=common,methods=data,
            faster={k:data["sparse"]["total"]<data[k]["total"] for k in TIMED if k!="sparse"})
    return out


def local(gate,strings):
    picks = [gate.classify(s) for s in strings]
    return (torch.tensor([i if kind in CATEGORIES else -1 for i,kind in picks]),
            torch.tensor([i for i,_ in picks]),
            torch.tensor([i if kind=="literal" else -1 for i,kind in picks]))


def distributed(net,panel,ids,blocks,new):
    active = ids>=0
    failed = torch.zeros_like(active)
    out = panel.original.clone()
    scale = torch.zeros(len(ids))
    for k in sorted({int(j)//32 for j in ids[active]}):
        _,_,cols,models,controls = blocks[k]
        on = (ids//32)==k
        local_ids = torch.where(on,ids%32,-1)
        z,s,bad = apply(net,panel,local_ids,new[k*32:k*32+32],cols,models,controls,"sparse")
        out[on],scale[on],failed[on] = z[on],s,bad[on]
    return out,scale[active],failed


def replay(net,data,ids,cols,record):
    cached,scale,fail = record
    ix = torch.where(ids>=0)[0]
    g = torch.zeros(len(ids),len(cols))
    if len(ix):
        g[ix,ids[ix]] = scale/8.
    full = forward(net,data,g,cols)
    need(torch.equal(full.argmax(1),cached.argmax(1)))
    need(torch.equal(full[ids<0],cached[ids<0]))
    drift = float((full-cached).abs().max())
    need(drift<.005)
    return (full,scale,fail),drift


@torch.no_grad()
def score(folder,lock,assets):
    net,tok,original,blocks,gates,history,patterns,table = assets
    ext,sig = held(folder)
    need(sig==read(OLD/"results.json")["examples"])
    before = {words(s) for groups,seed in history for b in groups
              for rows in examples(b,ext,patterns,table,seed).values() for s,_ in rows}
    keys = {k:set() for k in POS+KEEP}
    exact = {k:set() for k in POS+KEEP}
    merged_cols = torch.cat([b[2] for b in blocks])
    all_new,all_old = (torch.tensor([getattr(c,k) for b in blocks for c in b[0]]) for k in ("new","old"))
    stats = {m:{k:Counter() for k in POS+KEEP} for m in METHODS}
    minimum = {m:None for m in METHODS}
    routing = {k:Counter() for k in POS+KEEP}
    clocks = {u:Counter() for u in ("cpu_ms","wall_ms")}
    def time(k,fn):
        val,t = timed(fn)
        for u,row in clocks.items():
            row[k] += t[u]
        return val
    largest = Counter()
    step = count = 0
    details = []
    for i,(cases,_,cols,models,controls) in enumerate(blocks):
        bank = {m:{k:Counter() for k in POS+KEEP} for m in ("sparse","merged","adam32")}
        new,old = [x[i*32:i*32+32] for x in (all_new,all_old)]
        for k,rows in examples(cases,ext,patterns,table,lock["seed"]).items():
            keys[k].update(words(s) for s,_ in rows)
            exact[k].update(s for s,_ in rows)
            for start in range(0,len(rows),8):
                part = rows[start:start+8]
                text = [s for s,_ in part]
                data = time("tokenize",lambda:batch(tok,text))
                p = time("trunk",lambda:observe(net,data))
                primary,member,literal = time("gate",lambda:local(gates[i],text))
                routes = time("resolve",lambda:global_routes(gates,text))
                merged = torch.tensor([j for j,_ in routes])
                multiple = torch.tensor([q for _,q in routes])>1
                r = routing[k]
                r["multiple"] += int(multiple.sum())
                r["ambiguous"] += int((multiple&(merged<0)).sum())
                r["external"] += int(((merged>=0)&(merged//32!=i)).sum())
                r["lost"] += int(((primary>=0)&(merged<0)).sum())
                r["gained"] += int(((primary<0)&(merged>=0)).sum())
                idx = dict.fromkeys(TIMED,primary)
                idx.update(member=member,literal=literal,merged=merged)
                j = step%len(TIMED)
                step += 1
                values = {}
                for m in (*TIMED[j:],*TIMED[:j],"literal","member"):
                    how = m if m in TIMED else "sparse"
                    values[m] = time(m,lambda:apply(net,p,idx[m],new,cols,models,controls,how))
                values["merged"] = time("merged",lambda:distributed(net,p,merged,blocks,all_new))
                for m,directions in (("sparse",cols),("merged",merged_cols)):
                    values[m],drift = time("recheck_"+m,lambda:replay(net,data,idx[m],directions,values[m]))
                    largest[m] = max(largest[m],drift)
                count += len(text)
                truth = torch.tensor([j for _,j in part])
                for m,(actual,_,bad) in values.items():
                    need(torch.isfinite(actual).all())
                    targets = (truth+32*i,all_new,all_old) if m=="merged" else (truth,new,old)
                    row,low = grade(actual,p.original,idx[m],k,*targets,bad)
                    stats[m][k].update(row)
                    if m in bank:
                        bank[m][k].update(row)
                    if low is not None:
                        minimum[m] = low if minimum[m] is None else min(minimum[m],low)
        check(net,original)
        details.append(bank)
        print("scored",i,bank["sparse"]["near"]["active"],bank["merged"]["near"]["active"],flush=True)
    need(count==6720)
    absolute = {k:flags(v) for k,v in stats.items()}
    quality = flags(stats["sparse"],stats["adam32"])
    summary = dict(absolute=absolute,quality=quality,merged=all(absolute["merged"].values()),
                   eligible=[k for k in BASES if all(absolute[k].values())],
                   qualified=all(quality.values()) and all(q["tables"]["sparse"]["size"]<524288 for q in lock["banks"]))
    positives = exact["registered"]|exact["rewrite"]
    return dict(lock=sha256((HERE/"sealed.json").read_bytes()).hexdigest(),examples=sig,adoptions=0,
                banks=details,rows=stats,summary=summary,minimum=minimum,drift=largest,routing=routing,
                overlap={k:len(z&before) for k,z in keys.items()},checked=count,
                same_text={k:len(exact[k]&positives) for k in KEEP}),clocks


if __name__=="__main__":
    f,m,r,o = args()
    lock,t,assets = train(f,m,r)
    need(lock==read(HERE/"sealed.json"))
    (result,clocks),duration = timed(lambda:score(f,lock,assets))
    save(o/"results.json",result)
    save(o/"time.json",dict(rebuild=t,measured=clocks,duration=duration,account=account(t,clocks)))
    print(result["summary"]["qualified"],result["summary"]["merged"])
