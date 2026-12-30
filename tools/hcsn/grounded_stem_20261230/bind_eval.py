"""Test one frozen edit policy on the final temporal batch and dropped-task folds."""
import json,sys
from hashlib import sha1,sha256
from pathlib import Path
import numpy as np
from . import bind_cell as b, peer_editor as p, peer_eval as r, massive_cell as m, massive_eval as e
from . import peer_post
from .scale_replay import require

HERE=m.HERE
N=e.N
FILES={"en":("en-US",676404,"e2c3fb9286f5da70cb79fc803ca929e48d8f6f3d"),
       "zh":("zh-CN",726913,"3d82179063f8d5de8b688ec0a7fb57c9a9ddf4cb"),
       "es":("es-ES",806437,"a299d6a7177482b9acb3b5d665ac6a4313ac90a1"),
       "fr":("fr-FR",827944,"eccf62b5b915f75c93f995f0cd876aaee8c9524c")}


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


def hia(z):
    aa=np.argsort(-z,kind="stable")[:,:2]
    out=np.array([m.c.pick((int(i),int(v[i]),int(v[j])),m.c.MAIN) for v,(i,j) in zip(z,aa,strict=True)],dtype=int)
    require(np.array_equal(out,p.choose(z)),"HIA disagreement")
    return out


def infer(d,w,cfg):
    z=d["z"]
    event=d["event"]
    require(len(z)==len(d["rows"])==len(event),"shapes")
    use=event>=0
    seals={}
    output={}
    for k,a in cfg.items():
        table=b.tensor(w,a)
        scores=z.copy()
        scores[use]+=table[946+event[use]]
        ref=z.copy()
        for u in np.flatnonzero(use):
            addr=int(event[u])
            f,j=addr//3%3,addr%3
            for pos,cls in enumerate(b.INDEX[f]):
                ref[u,cls]+=a[j] if j==pos else -(a[j]//2)
        require(np.array_equal(scores,ref),"direct scorer")
        decisions=hia(scores)
        seals[k]=dict(alpha=a,table=m.c.fingerprint(table),scores=m.c.fingerprint(scores),
                     decisions=m.c.fingerprint(decisions),positions=int(scores.size))
        output[k]=decisions
    require(np.array_equal(output["parent"],d["base"]),"parent")
    delta=np.stack([(output["op"+str(j)]!=d["base"]) for j in range(3)])
    require((delta.sum(axis=0)<=1).all(),"interaction")
    require(np.array_equal(np.where(delta.any(axis=0),
            np.choose(delta.argmax(axis=0),[output["op"+str(j)] for j in range(3)]),d["base"]),
            output["main"]),"joint response")
    print(sha256(json.dumps(seals,sort_keys=True).encode()).hexdigest(),file=sys.stderr,flush=True)
    return seals,output


def configs(plan):
    cfg={k:arm["alpha"] for k,arm in plan["settings"].items()}
    for j,commit in enumerate(plan["writes"]["steps"]):
        a=cfg["main"]
        require(commit["prefix"]==a[:j+1]+[0]*(2-j),"path")
        cfg["step"+str(j)]=commit["prefix"]
        cfg["op"+str(j)]=[x if i==j else 0 for i,x in enumerate(a)]
    return cfg


def utility(t):
    return t["correct"]-6*t["wrong"]


def summary(y,a,old):
    return dict(tally=e.tally(y,a),flow=peer_post.transitions(old,a,y),count=len(y))


def report(outputs,y,keep,plan):
    old=outputs["parent"]
    outside=keep&~np.isin(y,b.INDEX.ravel())
    domains={}
    for j,k in enumerate(b.TASKS):
        inside=keep&np.isin(y,b.INDEX[j])
        domains[k]={key:summary(y[inside],outputs[key][inside],old[inside])
                    for key in ("parent","main","hand","strong","feedback",k)}
    details={}
    for key,v in outputs.items():
        a=r.outcome(v[keep],y[keep])
        details[key]=dict(**a,flow=peer_post.transitions(old[keep],v[keep],y[keep]),
                          outside=e.tally(y[outside],v[outside]))
    a,o=details["main"],details["parent"]
    gates=dict(changes=sum(x["changed"]>0 for x in plan["writes"]["steps"])==3,
        correct=a["total"]["correct"]>o["total"]["correct"],wrong=a["total"]["wrong"]<=o["total"]["wrong"],
        each=all(a["per"][k]["correct"]>=o["per"][k]["correct"] for k in m.LANG),joint=a["joint"]>o["joint"],
        controls=all(utility(a["total"])>utility(details[k]["total"]) for k in ("hand","strong","loose","rotated")),
        other=a["outside"]["wrong"]<=o["outside"]["wrong"],
        folds=all(utility(domains[k][k]["tally"])>utility(domains[k]["parent"]["tally"]) and
                  details[k]["outside"]["wrong"]<=o["outside"]["wrong"] for k in b.TASKS))
    return dict(total=int(keep.sum()),scores=details,folds=domains,gates=gates,pass_all=all(gates.values()))


def lock(vm):
    for f in ("BIND_FROZEN.sha256","PEER_FROZEN.sha256"):
        for line in (HERE/f).read_text().splitlines():
            h,name=line.split()
            require(sha256((HERE/name).read_bytes()).hexdigest()==h,"changed "+name)
    require(e.lock(vm)==json.loads((HERE/"peer_plan.json").read_bytes())["source_lock"],"old lock")
    return sha256((HERE/"BIND_FROZEN.sha256").read_bytes()).hexdigest()


def run(dev,audit,held,folder,vm):
    stamp=lock(vm)
    w=e.physical(folder)
    plan=json.loads((HERE/"bind_plan.json").read_bytes())
    ds,labels=zip(b.source(dev,e.inputs,w),b.source(audit,r.inputs,w),strict=True)
    require(plan["settings"]==b.choices(ds,[p.gold(y) for y in labels]),"prior choices")
    d,y=b.source(held,inputs,w)
    require(all(set(d["ids"]).isdisjoint(q["ids"]) for q in ds),"ID overlap")
    fresh=np.ones(len(d["ids"]),bool)
    files={}
    for k in m.LANG:
        past={m.normalize(k,s) for read,path in ((e.inputs,dev),(r.inputs,audit)) for s in read(path,k)[1]}
        _,texts,_,h=inputs(held,k)
        dup=np.array([m.normalize(k,s) in past for s in texts])
        fresh&=~dup
        files[k]=dict(digest=h,repeated=int(dup.sum()))
    m.c.allow.cache_clear()
    seals,outputs=infer(d,w,configs(plan))
    for j,row in enumerate(plan["writes"]["steps"]):
        require(seals["step"+str(j)]["table"]==row["logical"],"not read back")
    truth=p.gold(y)
    return dict(frozen=stamp,sources=files,calls=m.c.allow.cache_info().misses,seals=seals,
                hits=np.bincount(d["event"]+1,minlength=37).tolist(),production=False,device_actions=0,
                all=report(outputs,truth,np.ones(len(truth),bool),plan),
                fresh=report(outputs,truth,np.repeat(fresh,4),plan))


if __name__=="__main__":
    print(json.dumps(run(*(Path(v) for v in sys.argv[1:])),sort_keys=True))
