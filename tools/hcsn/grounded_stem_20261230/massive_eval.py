"""A frozen test-only client for MASSIVE. No dataset scripts, raw text or individual records in reports."""
from hashlib import sha1,sha256
from collections import Counter
from pathlib import Path
import json, sys
import numpy as np
from . import massive_cell as m, intent_attention as att
from .scale_replay import require

HERE=m.HERE
REV="ed58ac423a2f4121720918bf5301577edce4ffd3"
FILES={"en":("en-US",191261,"55fc1cc12796cd78f0af9d511050c7f4bc0e4430"),
       "zh":("zh-CN",201108,"45149a3da52dbad9630ed20b1e095c4b24e9d406"),
       "es":("es-ES",222136,"1aa8f307064c0d24707e52fc7d870edf3f597f25"),
       "fr":("fr-FR",228331,"0a9ea37b6eddd5bd1025c812e449a7858fcc4f10")}
N=len(m.ORDER)


def lock(vm):
    for name,root in (("MASSIVE_FROZEN.sha256",HERE),("INTENT_FROZEN.sha256",HERE),
                      ("ROLE_INTENT_FROZEN.sha256",HERE),("hia-vm-sources.sha256",vm)):
        for line in (HERE/name).read_text().splitlines():
            pin,f=line.split()
            require(sha256((root/f).read_bytes()).hexdigest()==pin,"modified "+f)
    return sha256((HERE/"MASSIVE_FROZEN.sha256").read_bytes()).hexdigest()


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


def physical(folder):
    proof=json.loads((HERE/"massive_readback.json").read_bytes())
    blocks=[]
    for s in m.SCALES:
        a=np.load(folder/(s+".npy"),allow_pickle=False)
        observed=json.loads((folder/(s+".json")).read_bytes())
        require(observed==proof[s] and observed["restored"]==observed["origin"] and
            observed["edited"]==observed["replayed"] and observed["actions"]["count"]==129 and
            observed["max_error"]<.25 and not observed["cross_nonzero"] and
            a.dtype==np.int64 and a.shape==(946,N) and m.c.fingerprint(a)==observed["block"],"physical input")
        blocks.append(a)
    require(all(np.array_equal(x,blocks[0]) for x in blocks),"different scale outputs")
    return blocks[0]


def predict(lang,texts,active_table):
    features,w=m.content()
    rules=m.Matcher(features)
    padded=np.pad(w,((0,0),(0,150-N)))
    answers={k:[] for k in ("main","short","forced","symbolic","attention")}
    full={k:sha256() for k in ("main","symbolic","attention","short")}
    hits=Counter()
    for text in texts:
        ids=rules.active(lang,text)
        hits[len(ids)]+=1
        short=[i for i in ids if i in rules.short]
        score=dict(main=active_table[ids].sum(axis=0),short=active_table[short].sum(axis=0),
                   symbolic=w[ids].sum(axis=0),attention=att.scores(padded,ids)[:N])
        for mode,x in score.items():
            full[mode].update(x.astype("<i8").tobytes())
            i,j=np.argsort(-x,kind="stable")[:2].tolist()
            answers[mode].append(m.c.pick((i,int(x[i]),int(x[j])),m.c.MAIN))
            if mode=="main":
                answers["forced"].append(i)
    out={k:np.array(v,dtype=np.int64) for k,v in answers.items()}
    seal=dict(outputs={k:m.c.fingerprint(v) for k,v in out.items()},
              scores={k:v.hexdigest() for k,v in full.items()},events={str(k):v for k,v in hits.items()})
    for table in (seal["outputs"],seal["scores"]):
        require(table["main"]==table["attention"]==table["symbolic"],"matched knowledge")
    return out,seal


def vote(row):
    result=Counter(int(i) for i in row if i>=0).most_common(2)
    if not result or result[0][1]<2 or len(result)>1 and result[0][1]==result[1][1]:
        return -1
    return result[0][0]


def tally(y,p,detail=False):
    require(y.shape==p.shape and np.all((0<=y)&(y<N)) and np.all((-1<=p)&(p<N)),"range")
    good=p==y
    wrong=(p!=-1)&~good
    a=dict(correct=int(good.sum()),wrong=int(wrong.sum()),miss=int((p<0).sum()))
    if detail:
        a["correct_per_class"]=np.bincount(y[good],minlength=N).tolist()
        a["emitted_per_class"]=np.bincount(y[p>=0],minlength=N).tolist()
    return a


def assemble(y,reports):
    n=len(y)
    outputs={k:{arm:tally(y,v,arm=="main") for arm,v in rep.items()} for k,rep in reports.items()}
    main=np.array([reports[lang]["main"] for lang in m.LANG]).T
    result=np.array([vote(t) for t in main])
    count=(main==y[:,None]).sum(axis=1)
    hist=np.bincount(count,minlength=5).tolist()
    clash=np.all(main==main[:,:1],axis=1)
    same_wrong=int((clash&(main[:,0]>=0)&(count==0)).sum())
    miss=int((clash&(main[:,0]<0)).sum())
    delta={}
    for i,lang in enumerate(m.LANG):
        delta[lang]=dict(gain=int(((result==y)&(main[:,i]!=y)).sum()),
                         loss=int(((result!=y)&(main[:,i]==y)).sum()))
    return dict(aligned=n,per_class=np.bincount(y,minlength=N).tolist(),panels=outputs,
        correct_languages=hist,unanimous_wrong=same_wrong,all_missed=miss,
        vote=tally(y,result,True),vote_pairs=delta,matched_controls=True,
        gates=dict(all_four_30=hist[4]*10>=3*n,
                   every_language=all(outputs[k]["main"]["correct"]*5>=3*n for k in m.LANG)))


def run(source,weights,vm):
    digest=lock(vm)
    m.c.allow.cache_clear()
    t=physical(weights)
    reports={}
    sealed={}
    expected=None
    truth={}
    for k in m.LANG:
        ids,texts,targets,source_hash=inputs(source,k)
        if expected is None:
            expected=ids
        require(ids==expected,"unaligned test split")
        reports[k],log=predict(k,texts,t)
        sealed[k]=dict(source=source_hash,**log)
        print(k,json.dumps(sealed[k],sort_keys=True),file=sys.stderr,flush=True)
        truth[k]=targets
    y=None
    for k in m.LANG:
        labels,order,perm=truth[k]
        target=np.array([m.ORDER.index(order[labels[i]]) for i in perm],dtype=np.int64)
        if y is None:
            y=target
        require(np.array_equal(y,target),"unaligned gold labels")
    return dict(frozen=digest,sealed=sealed,device_actions=0,production=False,
                calls=m.c.allow.cache_info().misses,**assemble(y,reports))


if __name__=="__main__":
    print(json.dumps(run(*(Path(x) for x in sys.argv[1:])),indent=2,sort_keys=True))
