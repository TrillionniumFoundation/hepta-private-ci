"""Private projection of Keras-mirrored bAbI 20 QA tasks, en-v1.2 only.
Data (c) 2015-present Facebook, Inc. CC BY 3.0 Unported.
https://creativecommons.org/licenses/by/3.0/
Weston et al., Towards AI-Complete Question Answering: A Set of
Prerequisite Toy Tasks (2015). No data or support labels in this script.
"""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import argparse, tarfile, json, re, os, secrets, struct

URL = "https://s3.amazonaws.com/text-datasets/babi_tasks_1-20_v1-2.tar.gz"
ARCHIVE = "84f5296ab9a1ad0dc9464e08c491d65cd08830fca3acae9ab86f75e0fb81573c"
PREFIX = "tasks_1-20_v1-2/"
COL = re.compile(r"tasks_1-20_v1-2/en/qa([1-9]|1[0-9]|20)_([-a-z0-9]+)_(train|test)\.txt")
DOMAIN = b"hepta-babi-20-en-v1-2-order-v1\0"

def check(v, reason):
    if not v:
        raise ValueError(reason)

def sha(b):
    return sha256(b).hexdigest()

def jsonb(x):
    return json.dumps(x, separators=(",",":"), ensure_ascii=False).encode() + b"\n"

def corpus(path, split):
    check(split in ("train","test"), "unknown split")
    fn = Path(path)
    check(fn.is_file() and fn.stat().st_size == 11745123 and sha(fn.read_bytes()) == ARCHIVE,"archive identity")
    with tarfile.open(path, "r:gz") as src:
        members = {}
        for m in src:
            g=COL.fullmatch(m.name)
            if g is None or g.group(3)!=split:
                continue
            t=int(g.group(1))
            check(t not in members and m.isfile() and 0<m.size<8_000_000, "bad member")
            members[t]=m
        check(len(members)==20,"missing task")
        for t,m in sorted(members.items()):
            yield t,m.name,src.extractfile(m).read()

def project(path,split):
    # This phase collects no targets or support IDs from the test split.
    for task,_,data in corpus(path,split):
        n=0
        last=0
        for raw in data.splitlines():
            if not raw.strip():
                continue
            cut = raw.find(b"\t")
            head = raw if cut==-1 else raw[:cut]
            ix, text = head.decode("utf8").split(" ",1)
            v=int(ix)
            if v==1:
                fact_ids, story, last = {}, [], 0
            check(v==last+1,"unexpected step order")
            last=v
            text=text.strip()
            check(bool(text) and "\t" not in text,"bad event")
            if cut==-1:
                fact_ids[v]=len(story)
                story.append(text)
                continue
            check(text.endswith("?"), "question suffix")
            row={"story":list(story), "question":text}
            if split=="train":
                ans,sup = raw[cut+1:].decode("utf8").split("\t")
                row.update(task=task,answer=ans.strip(),support=[fact_ids[int(a)] for a in sup.split()])
            yield task,n,row
            n+=1
        check(n==1000,"wrong question count")

def ranked(projections,seed):
    check(len(seed)==32,"seed must be exactly 32 bytes")
    def rank(x):
        return sha256(DOMAIN+seed+struct.pack(">II",*x[:2])).digest()
    return sorted(projections,key=rank)

def write_new(path,b):
    with Path(path).open("xb") as f:
        f.write(b)
    return {"nbytes":len(b),"sha256":sha(b)}

def train(path,dest):
    dest.mkdir(mode=0o700,exist_ok=True)
    with tarfile.open(path,"r:gz") as src:
        check(sha(Path(path).read_bytes())==ARCHIVE,"archive identity")
        license_=src.extractfile(PREFIX+"LICENSE.txt").read()
        check(b"Attribution 3.0 Unported" in license_,"license")
    train_rows = list(project(path,"train"))
    data = b"".join(jsonb(u[2]) for u in train_rows)
    check(len(train_rows)==20_000,"training size")
    rec = {"source":URL,"archive":ARCHIVE,
           "training":write_new(dest/"train.jsonl",data),
           "rows":len(train_rows),
           "max_story":max(len(u[2]["story"]) for u in train_rows),
           "license":write_new(dest/"LICENSE.txt",license_),
           "by_task":dict(Counter(x[0] for x in train_rows))}
    write_new(dest/"train_identity.json",jsonb(rec))
    return rec

def blind(path,dest,seed=None):
    dest.mkdir(mode=0o700,exist_ok=False)
    if seed is None:
        seed=secrets.token_bytes(32)
    write_new(dest/"key.bin",seed)
    order=ranked(project(path,"test"),seed)
    check(len(order)==20_000,"holdout size")
    data=b"".join(jsonb(u[2]) for u in order)
    rec = {"archive":ARCHIVE,"test":write_new(dest/"input.jsonl",data),
           "rows":len(order),"key_commitment":sha(DOMAIN+seed),
           "projector":sha(Path(__file__).read_bytes())}
    write_new(dest/"identity.json",jsonb(rec))
    return rec

if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["train","blind"])
    p.add_argument("archive",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--replay-key",type=Path)
    a=p.parse_args()
    if a.mode=="train":
        print(train(a.archive,a.out))
    else:
        print(blind(a.archive,a.out,a.replay_key.read_bytes() if a.replay_key else None))
