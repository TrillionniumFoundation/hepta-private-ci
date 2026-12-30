"""Projection for AllenAI ProPara v1, EMNLP18 grid. Stdlib only.
The held-out path parses just the first three JSON fields, never the states value.
The test panel is staged separately after development.
"""
import argparse,hashlib,json,os,re,secrets
from pathlib import Path
from collections import Counter
from typing import NamedTuple

REPO="allenai/propara"
REV="51a3cccbedcbe5f92276f9925e0ce1e6ec4247bb"
DIGEST={"train":"6dc048d09c532ef906ba37d5ab814f54c54e56f230184029912eabe415de225d",
        "dev":"580ddc66d86a89c747d3e7f2da5cca0eee95444cca66b60b345fe29c93c3fef6",
        "test":"cf239a45d3eb203aba09ec392cffc81812e5c6fde69d782b01d068efd9e6f370"}
N={"train":391,"dev":43,"test":54}
TAG=b"hepta-propara-grid-v1\0"
TOPIC = re.compile(
    r"\b(?:virus\w*|viral|bacteri\w*|microb\w*|pathogen\w*|infect\w*|disease\w*|"
    r"vaccine\w*|antibiotic\w*|antigen\w*|contag\w*|epidemic\w*|pandemic\w*|"
    r"parasite\w*|poison\w*|toxin\w*|toxic\w*|venom\w*|explos\w*|bomb\w*|"
    r"weapon\w*|gun\w*|firearm\w*|rifle\w*|ammunition|nuclear|radioactiv\w*|"
    r"uranium|plutonium|warfare|dynamite|cyanide|suicid\w*|overdos\w*|"
    r"heroin|cocaine|methamphetamine|bioterror\w*|gene\s+editing|"
    r"genetic\s+engineering|dna\s+replication|machine\s+gun)\b",re.I)
DELIM=re.compile(rb',\s*"states"\s*:')
def check(ok,reason):
    if not ok:
        raise ValueError(reason)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def jsonb(x):
    return json.dumps(x,separators=(",",":"),ensure_ascii=False).encode()+b"\n"
def write(p,data):
    with p.open("xb") as f:
        f.write(data)
    return {"sha256":sha(data),"bytes":len(data)}
def source(base,split):
    b=(base/f"grids.v1.{split}.json").read_bytes()
    check(sha(b)==DIGEST[split],"source changed")
    lines=b.splitlines()
    check(len(lines)==N[split],"split line count")
    return lines
def visible(line):
    sep=DELIM.search(line)
    check(sep is not None,"missing state boundary")
    fields=json.loads(line[:sep.start()]+b"}")
    check(set(fields)=={"para_id","sentence_texts","participants"},"unexpected inputs")
    s,p=fields["sentence_texts"],fields["participants"]
    check(isinstance(s,list) and isinstance(p,list) and len(s)>0 and len(p)>0 and
          all(type(x) is str and x.strip() for x in s+p),"input axes")
    return {"sentence_texts":s,"participants":p}
def keep(row):
    return not any(TOPIC.search(x) for x in row["sentence_texts"]+row["participants"])
def axes(row):
    return len(row["participants"]),len(row["sentence_texts"])
def grid(row,x):
    p,t=axes(row)
    return (type(x) is list and len(x)==p and all(
        type(y) is list and len(y)==t+1 and all(type(v) is str for v in y) for y in x))
def salt(split,seed):
    check(len(seed)==32 and split in ("dev","test"),"invalid order salt")
    return TAG+split.encode()+b"\0"+seed
def projected(base,split,seed=None):
    rows=[]
    for i,line in enumerate(source(base,split)):
        v=visible(line)
        if not keep(v):
            continue
        if split=="train":
            states=json.loads(line)["states"]
            check(grid(v,states),"training axes")
            v.update(states=states)
        rows.append((i,v))
    if split!="train":
        prefix=salt(split,seed)
        rows.sort(key=lambda iv:hashlib.sha256(prefix+iv[0].to_bytes(4,"big")).digest())
    return rows
def denominators(rows):
    dims=[axes(r)for _,r in rows]
    return {"paragraphs":len(rows),"sentences":sum(t for p,t in dims),
            "participants":sum(p for p,t in dims),"post_sentence_cells":sum(p*t for p,t in dims),
            "including_initial":sum(p*(t+1) for p,t in dims)}
def prepare(base,split,out,seed=None):
    holdout=split!="train"
    if holdout and seed is None:
        seed=secrets.token_bytes(32)
    rows=projected(base,split,seed)
    data=b"".join(jsonb(r) for i,r in rows)
    out.mkdir(mode=0o700,exist_ok=False)
    if holdout:
        write(out/"order.key",seed)
    fn=("input" if holdout else "train")+".jsonl"
    rec={"source_revision":REV,"split":split,"source_sha256":DIGEST[split],
         "excluded_before_scoring":N[split]-len(rows),"dimensions":denominators(rows),
         "projection":write(out/fn,data),"projector_sha256":sha(Path(__file__).read_bytes())}
    if holdout:
        rec["order_commitment"]=sha(salt(split,seed))
    write(out/"identity.json",jsonb(rec))
    return rec

if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("split",choices=list(DIGEST))
    p.add_argument("out",type=Path)
    p.add_argument("--order-key",type=Path)
    a=p.parse_args()
    print(prepare(a.root,a.split,a.out,a.order_key.read_bytes() if a.order_key else None))
