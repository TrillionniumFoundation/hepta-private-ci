"""MASSIVE block seven and an unused CLINC train reserve. No fitting or scoring."""
from pathlib import Path
import sys
import numpy as np

from clinc_encode import reduce,save
from clinc_panel import DATA,TRAIN,extract,normalized,order as clinc_order,select as split
from massive_capture import N,TOTAL
from massive_data import ROOT,checked,unpack
from massive_encoder import VERSION,load
from massive_graph import EPIN
from massive_panel import ARCHIVE,LANG,body,digest,order,read,require,tidy,views
from massive_second import encode,project
from massive_sixth import F,T,V,G,sample

H="374f19ca707bc93b78ebb6cb21e26b907fe159f663d6a705d9e780ef07614c38"
B="e802ac948047c2b7f3bea6adc6a0b92abbe36be04555bdc84ee27a02a57e9f27"


def reserve(labels,main,calibration,quota=20):
    require(0<quota<=40 and len(labels)==15000,"quota")
    skip=set(main)|set(calibration)
    require(len(skip)==len(main)+len(calibration),"disjoint")
    bins=[[] for _ in range(150)]
    for i in sorted(range(len(labels)),key=clinc_order):
        if i not in skip and len(bins[labels[i]])<quota:
            bins[labels[i]].append(i)
    require(all(len(v)==quota for v in bins),"support")
    return [i for v in bins for i in v]


def describe(rows,words,earlier,normalize):
    seen=set(earlier)
    folded=set(map(normalize,earlier))
    return dict(selection=rows,words=digest(words),count=len(words),
                exact="".join(str(int(t in seen)) for t in words),
                normalized="".join(str(int(normalize(t) in folded)) for t in words))


def panel_a(src,g,h):
    past,inputs=sample(src,g)
    require(past==checked(h/"massive_h.json",H)["sixth"],"sixth selection")
    docs=read(src/ARCHIVE)
    catalog,old=views(docs)
    known={str(i) for rows in catalog["ids"].values() for i,_ in rows}
    for name,key,folder,pin in (("v","second",ROOT,V),("t","third",ROOT,T),("f","fourth",ROOT,F),
                                ("g","fifth",g,G),("h","sixth",h,H)):
        meta=checked(folder/f"massive_{name}.json",pin)[key]
        ids=[str(i) for i,a in meta["selection"]]
        require(len(ids)==len(set(ids)) and known.isdisjoint(ids),"past identifiers")
        known.update(ids)
        old.extend(docs[l][i][3] for i in ids for l in LANG)
    groups=[[] for _ in range(60)]
    for i,(part,_,y,_) in docs[LANG[0]].items():
        if part=="test":
            groups[catalog["actions"].index(y)].append(i)
    rows=[[int(i),k] for k,z in enumerate(groups) for i in sorted(z,key=order)[32:40]]
    rows.sort(key=lambda r:order(str(r[0])))
    ids={str(i) for i,k in rows}
    require(len(rows)==len(ids)>0 and known.isdisjoint(ids),"new IDs")
    words=[]
    for n,k in rows:
        for l in LANG:
            part,d,y,t=docs[l][str(n)]
            require(part=="test" and y==catalog["actions"][k] and
                    d==catalog["domains"][catalog["owners"][k]],"translations")
            words.append(t)
    return describe(rows,words,old,tidy),[inputs[0],inputs[1],words]


def panel_b(src):
    d,seen,cal=extract(src)
    raw=checked(src/"data_full.json",DATA)["train"]
    y=[d["actions"].index(label) for _,label in raw]
    main,skip=split(y)
    take=reserve(y,main,skip)
    words=[raw[i][0] for i in take]
    rows=[[i,y[i]] for i in take]
    terms=[t.replace("_"," ") for t in d["actions"]]
    return describe(rows,words,seen+cal,normalized),[seen[:TRAIN],terms,words]


def project_a(values):
    anchor=checked(ROOT/"massive_e.json",EPIN)
    menu=checked(ROOT/"massive_v.json",V)
    old=unpack(ROOT,"massive_e_features",anchor["streams"]["features"],(TOTAL,63),"i1",True)
    terms=unpack(ROOT,"massive_v_features",menu["streams"]["features"],(2260,63),"i1",True)
    fresh=project(values[0],values[1:],anchor)
    require(np.array_equal(fresh[:N],old[:N]) and
            np.array_equal(fresh[N:N+60],terms[-60:]),"A training and prior")
    return fresh[N+60:]


def project_b(values,folder):
    anchor=checked(folder/"clinc_inputs.json",B)
    old=unpack(folder,"clinc_x",anchor["features"],(10450,63),"i1",True)
    fresh,axes=reduce(np.vstack(values),TRAIN)
    require(axes==anchor["axes"] and np.array_equal(fresh[:TRAIN],old[:TRAIN]) and
            np.array_equal(fresh[TRAIN:TRAIN+150],old[-150:]),"B axes, training and prior")
    return fresh[TRAIN+150:]


def run(a,g,h,b,old_b,model,out):
    panels={"a":panel_a(a,g,h),"b":panel_b(b)}
    net,tok,versions=load(model)
    packet=dict(previous=[H,B],encoder=VERSION,versions=versions,panels={})
    out.mkdir()
    for name,(desc,parts) in panels.items():
        print(name,digest(desc),desc["count"],desc["normalized"].count("1"),flush=True)
        values=[]
        reports=[]
        for words in parts:
            block,stats=encode(words,tok,net)
            values.append(block)
            reports.append(stats)
        x=project_a(values) if name=="a" else project_b(values,old_b)
        require(x.shape==(desc["count"],63),"shape")
        packet["panels"][name]=dict(sample=desc,profiles=reports,features=save(out,"reserve_"+name,x))
    with (out/"reserve_panels.json").open("xb") as f:
        f.write(body(packet)+b"\n")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
