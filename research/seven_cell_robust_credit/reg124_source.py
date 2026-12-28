"""Data from Pang and Lee, ACL 2005. Exclude overlap with all UCI 331 rows before partitioning."""
from urllib.request import urlopen
from hashlib import sha256
from io import BytesIO
import tarfile,sys,unicodedata
from collections import Counter
from zipfile import ZipFile
from pathlib import Path
from reg121_source import fetch,DOMAINS
from lineage_source import digest,wire,check
URL="https://www.cs.cornell.edu/people/pabo/movie-review-data/rt-polaritydata.tar.gz"
from urllib.request import Request
from concurrent.futures import ThreadPoolExecutor
SIZE=487770
def part(start,end):
    for j in range(4):
        req=Request(URL,headers={"Accept-Encoding":"identity","Range":f"bytes={start}-{end-1}"})
        try:
            with urlopen(req,timeout=40) as src:
                if src.status==206 and src.headers["Content-Range"]==f"bytes {start}-{end-1}/{SIZE}":
                    data=src.read(end-start+1)
                    if len(data)==end-start:
                        return data
                elif src.status==200:
                    data=src.read(SIZE+1)
                    if len(data)==SIZE:
                        return data[start:end]
        except OSError:
            pass
        if j==1 and end-start>=8192:
            mid=(start+end)//2
            return part(start,mid)+part(mid,end)
    raise ValueError("incomplete archive")


def archive(width=32768):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return b"".join(pool.map(lambda j:part(j,min(SIZE,j+width)),range(0,SIZE,width)))

PIN="a05befe52aafda71d458d188a1c54506a998b1308613ba76bbda2e5029409ce9"
MEMBERS=("4af43bf489620b498a0852c5a8c6a535155dec7985fdfea782b8f7756b957ccc",
         "d79ef14009bbf87cd6be21f91c3ea1a3cbcb73b34dfb4231aef7bbcd7677abc4")


def normalize(text):
    text=unicodedata.normalize("NFKC",text).casefold()
    words="".join(x if x.isalnum() else " " for x in text).split()
    spans={tuple(words[k:k+8]) for k in range(len(words)-7)}
    return "".join(words),spans


def prepare(raw,uci):
    check(sha256(raw).hexdigest()==PIN and len(raw)==SIZE)
    blocked=set()
    other=set()
    n=0
    with ZipFile(BytesIO(uci)) as old:
        for d in DOMAINS:
            name="sentiment labelled sentences/"+d+"_labelled.txt"
            for line in old.read(name).decode("utf-8-sig").split("\n"):
                if not line.strip():
                    continue
                key,grams=normalize(line.rsplit("\t",1)[0])
                blocked.add(key)
                other.update(grams)
                n+=1
    check(n==3000)
    rows=[]
    with tarfile.open(fileobj=BytesIO(raw),mode="r:gz") as src:
        for label,suffix in enumerate(("neg","pos")):
            member=src.extractfile("rt-polaritydata/rt-polarity."+suffix).read()
            check(sha256(member).hexdigest()==MEMBERS[label])
            lines=member.split(b"\n")
            if not lines[-1].strip():
                lines.pop()
            check(len(lines)==5331)
            for line in lines:
                # ISO-8859-1 gives one code point per original byte, with no byte deletion.
                text=line.rstrip(b"\r").decode("latin-1")
                check("<|im_" not in text and "\0" not in text)
                key,grams=normalize(text)
                rows.append((key,grams,text,label))
    occurrences=Counter(k for k,*_ in rows)
    shared=Counter(g for _,grams,*_ in rows for g in grams)
    omitted=Counter()
    keep=[]
    for key,grams,text,label in rows:
        if not key:
            omitted["empty"]+=1
        elif key in blocked or grams.intersection(other):
            omitted["uci"]+=1
        elif occurrences[key]>1:
            omitted["duplicate"]+=1
        elif any(shared[g]>1 for g in grams):
            omitted["common_span"]+=1
        else:
            keep.append((digest(["reg124",PIN,text]),text,label))
    keep.sort()
    check(len({r[0] for r in keep})==len(keep) and len(keep)+sum(omitted.values())==10662)
    frame=dict(archive=PIN,omitted=dict(omitted),tasks=[[uid,text] for uid,text,_ in keep])
    return frame,{uid:label for uid,_,label in keep}


if __name__=="__main__":
    public,_=prepare(archive(int(sys.argv[2]) if len(sys.argv)>2 else 32768),fetch())
    with Path(sys.argv[1]).open("xb") as out:
        out.write(wire(public))
    print(digest(public),len(public["tasks"]),public["omitted"])
