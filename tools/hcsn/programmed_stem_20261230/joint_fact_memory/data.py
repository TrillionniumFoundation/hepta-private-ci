from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parent
E=D.parent
ROOT=E.parent
W=ROOT/"work"
TEMP=W/"joint_fact_memory"
sys.path[:0]=[str(D),str(W/"np")]
def need(value,why="invariant"):
    if not value:raise ValueError(why)
def sha(blob):return hashlib.sha256(blob).hexdigest()
def encode(obj):return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def exclusive(p,raw):
    with p.open("xb") as f:f.write(raw)

import io,tarfile
PIN="84f5296ab9a1ad0dc9464e08c491d65cd08830fca3acae9ab86f75e0fb81573c"
URL="https://s3.amazonaws.com/text-datasets/babi_tasks_1-20_v1-2.tar.gz"
ARCHIVE=TEMP/"babi.v1.2.tgz"
def fetch():
    from urllib.request import urlopen
    TEMP.mkdir(parents=True,exist_ok=True,mode=0o700)
    if not ARCHIVE.exists():
        with urlopen(URL,timeout=80) as f:raw=f.read(11745124)
        need(sha(raw)==PIN,"source")
        exclusive(ARCHIVE,raw)
    raw=ARCHIVE.read_bytes()
    need(sha(raw)==PIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as z:
        names=z.getnames()
        info=dict(size=len(raw),sha256=PIN,groups={})
        for group in ("en","en-10k"):
            info["groups"][group]=[n for n in names if any(n.startswith("tasks_1-20_v1-2/"+group+"/qa"+str(i)+"_") for i in (1,2,3))]
        return info
def tasks(group,split):
    need(group in ("en","en-10k") and split in ("train","test"))
    need(group=="en" or split=="test")
    raw=ARCHIVE.read_bytes()
    need(sha(raw)==PIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as z:
        for i in (1,2,3):
            options=[n for n in z.getnames() if n.startswith("tasks_1-20_v1-2/"+group+"/qa"+str(i)+"_")
                and n.endswith("_"+split+".txt")]
            if not options and group=="en-10k":continue
            need(len(options)==1)
            member=z.getmember(options[0])
            need(member.isfile() and 0<member.size<12000000)
            yield i,member.name,z.extractfile(member).read()

def visible(payload):
    seq=[]
    for raw in payload.decode("utf8").splitlines():
        n,rest=raw.split(" ",1)
        if n=="1" and seq:yield seq;seq=[]
        need(int(n)==len(seq)+1)
        seq.append(rest.partition("\t")[0].strip())
    if seq:yield seq
if __name__=="__main__":
    info=fetch()
    print(info)
    for i,path,train in tasks("en","train"):
        a=list(visible(train))
        print(i,len(a),sum(s.endswith("?") for v in a for s in v),max(map(len,a)))
