"""Independent scoring reconstruction from the second upstream distribution.
Run only with a verified, already sealed prediction set and first result.
"""
import argparse, hashlib, json, os, re, tarfile
from pathlib import Path
from collections import defaultdict,Counter

def h(b):
    return hashlib.sha256(b).hexdigest()

def require(c):
    if not c:
        raise ValueError("independent check failed")

def reconstruct(archive,seed):
    require(h(archive.read_bytes())=="f7f0bee187efca0d81c3daac1b162cda4eb7f9505dee5ad6846eabbed3dbf92e")
    salt=b"hepta-babi-20-en-v1-2-order-v1\x00"+seed
    require(h(salt)=="6321e05689dcb0f00b804e48d24b7be8f53cf0165f3b8ac3ea80957e624d539e")
    records=[]
    train=set()
    cluster=0
    with tarfile.open(archive) as src:
        for m in src:
            mt=re.fullmatch(r"tasks_1-20_v1-2/en/qa(\d+)_[^/]+_(train|test)\.txt",m.name)
            if not mt:
                continue
            k=int(mt[1])
            is_train=mt[2]=="train"
            cnt=0
            for raw in src.extractfile(m):
                if not raw.strip():
                    continue
                if raw.startswith(b"1 "):
                    ctx=[]
                    cluster+=1
                fields=raw.decode().strip().split("\t")
                s=fields[0].partition(" ")[2].strip()
                if len(fields)==1:
                    ctx.append(s)
                    continue
                require(len(fields)==3)
                item=json.dumps(dict(story=ctx,question=s),ensure_ascii=False,separators=(",",":")).encode()+b"\n"
                if is_train:
                    train.add(item)
                else:
                    pos=h(salt+k.to_bytes(4,"big")+cnt.to_bytes(4,"big"))
                    records.append((pos,k,cluster,item,fields[1].strip()))
                cnt+=1
            require(cnt==1000)
    records.sort()
    require(len(records)==20_000)
    require(h(b"".join(r[3] for r in records))=="8ae68715f422b7dd8b3bf4cf2d9c69470199fc128ef8b00fa2e2b680c7596ddd")
    return train,records

def second(archive,folder,seal_hash,program,first):
    raw=(folder/"seal.json").read_bytes()
    require(h(raw)==seal_hash==first["seal"])
    m=json.loads(raw)
    require(program==m["program"]==first["program"])
    require(m["input"]==first["input"]=="8ae68715f422b7dd8b3bf4cf2d9c69470199fc128ef8b00fa2e2b680c7596ddd")
    require(m["outputs"]==first["prediction_sha256"] and len(m["outputs"])>0)
    arms={}
    for name,digest in m["outputs"].items():
        require(re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]{0,47}",name))
        b=(folder/(name+".jsonl")).read_bytes()
        require(h(b)==digest)
        rows=list(map(json.loads,b.splitlines()))
        require(len(rows)==20000 and all(type(z) is str for z in rows))
        arms[name]=rows
    train,rx=reconstruct(archive,bytes.fromhex(first["order_key_after_seal"]))
    seen=set()
    groups=defaultdict(set)
    ref=defaultdict(Counter)
    for i,(_,t,c,q,y) in enumerate(rx):
        groups["all"].add(i)
        groups["qa%02d"%t].add(i)
        groups["train_exact" if q in train else "train_unseen"].add(i)
        if q not in seen:
            groups["unique_first"].add(i)
            if q not in train:
                groups["unique_unseen"].add(i)
        seen.add(q)
        ref[q][y]+=1
    require(first["stories"]==len({r[2] for r in rx}))
    require(first["collisions"]["deterministic_exact_upper"]==sum(c.most_common(1)[0][1] for c in ref.values()))
    correct={}
    for name,seq in arms.items():
        ok={i for i in groups["all"] if rx[i][4]==seq[i]}
        extra={i for i in groups["qa08"]-ok if Counter(rx[i][4].split(","))==Counter(seq[i].split(","))}
        empty={i for i,x in enumerate(seq) if x==""}
        correct[name]=ok
        for g,S in groups.items():
            a=first["arms"][name][g]
            require((len(S),len(ok&S),len(empty&S),len((ok|extra)&S))==
                    (a["n"],a["correct"],a["abstain"],a["qa8_unordered_only_correct"]))
    for pair,summary in first["contrasts"].items():
        left,right=pair.split("/")
        win=correct[left]-correct[right]
        lose=correct[right]-correct[left]
        diff={i for i in groups["all"] if arms[left][i]!=arms[right][i]}
        for g,S in groups.items():
            a=summary[g]
            d=Counter(rx[i][2] for i in S&win)
            d.subtract(rx[i][2] for i in S&lose)
            require((len(S&win),len(S&lose),len(S&diff))==(a["gain"],a["loss"],a["changed_strings"]))
            require(len(set(rx[i][2] for i in S))==a["cluster"]["stories"])
            require(dict(Counter(str(abs(z)) for z in d.values() if z))==a["cluster"]["abs_delta_hist"])
            require(sum(z>0 for z in d.values())==a["cluster"]["improved"])
            require(sum(z<0 for z in d.values())==a["cluster"]["damaged"])
    return {"checked":True,"seal":seal_hash,"records":len(rx),"arms":len(arms),
            "contrasts":len(first["contrasts"]),"groups":sorted(groups),
            "cluster_histograms":True,"other_distribution":h(archive.read_bytes()),
            "normalization_and_probability_not_recomputed":True}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("parlai",type=Path)
    p.add_argument("predictions",type=Path)
    p.add_argument("seal_hash")
    p.add_argument("program")
    p.add_argument("result",type=Path)
    a=p.parse_args()
    print(json.dumps(second(a.parlai,a.predictions,a.seal_hash,a.program,json.loads(a.result.read_bytes())),sort_keys=True))
