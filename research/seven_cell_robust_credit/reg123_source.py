"""Use only the previously excluded suffix of each domain for confirmation."""
from reg121_source import split as first
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
import json,sys,unicodedata
from lineage_source import check,digest,wire

URL="https://archive.ics.uci.edu/static/public/331/sentiment+labelled+sentences.zip"
PIN="afc26626d710899948693e1a61405dce197f57ffa719fa1130d346b4cc095343"
DOMAINS=("amazon_cells","imdb","yelp")


def fetch():
    with urlopen(URL,timeout=55) as src:
        raw=src.read(1000000)
    check(sha256(raw).hexdigest()==PIN)
    return raw


def split(raw):
    check(sha256(raw).hexdigest()==PIN)
    rows=[]
    with ZipFile(BytesIO(raw)) as data:
        for domain in DOMAINS:
            s=data.read("sentiment labelled sentences/"+domain+"_labelled.txt").decode("utf-8-sig")
            n=0
            for j,line in enumerate(s.split("\n")):
                if not line.strip():
                    continue
                text,code=line.rstrip("\r").rsplit("\t",1)
                key=" ".join(unicodedata.normalize("NFKC",text).casefold().split())
                check(bool(key) and code in ("0","1"))
                check("<|im_" not in text)
                rows.append((domain,key,digest(["reg121",PIN,domain,j,text]),text,int(code)))
                n+=1
            check(n==1000)
    unique=Counter(k for _,k,*_ in rows)
    training=[]
    tasks=[]
    withheld={}
    for domain in DOMAINS:
        part=sorted((uid,text,y) for d,k,uid,text,y in rows if unique[k]==1 and d==domain)
        check(len(part)>=632)
        training.extend([[domain,uid,text,y] for uid,text,y in part[:200]])
        tasks.extend([[domain,uid,text] for uid,text,_ in part[632:]])
        withheld.update({uid:y for uid,text,y in part[632:]})
    prior,_=first(raw)
    check(training==prior["train"] and len(training)==600)
    seen={r[1] for r in prior["train"]+prior["tasks"]}
    check(len(withheld)==len(tasks)>0 and not seen.intersection(withheld))
    check(all(0<sum(t==d for t,_,_ in tasks)<369 for d in DOMAINS))
    frame=dict(archive=PIN,train=training,tasks=tasks)
    return frame,withheld


if __name__=="__main__":
    frame,_=split(fetch())
    with Path(sys.argv[1]).open("xb") as out:
        out.write(wire(frame))
    print(digest(frame),[sum(t==d for t,_,_ in frame["tasks"]) for d in DOMAINS])
