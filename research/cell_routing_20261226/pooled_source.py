"""Independent public tasks for a fixed balanced-shot transfer protocol."""
from hashlib import sha256
from pathlib import Path
import re
import sys

import numpy as np

from clinc_panel import DATA,normalized
from massive_data import checked
from massive_encoder import load
from massive_panel import body,digest,read,require
from massive_second import encode
from wide_source import banking,fewshot,pin

SNIPS="b86ac7f1577868c42158d0dec77db50956046696"
FILES={
    "AddToPlaylist/train_AddToPlaylist.json":"553197a443cab26ab826dfdd43bd183faaae097c0f656f2bbd80cc116da28c3f",
    "AddToPlaylist/validate_AddToPlaylist.json":"14cc9ee49ae477b1452632a6e835498cf4c32da397b16967c82abb3e50403e83",
    "BookRestaurant/train_BookRestaurant.json":"b07de5634d4ecba87428bfbbeec6b14359ba727c92ccb3522238aa5fc6a2ba1a",
    "BookRestaurant/validate_BookRestaurant.json":"4f7258ccc768b777b2eb8916532db9aa50dbd058ddf1ffb0dc59218963e7442a",
    "GetWeather/train_GetWeather.json":"2b15bd68a5af583dd65b5e20871b9462b8c7ef458016e8115a428c6f7c2b4b97",
    "GetWeather/validate_GetWeather.json":"60c095e193655d6ca92be220fed3926ca25e18cd70c85664145efe25d80993af",
    "PlayMusic/train_PlayMusic.json":"7841351e7bf9f3fb87fc41ce291a02636c51d2a9a4c19c11491fa4cba7a40c3f",
    "PlayMusic/validate_PlayMusic.json":"922212775e26259d5bffeaf79b6048d070ca017d229df00b2cc9800f71c75d20",
    "RateBook/train_RateBook.json":"ebc159ffdebbd89a2a1f13ab48b5af4d59f4a647ccf2fb3d962fc06e1114e84d",
    "RateBook/validate_RateBook.json":"c1f8b4114da0bb5e8afd78a8062766e18b2eabb0e717539598db01b09d04619b",
    "SearchCreativeWork/train_SearchCreativeWork.json":"1997aedffa7227fe572e7616dc8ec836f8f8f2447391069ebb59c6491a946425",
    "SearchCreativeWork/validate_SearchCreativeWork.json":"8a5e830eddb185d3e4a9d27ded140a145d04766bdce0e58834676ede32d13e77",
    "SearchScreeningEvent/train_SearchScreeningEvent.json":"7dd079699f1141675a1f4f71c5a4aee7065609198e9470613e566768aae0873d",
    "SearchScreeningEvent/validate_SearchScreeningEvent.json":"81e1445713e03c7c3e615353c5f3fee05f369fe9834100b9b9735900a96b9498",
}


def snips(folder):
    names=sorted({k.split("/")[0] for k in FILES})
    require(len(names)==7,"Snips labels")
    train=[]
    test=[]
    for i,name in enumerate(names):
        for prefix,dest,n in (("train",train,300),("validate",test,100)):
            path=f"{name}/{prefix}_{name}.json"
            data=checked(folder/path,FILES[path])
            require(set(data)=={name} and len(data[name])==n,"Snips split")
            for record in data[name]:
                text="".join(e["text"] for e in record["data"])
                require(text.strip(),"empty")
                dest.append((text,i))
    labels=[re.sub(r"(?<!^)(?=[A-Z])"," ",s).lower() for s in names]
    return labels,train,test


def build(a,b,c,d):
    rows=read(a)
    known={normalized(t[-1]) for values in rows.values() for t in values.values()}
    known.update(normalized(t) for v in checked(b/"data_full.json",DATA).values() for t,y in v)
    names,bank=banking(c,"train")
    labels,train,y,ids=fewshot(c)
    require(names==labels and len(ids)==770,"control training")
    chosen=set(ids)
    bank_hold=[q for i,q in enumerate(bank) if i not in chosen]
    require(len(bank_hold)==9233,"reserved bank")
    known.update(map(normalized,train))
    known.update(normalized(s) for s,_ in banking(c,"test")[1])
    terms,source,extra=snips(d)
    known.update(normalized(s) for s,_ in source)
    key=lambda i:sha256(f"snips-528c-balanced/{i}".encode()).digest()
    pick=sorted([i for j in range(7) for i in sorted((i for i,item in enumerate(source)
                 if item[1]==j),key=key)[:10]],key=key)
    require(len(pick)==len(set(pick))==70,"quota")
    for tag,acts,support,indices,hold,other in (
        ("c",[w.replace("_"," ")for w in labels],list(zip(train,y,strict=True)),ids,bank_hold,extra),
        ("d",terms,[source[i] for i in pick],pick,extra,bank_hold)):
        history=known|{normalized(s) for s,_ in other}
        flags=[normalized(s) not in history for s,_ in hold]
        yield tag,acts,support,indices,hold,flags


def run(a,b,c,d,model,out):
    out.mkdir()
    net,tok,versions=load(model)
    meta={}
    for tag,terms,support,ids,hold,flags in build(a,b,c,d):
        print(tag,len(support),len(hold),sum(flags),flush=True)
        arrays={
            "train":np.array([i for s,i in support],dtype=np.int64),
            "test":np.array([i for s,i in hold],dtype=np.int64),
            "keep":np.array(flags,dtype=bool)}
        data={k:digest(v.tolist()) for k,v in arrays.items()}
        data["selected"]=digest(ids)
        data["count"]=len(hold)
        data["distinct"]=len({normalized(s) for s,_ in hold})
        data["retained"]=sum(flags)
        for k,corpus in (("x",[s for s,i in support]),("p",terms),("z",[s for s,i in hold])):
            f,detail=encode(corpus,tok,net)
            require(f.shape==(len(corpus),384) and np.isfinite(f).all(),"features")
            arrays[k]=f
            data[k]=dict(text=digest(corpus),pieces=detail[2],hash=pin(f))
            print(k,detail[-1],flush=True)
        with (out/(tag+".npz")).open("xb") as stream:
            np.savez(stream,**arrays)
        meta[tag]=data
    with (out/"pooled_source.json").open("xb") as f:
        f.write(body(dict(versions=versions,data=meta,snips=SNIPS))+b"\n")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
