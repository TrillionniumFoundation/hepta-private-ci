"""One-file ProPara count prior. No raw training texts or paragraph keys in the exported statistics.
Blind side calls load_counts(path, expected_sha256), then predict(visible, table, arm).
"""
import hashlib,json,os,re
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
from types import MappingProxyType

TRAIN_SHA="4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c"
FAMILY="hepta-propara-counts-v1"
ARMS=("name","order","retrieval","blend")
STOP=frozenset("also and are has have for the with when then into each from which this they that their where them will these other through until one two been".split())

def norm(s):
    return " ".join(s.casefold().split())

def sha(b):return hashlib.sha256(b).hexdigest()

def packed(o):
    return json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()+b"\n"

@lru_cache(maxsize=210000)
def key(*items):
    return sha(packed(items))[:32]

def target(s):
    t=norm(s)
    return t if t in ("-","?") else key("location",t)

def check(b):
    if not b:
        raise ValueError("invalid count input")

def lexical(row):
    words=re.findall("[a-z0-9]+"," ".join(row["sentence_texts"]).lower())
    return {x for x in words if len(x)>=3 and x not in STOP}

def aliases(name):
    return tuple(norm(x)for x in name.split(";") if norm(x))

def candidate_locations(row):
    # A named output must be an exact normalized word-bounded source span.
    # Restrict to at most 5 whitespace-delimited words, or a complete alias.
    candidates={"-":"-","?":"?"}
    for name in row["participants"]:
        for phrase in aliases(name):
            candidates[target(phrase)]=phrase
    for v in row["sentence_texts"]:
        s=norm(v)
        matches=list(re.finditer(r"\w+",s))
        for i,start in enumerate(matches):
            for end in matches[i:]:
                text=s[start.start():end.end()]
                if len(text.split())>5:break
                candidates[target(text)]=text
    return candidates

def record(row):
    texts=list(map(norm,row["sentence_texts"]))
    p=len(row["participants"])
    T=len(texts)
    words=sorted(lexical(row))
    check(p and T)
    for j,n in enumerate(row["participants"]):
        a=aliases(n)
        name=norm(n)
        positions=[ix+1 for ix,v in enumerate(texts)
                   if any(re.search(r"(?<!\w)"+re.escape(alias)+r"(?!\w)",v)for alias in a)]
        first=positions[0]if positions else T+2
        last=positions[-1]if positions else T+2
        slot=j*5//p
        for t in range(T+1):
            step=(t-1)*5//T if t else -1
            stage=int(t>0)
            before=t<first
            relation=0 if not positions else 1 if t<first else 2 if t==first else 3 if t<=last else 4
            onset=min(3,(first-1)*3//T)
            gap=max(-2,min(2,t-first))
            mention=int(t in positions)
            core=(key("all",stage),key("phase",step),
                  key("slot",slot,step),key("nm",name,stage),key("time",name,step),
                  key("ordered",step,relation),key("os",slot,step,relation),
                  key("m",stage,onset,gap,mention,relation),key("mp",slot,stage,onset,gap,mention,relation),
                  key("mr",name,stage,relation))
            post=tuple(key("p",w,step)for w in words)
            address=tuple(key("v",w,name,step)for w in words)
            yield j,t,core,post,address

def collect(row):
    records=defaultdict(Counter)
    for j,t,a,b,c in record(row):
        y=target(row["states"][j][t])
        for k in (*a,*b,*c):records[k][y]+=1
    return records

def combine(records):
    table=defaultdict(Counter)
    for r in records:
        for k,d in r.items():
            table[k].update(d)
    return dict(table)

def freeze(table):
    return MappingProxyType({k:MappingProxyType(dict(m)) for k,m in table.items() if m})

def training_rows(path):
    b=Path(path).read_bytes()
    check(sha(b)==TRAIN_SHA)
    raw=list(map(json.loads,b.splitlines()))
    check(len(raw)==373)
    return raw

def export(train,output):
    tab=combine(collect(r) for r in training_rows(train))
    buf=packed({"scope":FAMILY,"training_sha256":TRAIN_SHA,"counts":tab})
    with Path(output).open("xb")as f:f.write(buf)
    return {"bytes":len(buf),"sha256":sha(buf),"keys":len(tab),
            "nonzero":sum(len(u)for u in tab.values())}

def load_counts(path,sha256):
    b=Path(path).read_bytes()
    check(sha(b)==sha256)
    m=json.loads(b)
    check(m["scope"]==FAMILY and m["training_sha256"]==TRAIN_SHA)
    return freeze(m["counts"])

def distribution(d):
    total=sum(d.values())
    return {k:v/total for k,v in d.items()} if total else {}

def mix(a,b,r):
    if not b:return a
    if not a:return b
    out={k:v*(1-r)for k,v in a.items()}
    for k,v in b.items():out[k]=out.get(k,0.)+r*v
    return out

def smooth(before,counts,strength):
    n=sum(counts.values())
    return mix(before,distribution(counts),n/(strength+n))

def lexical_vote(get,indices):
    # Inverted index contribution saturates at common tokens.
    # Rare co-occurrences can contribute through the name-conditioned arm.
    acc=defaultdict(float)
    Z=0
    for x in indices:
        d=get(x)
        if not d:continue
        n=sum(d.values())
        if not n:continue
        w=1/(n+2)
        Z+=n*w
        for y,v in d.items():acc[y]+=w*v
    return {k:v/Z for k,v in acc.items()} if Z else {},len(acc),Z

def posteriors(get,a,b,c):
    all_,phase,sp,n,nt,rel,sprel,m,mp,nrel=[get(k) for k in a]
    check(all_)
    fallback=distribution(phase or all_)
    name=distribution(nt or n) or fallback
    order=smooth(fallback,sp,24)
    order=smooth(order,rel,20)
    order=smooth(order,sprel,20)
    order=smooth(order,m,24)
    order=smooth(order,mp,30)
    globaltext,_,_=lexical_vote(get,b)
    keyed,_,z=lexical_vote(get,c)
    memory=smooth(globaltext or fallback,n,20)
    memory=smooth(memory,nt,6)
    memory=smooth(memory,nrel,12)
    if keyed:memory=mix(memory,keyed,min(.82,z/(z+1)))
    beta=min(.75,.27+.48*z/(z+2))
    blend=mix(order,memory,beta)
    return name,order,memory,blend

def choose(scores,spans):
    return min(("-","?",*(spans[k]for k in scores if k not in ("-","?")and k in spans)),
               key=lambda x:(-scores.get(target(x),0.),x))

def all_predictions(row,get,features=None,candidates=None):
    P,T=len(row["participants"]),len(row["sentence_texts"])
    pred={a:[[""]*(T+1) for _ in range(P)] for a in ARMS}
    if features is None:
        features=record(row)
    allowed=candidates if candidates is not None else candidate_locations(row)
    for j,t,a,b,c in features:
        for name,scores in zip(ARMS,posteriors(get,a,b,c),strict=True):
            pred[name][j][t]=choose(scores,allowed)
    return pred

def predict(row,counts,arm="blend"):
    check(set(row)=={"participants","sentence_texts"} and arm in ARMS)
    return all_predictions(row,lambda k:counts.get(k,{}))[arm]

if __name__=="__main__":
    import argparse
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("train")
    p.add_argument("file")
    a=p.parse_args()
    print(export(a.train,a.file))
