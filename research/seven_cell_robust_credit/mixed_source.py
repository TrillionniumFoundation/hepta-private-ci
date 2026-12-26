"""Read only the requested clean AGIF text member and split off annotations."""
from collections import Counter
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys
from sense_prepare import HERE,check,digest,dump,put,pin

REV="6a4b26bef10abd626ef37f5c2bc16e18ca31762f"
PLAN="e896f28fdd4c0d06cdebd1cac9f21cef86a9e806518d005ddac0c4a44e731d64"
TREES={"MixSNIPS":"9a9ac21dd1f7823f4791472d75c68724b8d6cc51","MixATIS":"89aa8e3c454c1534bfbae1f435db366e68c64cf6"}


def normalized(text):
    return " ".join(text.casefold().split())


def roles(texts):
    # All equivalent strings take the role of their first instance.
    first={}
    return [first.setdefault(normalized(text),i%4==3) for i,text in enumerate(texts)]


def split(repo,dataset,part,target):
    check(digest(HERE/"MIXED_PLAN.md")==PLAN and part in ("train","dev","test"),"protocol")
    cmd=["git","-C",repo,"--no-lazy-fetch"]
    def git(*args):
        return subprocess.check_output(cmd+list(args))
    path=REV+":data/"+dataset+"_clean"
    tree=git("rev-parse",path).decode().strip()
    check(tree==TREES[dataset],"source tree")
    member=path+"/"+part+".txt"
    oid=git("rev-parse",member).decode().strip()
    body=git("cat-file","blob",oid)
    check(sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest()==oid,"body")
    pending=[]
    length=Counter()
    words=[]
    truth=[]
    for line in body.decode().splitlines():
        cols=line.split()
        if len(cols)==2:
            pending.append(cols[0])
        elif len(cols)==1:
            labels=sorted(set(cols[0].split("#")))
            check(bool(pending) and all(labels),"sentence")
            words.append(" ".join(pending))
            truth.append(labels)
            pending=[]
            length[len(labels)]+=1
        else:
            check(not cols and not pending,"boundaries")
    check(not pending and len(words)==len(truth) and words,"all rows")
    target.mkdir(mode=0o700)
    for k,values in (("free",words),("judge",truth)):
        folder=target/k
        folder.mkdir(mode=0o700)
        put(folder/"items",b"".join(dump([i,v]) for i,v in enumerate(values)))
    return dict(plan=PLAN,commit=REV,dataset=dataset,part=part,member=oid,tree=tree,source=digest(Path(__file__)),
                rows=len(words),unique=len(set(map(normalized,words))),sizes=dict(length) if part=="train" else None,
                free=digest(target/"free"/"items"),judge=digest(target/"judge"/"items"))


if __name__=="__main__":
    print(json.dumps(split(Path(sys.argv[1]),sys.argv[2],sys.argv[3],Path(sys.argv[4])),sort_keys=True,indent=2))
