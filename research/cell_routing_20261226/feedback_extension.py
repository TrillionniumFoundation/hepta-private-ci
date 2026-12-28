"""Additional public reserve with train-block selections and fixed E5 projection.

No outcomes or training calls. A prior use includes the eighth text-only block.
CLINC150 derivatives retain the attribution given in FEEDBACK_PLAN.md.
"""
from pathlib import Path
import sys

from clinc_encode import save
from clinc_panel import DATA,TRAIN,extract,normalized,select
from hazard_input import extract as eighth
from massive_capture import N
from massive_data import ROOT,checked
from massive_encoder import VERSION,load
from massive_panel import ARCHIVE,LANG,body,digest,order,read,require,tidy,views
from massive_second import encode
from paired_extension import (B,H,describe,panel_a,panel_b,project_a,project_b,reserve)

R="2583b6442189232efc04283ed542334d18245d62a4433da2722229e358d58060"
Z="1c46743534eb0c056ab715580c3c4f24203e5361c9643b1f1c019f37d1c82bab"


def fresh_a(src,prior):
    seventh,parts=panel_a(src,ROOT,ROOT)
    last,phrases=eighth(src/ARCHIVE)
    require(seventh==prior and body(last)==body(checked(ROOT/"hazard_eighth.json",Z)),"previous A")
    docs=read(src/ARCHIVE)
    meta,old=views(docs)
    groups=[[] for _ in meta["actions"]]
    tests=[[] for _ in groups]
    for i,(part,_,label,_) in docs[LANG[0]].items():
        k=meta["actions"].index(label)
        if part=="train":
            groups[k].append(i)
        if part=="test":
            tests[k].append(i)
    blocked={i for entries in meta["ids"].values() for i,_ in entries}
    for ids in tests:
        for i in sorted(ids,key=order)[4:48]:
            old.extend(docs[lang][i][-1] for lang in LANG)
            blocked.add(int(i))
    require(len(phrases)==1600 and parts[0]==old[:N],"basis A")
    rows=[[int(i),k] for k,ids in enumerate(groups) for i in sorted(ids,key=order)[12:32]]
    rows.sort(key=lambda pair:order(str(pair[0])))
    require(len(rows)==len(set(i for i,_ in rows)-blocked)==1131,"unused sources A")
    words=[]
    for i,k in rows:
        for lang in LANG:
            part,domain,label,t=docs[lang][str(i)]
            require(part=="train" and label==meta["actions"][k]
                    and domain==meta["domains"][meta["owners"][k]],"translation")
            words.append(t)
    return describe(rows,words,old,tidy),[parts[0],parts[1],words]


def fresh_b(src,prior):
    before,parts=panel_b(src)
    require(before==prior,"previous B")
    d,seen,cal=extract(src)
    raw=checked(src/"data_full.json",DATA)["train"]
    y=[d["actions"].index(label) for _,label in raw]
    main,skip=select(y)
    used=set(main)|set(skip)|{i for i,k in before["selection"]}
    take=[i for i in reserve(y,main,skip,40) if i not in used]
    require(len(set(take))==len(take)==3000 and parts[0]==seen[:TRAIN],"unused sources B")
    words=[raw[i][0] for i in take]
    rows=[[i,y[i]] for i in take]
    return describe(rows,words,seen+cal+parts[2],normalized),[parts[0],parts[1],words]


def run(a,b,model,out):
    previous=checked(ROOT/"reserve_panels.json",R)["panels"]
    panels={"a":fresh_a(a,previous["a"]["sample"]),"b":fresh_b(b,previous["b"]["sample"])}
    net,tok,versions=load(model)
    packet=dict(previous=[H,B,R,Z],encoder=VERSION,versions=versions,panels={})
    out.mkdir()
    for name,(desc,parts) in panels.items():
        print(name,digest(desc),desc["count"],desc["normalized"].count("1"),flush=True)
        values=[]
        reports=[]
        for words in parts:
            block,stats=encode(words,tok,net)
            values.append(block)
            reports.append(stats)
        x=project_a(values) if name=="a" else project_b(values,ROOT)
        require(x.shape==(desc["count"],63),"shape")
        packet["panels"][name]=dict(sample=desc,profiles=reports,features=save(out,"feedback_"+name,x))
    with (out/"feedback_panels.json").open("xb") as f:
        f.write(body(packet)+b"\n")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
