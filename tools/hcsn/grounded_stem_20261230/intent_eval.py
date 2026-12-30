"""Tag-only, offline CLINC experiment. No external action or sentence is logged."""
from hashlib import sha256,sha1
from pathlib import Path
import json, sys, argparse
from collections import Counter
import numpy as np
from . import intent_cell as c, intent_attention as att
from .scale_replay import require

HERE=c.HERE
BLOBS={"domains.json":"60a74358e52060e60b6128ae4efe679e9d6ba69c",
       "data_full.json":"7a7b26c5f2dfbbf213f3e67d2dd0727e1af545aa"}
SKIP=set("of the are you have who do your what for where i can is a how me my to or an".split())


def load(path,ref):
    src=path.read_bytes()
    require(sha1(b"blob "+str(len(src)).encode()+b"\0"+src).hexdigest()==ref,"unexpected public object")
    return json.loads(src),sha256(src).hexdigest()


def lock(vm):
    for key,root in (("INTENT_FROZEN.sha256",HERE),("hia-vm-sources.sha256",vm)):
        for line in (HERE/key).read_text().splitlines():
            expected,name=line.split()
            require(sha256((root/name).read_bytes()).hexdigest()==expected,"changed "+name)
    return sha256((HERE/"INTENT_FROZEN.sha256").read_bytes()).hexdigest()


def domains(root):
    data,checksum=load(root/"domains.json",BLOBS["domains.json"])
    names,_,_=c.load()
    require(len(data)==10 and all(len(v)==15 for v in data.values()) and
            sum(data.values(),[])==names,"label definitions")
    return data,checksum


def rows(root):
    data,checksum=load(root/"data_full.json",BLOBS["data_full.json"])
    require(len(data["test"])==4500 and len(data["oos_test"])==1000,"sample count")
    pairs=data["test"]+data["oos_test"]
    del data
    order=sorted(range(len(pairs)),key=lambda i:sha256(b"intent-v1/"+str(i).encode()).digest())
    return [pairs[i][0] for i in order],[pairs[i][1] for i in order],checksum


def key(grid):
    return "%s_%s"%grid


def predict(texts,table,physical):
    names,events,manual=c.load()
    require(np.array_equal(table,manual),"weight drift")
    title=[set(p.split("_"))-SKIP for p in names]
    m=c.Matcher(events)
    options=["closed","label_closed","label","reject","symbolic","attention"]
    pred={k:[] for k in options+[key(k) for k in c.GRIDS]}
    digest={k:sha256() for k in ("active","hcsn","symbolic","attention","label")}
    hist=Counter()
    different=Counter()
    c.allow.cache_clear()
    for sentence in texts:
        ids=m.active(sentence)
        digest["active"].update(json.dumps(ids).encode()+b"\n")
        hist[len(ids)]+=1
        text=set(c.tokens(sentence))
        scores=dict(hcsn=physical[ids].sum(axis=0),symbolic=table[ids].sum(axis=0),
                    attention=att.scores(table,ids),
                    label=np.array([5*len(p&text) for p in title],dtype=np.int64))
        for k,v in scores.items():
            digest[k].update(v.astype("<i8").tobytes())
            if k in ("symbolic","attention"):
                different[k]+=int(not np.array_equal(v,scores["hcsn"]))
        ranks={k:c.rank(v) for k,v in scores.items()}
        pred["closed"].append(ranks["hcsn"][0])
        pred["label_closed"].append(ranks["label"][0])
        pred["reject"].append(-1)
        for k in ("symbolic","attention","label"):
            pred[k].append(c.pick(ranks[k],c.MAIN))
        for grid in c.GRIDS:
            pred[key(grid)].append(c.pick(ranks["hcsn"],grid))
    result={k:np.array(v,dtype=np.int64) for k,v in pred.items()}
    freeze=dict(scores={k:obj.hexdigest() for k,obj in digest.items()},
                predictions={k:c.fingerprint(v) for k,v in result.items()},
                differences=dict(different),hia_distinct_calls=c.allow.cache_info().misses,
                event_counts={str(k):v for k,v in hist.items()},attention_params=att.parameters(table))
    return result,freeze


def summarize(results,labels,domains):
    names=sum(domains.values(),[])
    require(Counter(labels)==Counter({**dict.fromkeys(names,30),"oos":1000}),"unexpected test target")
    ids={label:i for i,label in enumerate(names)}
    y=np.array([ids.get(v,-1) for v in labels],dtype=int)
    valid=y>=0
    def count(x):
        return int(np.count_nonzero(x))
    def score(v):
        require(v.shape==y.shape and np.all((-1<=v)&(v<c.N)),"label range")
        correct=(v==y)&valid
        wrong=(v!=y)&(v>=0)&valid
        reject=(v<0)&valid
        oos=count((~valid)&(v>=0))
        hist=np.bincount(y[correct],minlength=c.N)
        by_domain={}
        for i,d in enumerate(domains):
            mask=(y>=15*i)&(y<15*(i+1))
            by_domain[d]=[count(q&mask) for q in (correct,wrong,reject)]
        return dict(correct=count(correct),wrong=count(wrong),miss=count(reject),oos_false=oos,
                    correct_over_all_emitted=[count(correct),count(v>=0)],
                    by_domain=by_domain,zero_class=count(hist==0),perfect_class=count(hist==30))
    panels={k:score(v) for k,v in results.items()}
    main=results[key(c.MAIN)]
    ok=main==y
    pairs={}
    for k,v in results.items():
        pairs[k]=dict(inside_gain=count(valid&ok&(v!=y)),inside_loss=count(valid&~ok&(v==y)),
                      outside_gain=count(~valid&ok&(v!=y)),outside_loss=count(~valid&~ok&(v==y)))
    confusion=np.zeros((151,151),int)
    np.add.at(confusion,(y,main),1)
    active=np.argwhere(confusion>0)
    sparse=[[int(i),int(j),int(confusion[i,j])] for i,j in active]
    return dict(panels=panels,paired=pairs,main_confusion=sparse)


def run(root,weights,vm):
    frozen=lock(vm)
    classes,dhash=domains(root)
    _,_,t=c.load()
    readback,proof=c.physical(weights,t)
    require(proof==json.loads((HERE/"intent_readback.json").read_bytes()),"preflight replay")
    sentences,labels,source=rows(root)
    answers,seal=predict(sentences,t,readback)
    print(json.dumps(seal,sort_keys=True),file=sys.stderr,flush=True)
    info=summarize(answers,labels,classes)
    main=info["panels"][key(c.MAIN)]
    gates=dict(inside=main["correct"]>=2700,outside=main["oos_false"]<=50,
               floor=min(v[0] for v in main["by_domain"].values())>=180,
               same_knowledge=not any(seal["differences"].values()),
               restored=proof["blank"]==proof["undone"]["physical"],
               preserved=proof["ACT"]["events"]==129)
    return dict(frozen=frozen,inputs=dict(data=source,labels=dhash),seal=seal,physical=proof,
                device_actions=0,admission=False,primary=key(c.MAIN),gates=gates,**info)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for arg in ("data","weights","vm"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.data,args.weights,args.vm),sort_keys=True,indent=2,allow_nan=False))
