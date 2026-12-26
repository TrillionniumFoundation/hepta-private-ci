"""Public TM-3 raw JSON only. Never use instructions, segments, arguments or API results."""
from collections import Counter
from hashlib import sha256,sha1
from pathlib import Path
import json
import re
import subprocess as sp
import zlib
import numpy as np

REV="d92cb6af3005f1dc09c39e75e7daf4a04905e00b"
TREE="c5bf83831a9e15d78c04d01e327e784e623ef284"
NAMES=("", "book_tickets", "check_tickets", "find_movies", "find_showtimes",
       "find_theaters", "get_movie_attribute", "resolve_location", "resolve_movie", "resolve_theater")
ID={k:i for i,k in enumerate(NAMES)}
K=len(NAMES)
D=257
WORD=re.compile(r"\d+|[a-z]+(?:'[a-z]+)?|[?!]")


def need(ok):
    if not ok:
        raise ValueError("unexpected annotation, source, partition or model")


def words(text):
    return ["#" if x.isdecimal() else x for x in WORD.findall(text.casefold())]


def git(repo,*args):
    return sp.check_output(["git","--no-lazy-fetch","-C",repo,*args])


def index(repo):
    need(git(repo,"rev-parse",REV+":TM-3-2020/data").decode().strip()==TREE)
    files={p:v for v,p in (line.split() for line in git(repo,"ls-tree",
           "--format=%(objectname) %(path)",TREE).decode().splitlines())}
    need(set(files)=={f"data_{i:02d}.json" for i in range(20)})
    return [files[f"data_{i:02d}.json"] for i in range(20)]


def names(turn):
    return [ID.get(a["name"],K) for a in turn.get("apis") or ()]


def lines(c):
    turns=c["utterances"]
    need(all(x["speaker"] in ("assistant","user") and isinstance(x["text"],str) for x in turns))
    key=tuple(" ".join(words(x["text"])) for x in turns if x["speaker"]=="user")
    digest=sha256(json.dumps(key,separators=(",",":")).encode()).hexdigest()
    previous=[]
    rows=[]
    for i,t in enumerate(turns[:-1]):
        if t["speaker"]!="user" or turns[i+1]["speaker"]!="assistant":
            continue
        follow=[]
        while i+1+len(follow)<len(turns) and turns[i+1+len(follow)]["speaker"]=="assistant":
            follow.append(turns[i+1+len(follow)])
        response=[v for a in follow for v in names(a)]
        either=names(t)+response
        labels=tuple(v[0] if v else 0 for v in (either,response))
        x=encode(words(t["text"]),previous,len(rows))
        rows.append((x,labels))
        previous=words(follow[-1]["text"])
    return digest,rows


def encode(user,previous,step):
    x=np.zeros(D,dtype=np.int8)
    x[-1]=1
    x[11+min(step,9)]=1
    x[21+min(len(user)//3,6)]=1
    x[28+min(len(previous)//5,3)]=1
    # 0..10 is reserved for an earlier label. No current labels enter this routine.
    for a,start,width in [(user,32,144),(previous,176,80)]:
        for token in [*a,*(u+" "+v for u,v in zip(a,a[1:]))]:
            h=zlib.crc32(token.encode())
            pos=start+h%width
            x[pos]=max(-3,min(3,int(x[pos])+(1 if h<2**31 else -1)))
    return x


def parse(dialogs):
    keys,offset,x,y=[],[0],[],[]
    counts=Counter()
    for c in dialogs:
        key,rows=lines(c)
        for z in c["utterances"]:
            counts[z["speaker"]]+=len(names(z))
        if not rows:
            counts["empty"]+=1
            continue
        keys.append(key)
        for vector,labels in rows:
            x.append(vector)
            y.append(labels)
        offset.append(len(x))
    need(len(x)>0)
    return dict(keys=np.asarray(keys),offset=np.array(offset),x=np.array(x),
                y=np.array(y,dtype=np.int8),counts=np.array([len(dialogs),counts["empty"],
                                                            counts["user"],counts["assistant"]]))


def inputs(data,mode,history=True):
    need(mode in (0,1))
    x=data["x"].copy()
    y=data["y"][:,mode].astype(np.int64)
    if history:
        where=np.ones(len(y),dtype=bool)
        where[data["offset"][:-1]]=False
        idx=np.flatnonzero(where)
        x[idx,y[idx-1]]=1
    return x,y


def prepare(repo,objects,out,split):
    need(split in ("train","test"))
    ids=index(repo)
    dest=Path(out)/split
    dest.mkdir(parents=True,exist_ok=False)
    result={}
    for i in (range(16) if split=="train" else range(16,20)):
        key=ids[i]
        raw=git(objects,"cat-file","blob",key)
        need(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==key)
        a=parse(json.loads(raw))
        if split=="train":
            need(np.max(a["y"])<K)
        np.savez(dest/f"{i}.npz",**a)
        result[i]=dict(source=key,counts=a["counts"].tolist(),rows=len(a["y"]),
                       calls=np.count_nonzero(a["y"],axis=0).tolist(),
                       digest=sha256(b"".join(a[k].tobytes() for k in sorted(a))).hexdigest())
        print(i,len(a["keys"]),len(a["y"]),flush=True)
    (dest/"manifest.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")


def get(out,i):
    p=Path(out)/("train" if i<16 else "test")
    with np.load(p/f"{i}.npz",allow_pickle=False) as data:
        a={k:data[k] for k in data.files}
    m=json.loads((p/"manifest.json").read_bytes())[str(i)]
    need(m["digest"]==sha256(b"".join(a[k].tobytes() for k in sorted(a))).hexdigest())
    return a


if __name__=="__main__":
    import sys
    prepare(*sys.argv[1:])
