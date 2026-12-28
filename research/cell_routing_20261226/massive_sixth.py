"""Sixth source block with provenance from all five past selections."""
from pathlib import Path
import sys
from hashlib import sha256

from clinc_encode import save
from massive_capture import N,PANEL,TEXT,TOTAL
from massive_data import ROOT,checked,unpack
from massive_encoder import VERSION,load
from massive_fifth import F,T,V,select
from massive_fourth import fourth
from massive_graph import EPIN
from massive_panel import ARCHIVE,LANG,body,digest,order,read,require,tidy,views
from massive_second import second,encode,project
from massive_third import selection

G="6cafe25b674ce6ed74c2c7e2638c5b92f432defa375ac0a8c7e34944c8505828"


def sample(src,previous):
    docs=read(src/ARCHIVE)
    catalog,words=views(docs)
    require(sha256(body(catalog)+b"\n").hexdigest()==PANEL and
            sha256(body(words)+b"\n").hexdigest()==TEXT,"initial selection")
    used={i for pairs in catalog["ids"].values() for i,_ in pairs}
    v,vwords,terms=second(docs,catalog,words)
    require(v==checked(ROOT/"massive_v.json",V)["second"],"second")
    used.update(i for i,_ in v["selection"])
    earlier=words+vwords
    for loader,name,pin,key in ((selection,"t",T,"third"),(fourth,"f",F,"fourth"),
                                (select,"g",G,"fifth")):
        history,phrases=loader(docs,catalog,earlier,used)
        folder=previous if name=="g" else ROOT
        require(history==checked(folder/f"massive_{name}.json",pin)[key],"history")
        used.update(i for i,_ in history["selection"])
        earlier.extend(phrases)
    seen=set(earlier)
    folded=set(map(tidy,earlier))
    groups=[[] for _ in range(60)]
    for i,(part,_,y,_) in docs[LANG[0]].items():
        if part=="test":
            groups[catalog["actions"].index(y)].append(i)
    rows=[(i,k) for k,g in enumerate(groups) for i in sorted(g,key=order)[24:32]]
    rows.sort(key=lambda pair:order(pair[0]))
    ids={int(i) for i,k in rows}
    require(len(ids)==len(rows)>0 and ids.isdisjoint(used),"new ids")
    fresh=[]
    for i,k in rows:
        for lang in LANG:
            split,domain,action,t=docs[lang][i]
            require(action==catalog["actions"][k] and split=="test" and
                    domain==catalog["domains"][catalog["owners"][k]],"translation")
            fresh.append(t)
    desc=dict(selection=[[int(i),k] for i,k in rows],count=len(fresh),text=digest(fresh),
              exact="".join(str(int(t in seen)) for t in fresh),
              normalized="".join(str(int(tidy(t) in folded)) for t in fresh))
    print("sixth",len(rows),desc["count"],desc["normalized"].count("1"),digest(desc),flush=True)
    return desc,[words[:N],terms,fresh]


def run(src,previous,model,out):
    desc,groups=sample(src,previous)
    net,tok,versions=load(model)
    inputs=[]
    for words in groups:
        inputs.append(encode(words,tok,net))
        print(inputs[-1][1],flush=True)
    first=checked(ROOT/"massive_e.json",EPIN)
    menu=checked(ROOT/"massive_v.json",V)
    old=unpack(ROOT,"massive_e_features",first["streams"]["features"],(TOTAL,63),"i1",True)
    terms=unpack(ROOT,"massive_v_features",menu["streams"]["features"],(2260,63),"i1",True)
    coords=project(inputs[0][0],[v[0] for v in inputs[1:]],first)
    require(coords[:N].tobytes()==old[:N].tobytes() and
            coords[N:N+60].tobytes()==terms[-60:].tobytes(),"training and prior")
    x=coords[N+60:]
    require(x.shape==(desc["count"],63),"test matrix")
    out.mkdir()
    meta=dict(prior=G,encoder=VERSION,sixth=desc,versions=versions,profiles=[v[1] for v in inputs],
              features=save(out,"massive_h_features",x))
    with (out/"massive_h.json").open("xb") as f:
        f.write(body(meta)+b"\n")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
