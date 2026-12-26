"""NLU++ by Casanueva et al., 2022, CC BY 4.0. Read only named folds and omit all slot fields."""
from collections import Counter
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys
from sense_prepare import HERE,digest,check,dump,put,pin

REV="57ec275d8078af65b7731c2a98be812d844a6d6b"
PLAN="a463073e34a9a4913969d8311b4dff30b1a01ce4ca0de4910adcb60408a21ebf"
ONTOLOGY="d5223242a20ea0a2fe9e5d57a3eb2f32ea078875"
CATEGORIES={"banking":("transfer_payment_deposit",48),"hotels":("booking",40)}
RANGES={"fit":range(10),"a":range(10,13),"b":range(13,15),"c":range(15,20)}


def normalize(line):
    return " ".join(line.casefold().split())


def read(repo,domain,phase,out):
    check(digest(HERE/"NLU_PLAN.md")==PLAN,"plan")
    cmd=["git","-C",repo,"--no-lazy-fetch"]
    def member(name):
        path=REV+":nlupp/data/"+name+".json"
        oid=subprocess.check_output([*cmd,"rev-parse",path]).strip().decode()
        raw=subprocess.check_output([*cmd,"cat-file","blob",oid])
        check(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid,"input")
        return oid,json.loads(raw)
    h,meaning=member("ontology")
    check(h==ONTOLOGY,"vocabulary")
    vocab=sorted(key for key,x in meaning["intents"].items() if {domain,"general"}&set(x["domain"]))
    target,n=CATEGORIES[domain]
    check(len(vocab)==n and target in vocab,"scope")
    out.mkdir(mode=0o700)
    ids={}
    lengths=Counter()
    words=[]
    truth=[]
    for i in RANGES[phase]:
        oid,items=member(domain+"/fold"+str(i))
        ids[i]=dict(oid=oid,rows=len(items))
        for row in items:
            query=row["text"]
            y=sorted(set(row.get("intents",[])))
            check(isinstance(query,str) and normalize(query) and set(y)<=set(vocab),"observations")
            words.append(query)
            truth.append(y)
            lengths[len(y)]+=1
    for path,vals in [("free",words),("judge",truth)]:
        put(out/path,b"".join(dump([i,v]) for i,v in enumerate(vals)))
    return dict(source=digest(Path(__file__)),revision=REV,plan=PLAN,ontology=ONTOLOGY,domain=domain,phase=phase,
                rows=len(words),folds=ids,free=digest(out/"free"),judge=digest(out/"judge"),labels=vocab,
                sensitive=target,counts=lengths if phase in ("fit","a") else None)


if __name__=="__main__":
    print(json.dumps(read(Path(sys.argv[1]),sys.argv[2],sys.argv[3],Path(sys.argv[4])),sort_keys=True,indent=2))
