"""Locked paired trial. No validation-dependent changes to the editor or to its weights."""
from hashlib import sha1,sha256
from pathlib import Path
import json,sys
import numpy as np
from . import peer_editor as p, massive_eval as e, massive_cell as m
from .scale_replay import require

HERE=m.HERE
N=e.N
FILES={"en":("en-US",139770,"6b34e41f7e9a514b205b796bfaddf916e1111001"),
       "zh":("zh-CN",148247,"44e583063a3c67cc3afa1b44fe78f06272bd17bd"),
       "es":("es-ES",162718,"f6699b2192cd0b86dc24f7f2c2b606220c3ee03e"),
       "fr":("fr-FR",166526,"0141f4ff2ac424fce8c4cd9358911361404117b2")}


def inputs(folder,lang):
    import pyarrow.parquet as pq
    loc,size,blob=FILES[lang]
    path=folder/(loc+".parquet")
    raw=path.read_bytes()
    require(len(raw)==size and sha1(b"blob "+str(size).encode()+b"\0"+raw).hexdigest()==blob,"release mismatch")
    cols=pq.read_table(path,columns=["id","utt","intent","locale"])
    names=json.loads(cols.schema.metadata[b"huggingface"])["info"]["features"]["intent"]["names"]
    require(len(set(names))==N and set(names)==set(m.ORDER),"label correspondence")
    require(set(cols.column("locale").to_pylist())=={loc},"locale")
    ids=cols.column("id").to_pylist()
    require(len(ids)==len(set(ids)) and len(ids)>0,"nonunique ID")
    texts=cols.column("utt").to_pylist()
    truth=cols.column("intent").to_pylist()
    perm=sorted(range(len(ids)),key=lambda i:sha256(("multilingual-v1/"+str(ids[i])).encode()).digest())
    return [ids[i] for i in perm],[texts[i] for i in perm],(truth,names,perm),sha256(raw).hexdigest()


def versions(original,plan):
    require(m.c.fingerprint(original)==plan["parent"],"parent")
    yield "baseline",original
    for arm in ("proposals","audited"):
        w=original
        for j,entry in enumerate(plan[arm]["log"],1):
            w=p.advance(w,entry)
            if arm=="audited":
                receipt=plan["commits"][j-1]
                require(receipt["h"]==m.c.fingerprint(w) and
                        receipt["parent"]==receipt["restored"] and
                        receipt["child"]==receipt["replay"] and
                        receipt["child"]!=receipt["parent"] and receipt["maximum"]<.25,"transaction")
                yield str(j),w
        require(m.c.fingerprint(w)==plan[arm]["weights"],"arm")
        yield arm,w


def infer(rows,versions):
    seal={}
    outputs={}
    for tag,w in versions:
        z,answers,hints=p.signals(rows,w)
        winners=np.argsort(-z,kind="stable")[:,:2]
        via_vm=np.array([m.c.pick((int(a),int(v[a]),int(v[b])),m.c.MAIN)
                         for v,(a,b) in zip(z,winners,strict=True)])
        require(np.array_equal(answers,via_vm),"HIA mismatch")
        outputs[tag]=via_vm
        if tag=="baseline":
            recommendations=hints
            outputs["replace"]=np.where(hints>=0,hints,via_vm)
        seal[tag]=dict(scores=m.c.fingerprint(z),weights=m.c.fingerprint(w))
    for label,v in outputs.items():
        seal.setdefault(label,{})["predictions"]=m.c.fingerprint(v)
    print("seal",sha256(json.dumps(seal,sort_keys=True).encode()).hexdigest(),file=sys.stderr,flush=True)
    return outputs,recommendations,seal


def outcome(pred,y):
    return dict(total=e.tally(y,pred),per={k:e.tally(y[j::4],pred[j::4]) for j,k in enumerate(m.LANG)},
                joint=int((pred==y).reshape(-1,4).all(axis=1).sum()))


def diff(a,b,y):
    return dict(changed=int((a!=b).sum()),gain=int(((a!=y)&(b==y)).sum()),
                loss=int(((a==y)&(b!=y)).sum()),
                extra_wrong=int(((b!=y)&(b>=0)).sum()-((a!=y)&(a>=0)).sum()),
                pairs=np.bincount(((b==y).astype(int)-(a==y)).reshape(-1,4).sum(axis=1)+4,
                                  minlength=9).tolist())


def evaluate(sealed,y,plan):
    outputs,hints,digest=sealed
    base=outputs["baseline"]
    chosen=outputs["audited"]
    idx=(hints>=0)&(hints!=base)
    x=int((idx&(base==y)).sum())
    y0=int((idx&(hints!=y)&(base!=y)).sum())
    z=int((idx&(hints==y)).sum())
    require(x+y0+z==idx.sum(),"advice")
    score={tag:outcome(v,y) for tag,v in outputs.items()}
    step={}
    prev=base
    for j in range(plan["audited"]["accepted"]):
        tag=str(j+1)
        step[tag]=diff(prev,outputs[tag],y)
        prev=outputs[tag]
    require(np.array_equal(prev,chosen),"terminal")
    b=score["baseline"]
    a=score["audited"]
    gates=dict(transactions=len(step)>=3,correct=a["total"]["correct"]>b["total"]["correct"],
               each=all(a["per"][k]["correct"]>=b["per"][k]["correct"] for k in m.LANG),
               wrong=a["total"]["wrong"]<=b["total"]["wrong"],joint=a["joint"]>=b["joint"],
               better_than_proposal=a["total"]["correct"]>score["proposals"]["total"]["correct"])
    return dict(groups=len(y)//4,seal=digest,score=score,individual=step,
               against_parent={tag:diff(base,outputs[tag],y) for tag in ("replace","proposals","audited")},
               teacher=dict(harm=x,lateral_wrong=y0,gain=z),gates=gates,passed=all(gates.values()))


def run(dev,held,folder,vm):
    lock=HERE/"PEER_FROZEN.sha256"
    for line in lock.read_text().splitlines():
        pin,f=line.split()
        require(sha256((HERE/f).read_bytes()).hexdigest()==pin,"changed "+f)
    plan=json.loads((HERE/"peer_plan.json").read_bytes())
    require(e.lock(vm)==plan["source_lock"],"initial protocol")
    w=e.physical(folder)
    ids,a,ta=p.corpus(dev,e.inputs)
    for arm in ("audited","proposals"):
        require(p.build(a,w,arm=="audited")==plan[arm],"regenerate")
    models=list(versions(w,plan))
    require(len(plan["commits"])==plan["audited"]["accepted"],"receipt count")
    idx,b,tb=p.corpus(held,inputs)
    require(set(ids).isdisjoint(idx),"ID leakage")
    repeated={}
    hashes={}
    for k in m.LANG:
        prior={m.normalize(k,s) for s in e.inputs(dev,k)[1]}
        _,text,_,hashes[k]=inputs(held,k)
        repeated[k]=sum(m.normalize(k,s) in prior for s in text)
    m.c.allow.cache_clear()
    results=[infer(rows,models) for rows in (a,b)]
    return dict(frozen=sha256(lock.read_bytes()).hexdigest(),calls=m.c.allow.cache_info().misses,
                normalized_overlap=repeated,sources=hashes,overlap_ids=0,
                development=evaluate(results[0],p.gold(ta),plan),
                reserved=evaluate(results[1],p.gold(tb),plan),production=False,device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(*(Path(x) for x in sys.argv[1:])),sort_keys=True,indent=1))
