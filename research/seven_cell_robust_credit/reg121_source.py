"""Prepare a public three-domain split without passing evaluation labels to the model process."""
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
        tasks.extend([[domain,uid,text] for uid,text,_ in part[200:632]])
        withheld.update({uid:y for uid,text,y in part[200:632]})
    check(len(withheld)==1296 and len(training)==600)
    check(len({r[1] for r in training+tasks})==1896)
    frame=dict(archive=PIN,train=training,tasks=tasks)
    return frame,withheld


if __name__=="__main__":
    frame,_=split(fetch())
    with Path(sys.argv[1]).open("xb") as out:
        out.write(wire(frame))
    print(digest(frame))
