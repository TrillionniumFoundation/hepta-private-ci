"""Recover structural signatures from message returns and check exact upper and lower bounds."""
from hashlib import sha256
from pathlib import Path
from struct import unpack
from fractions import Fraction as F
from time import process_time_ns,perf_counter_ns
import json
import sys
import numpy as np

from .reader import TEACHERS, archive, live, require
from ..student_teacher_crossreach.audit import priced, check_one, digest

ROOT=Path(__file__).parent
D=ROOT.parent/"student_teacher_crossdeadline"
LEVELS=("constant","role","parallel","depth","prior","H","S1","S2","S4","S8","R","last_only")


def structural(state,word):
    stops=[]
    cursor=0
    while cursor<len(word):
        if word[cursor]<2:
            cursor+=1
        else:
            cursor+=word[cursor+1]+2
            stops.append(cursor)
    require(stops[-1]==len(word))
    signatures=[]
    for length in (1,2,4,8):
        removed=len(stops)>length
        suffix=word[stops[-1-length]:] if removed else word
        signatures.append((state,removed,suffix))
    return (None,state//288,state//144,state//48,state//8,state,*signatures,word,signatures[0][1:])


def check(repo,ledger,proof):
    result=json.loads((ROOT/"results.json").read_bytes())
    for k,value in result["files"].items():
        require(digest(ROOT/k)==value)
    require(result["exact"]==digest(proof))
    require(digest(ledger)==json.loads((D/"actions.json").read_bytes())["ledger"])
    names,hist=archive(repo)
    paired=sha256()
    verified=0
    unique={}
    with ledger.open("rb") as tape,proof.open("r") as evidence:
        require(tape.read(4)==b"DLC1")
        for panel in json.loads((D/"actions.json").read_bytes())["panels"]:
            intent,mode=panel["intent"],panel["mode"]
            subjects=sorted(key for key,txt in names.items() if txt.startswith("["+intent+"]"))
            n,u,_=unpack("<IIH",tape.read(10))
            raw=tape.read(n*2)
            tape.seek(u*63,1)
            rows=[]
            signatures={}
            for t,label in enumerate(TEACHERS):
                for person,key in enumerate(subjects):
                    for trial,msgs in sorted(hist[label][key].items()):
                        ordinal=0
                        for event,obj in live(msgs,mode):
                            if event=="query":
                                key_id=structural(*obj)
                                cols=signatures.setdefault(key_id[-2],(len(signatures),key_id))
                                require(cols[1]==key_id)
                            else:
                                rows.append((person,trial,t,ordinal,cols[0],obj))
                                ordinal+=1
            rows.sort()
            require(len(signatures)==u and len(rows)==n)
            require([row[4] for row in rows]==np.frombuffer(raw,"<u2").tolist())
            paired.update(raw)
            paired.update(bytes(row[-1] for row in rows))
            cache={}
            for l,name in enumerate(LEVELS):
                sub={}
                index=[sub.setdefault(s[l],len(sub)) for idx,s in signatures.values()]
                v=np.zeros((3,len(subjects),len(sub)),dtype=np.int64)
                y=np.zeros((3,4,len(sub)),dtype=np.int64)
                sizes=np.zeros((3,len(subjects)),dtype=np.int64)
                for p,trial,t,ordinal,x,z in rows:
                    v[t,p,index[x]]+=4 if z>=2 else -1
                    y[t,z,index[x]]+=1
                    sizes[t,p]+=1
                cache[name]=v,y,sizes
            for t,teacher in enumerate((*TEACHERS,"shared")):
                key=teacher+"/"+intent
                reference=result["results"][mode][key]
                earliest=None
                for name in LEVELS:
                    v,y,sizes=cache[name]
                    if t<3:
                        a,h,count=v[t],y[t],sizes[t]
                    else:
                        a,h,count=v.reshape(-1,v.shape[2]),y.sum(axis=0),sizes.ravel()
                    select=h.sum(axis=0)>0
                    a,h=a[:,select],h[:,select]
                    m,k,lev,caption,record=json.loads(next(evidence))
                    require((m,k,lev)==(mode,key,name))
                    cap=np.full(a.shape[1],468,dtype=np.int64)
                    check_one(a,count,priced(a,count),h,cap,caption,record)
                    text=[len(cap),*[round(float(F(x)),10) for x in caption[:5]],*caption[5:]]
                    require(reference["tests"][name]==text)
                    if name!="last_only" and earliest is None and F(caption[3])>0:
                        earliest=name
                    verified+=1
                require(earliest==reference["first"]==reference["possible"])
                unique[mode+"/"+key]=earliest
        require(not tape.read(1) and not evidence.read(1))
    checkmark=paired.hexdigest()
    require(json.loads((D/"pair.json").read_bytes())["paired"]==checkmark)
    return dict(files={f:digest(ROOT/f) for f in ("reader.py","audit.py","results.json")},
                sealed=checkmark,first=unique,verified=verified)


if __name__=="__main__":
    require(len(sys.argv)==5)
    t=process_time_ns(),perf_counter_ns()
    report=check(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-t[0],perf_counter_ns()-t[1]])),file=out)
    print(json.dumps(report,sort_keys=True,indent=2))
