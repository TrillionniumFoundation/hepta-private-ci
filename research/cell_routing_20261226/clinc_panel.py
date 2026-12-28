"""CLINC150 selection. Do not export utterances. Derived data under CC BY 3.0."""
from hashlib import sha256
from pathlib import Path
import sys
import unicodedata

from massive_data import checked
from massive_panel import digest,require

IDENTITY="77033299994255010c211eb646b8cefaac3aa3ed8c5e1fd99de2de3f8a8b994b"
REV="828f8093932c8fe6ca7936c3d2e52903b1c523de"
DATA="36923c3705a59e08fe9c3883d8bc2dd966ef93e22cb78ac41171782a698d56e0"
GROUPS="b947b579d3b8e74b06f93b01083d8efaff2888b43a3e362533bd88a6e1211b3a"
TRAIN,VALID,TEST,OUT,CAL=1800,3000,4500,1000,48
SIZES=(TRAIN,VALID,TEST,OUT)


def order(i):
    return sha256(f"clinc528/{i}".encode()).digest()


def select(y):
    require(len(y)==15000 and sorted(set(y))==list(range(150)),"training classes")
    indices=sorted(range(len(y)),key=order)
    counts=[0]*150
    main=[]
    extra=[]
    for i in indices:
        t=y[i]
        if counts[t]<12:
            main.append(i)
        elif len(extra)<CAL:
            extra.append(i)
        counts[t]+=1
    require(counts==[100]*150 and len(main)==TRAIN and len(extra)==CAL,"strata")
    return main,extra


def normalized(t):
    return " ".join(unicodedata.normalize("NFKC",t).casefold().split())


def extract(src):
    names=checked(src/"domains.json",GROUPS)
    services=sorted(names)
    options=sorted(t for g in services for t in names[g])
    require(len(set(options))==150 and len(services)==10 and
            all(len(g)==15 for g in names.values()),"groups")
    action={v:i for i,v in enumerate(options)}
    owner={s:j for j,g in enumerate(services) for s in names[g]}
    groups=[sorted(action[t] for t in names[g]) for g in services]
    raw=checked(src/"data_full.json",DATA)
    main,extra=select([action[y] for _,y in raw["train"]])
    calibration=[raw["train"][i][0] for i in extra]
    tables=[[raw["train"][i] for i in main],raw["val"],raw["test"],raw["oos_test"]]
    require(tuple(map(len,tables))==SIZES and
            all(y=="oos" for _,y in tables[-1]),"partitions")
    words=[x for rows in tables for x,y in rows]
    require(all(isinstance(t,str) and t.strip() for t in calibration+words),"nonempty")
    labels=[[action[y] for _,y in rows] for rows in tables[:3]]
    known={normalized(t) for t in calibration}
    duplicates=[]
    for records in tables:
        duplicates.append("".join("1" if normalized(t) in known else "0" for t,y in records))
        known.update(normalized(t) for t,y in records)
    meta=dict(revision=REV,data=DATA,groups=GROUPS,domains=services,actions=options,
              owners=[owner[k] for k in options],menu=groups,labels=labels,
              selection=digest([main,extra]),calibration=digest(calibration),
              sizes=list(SIZES),words=digest(words),earlier=duplicates)
    require(digest(meta)==IDENTITY,"selection manifest")
    return meta,words,calibration


if __name__=="__main__":
    d,_,_=extract(Path(sys.argv[1]))
    print(digest(d),d["sizes"],[v.count("1") for v in d["earlier"]])
