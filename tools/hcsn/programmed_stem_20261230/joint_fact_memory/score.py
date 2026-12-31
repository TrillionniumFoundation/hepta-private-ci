import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
"""Post-seal evaluation only. No method here participates in predictions."""
from predict import verify_lock,NARMS
from grammar import *
from collections import Counter,defaultdict

def quotient(records):
    records=list(records)
    buckets=defaultdict(Counter)
    for key,y in records:buckets[key][y]+=1
    return dict(groups=len(buckets),ambiguous=sum(len(c)>1 for c in buckets.values()),
                oracle=sum(max(c.values()) for c in buckets.values()),total=len(records))

def panel(records):
    out={"n":len(records),"arms":{}}
    for arm in NARMS:
        ok=sum(row["pred"][arm]==row["gold"] for row in records)
        reject=sum(row["pred"][arm] is None for row in records)
        out["arms"][arm]=[ok,len(records)-ok-reject,reject]
    def match(item,key):return item["pred"][key]==item["gold"]
    out["paired8"]=[sum(match(r,"hia")==x and match(r,"attention8")==y for r in records)
                    for x,y in ((1,1),(1,0),(0,1),(0,0))]
    out["hia_minus_dictionary"]=sum(row["pred"]["hia"]!=row["pred"]["dictionary"] for row in records)
    out["limited_byte_upper"]=quotient((r["byte"],r["gold"]) for r in records)
    out["limited_event_upper"]=quotient((r["window"],r["gold"]) for r in records)
    return out

def measure(raw,preds,seen):
    records=[];j=0
    lines=raw.decode("utf8").splitlines()
    for line in lines:
        num,s=line.split(" ",1);num=int(num)
        if num==1:statements=[];text=[];ids=[]
        field=s.split("\t")
        if len(field)==1:
            statements.append(s.strip());text.append(s.strip());ids.append(num)
            continue
        query,gold,support=field
        need(len(gold)>0 and query.strip().endswith("?"))
        support=list(map(int,support.split()))
        need(all(t in ids and t<num for t in support))
        key=preds[j]["signature"]
        past=sum(v>=min(support) for v in ids)
        fresh=key is not None and key not in seen
        if key is not None:seen.add(key)
        bytes8=("\n".join(text)).encode()[-8:]
        records.append(dict(**preds[j],gold=gold.strip(),far=past>8,fresh=fresh,
                    byte=(bytes8,query.strip()),window=(tuple(statements[-8:]),query.strip())))
        j+=1
    need(j==len(preds))
    return records

def summarize(rows):
    return dict(all=panel(rows),beyond8=panel([r for r in rows if r["far"]]),
                fresh=panel([r for r in rows if r["fresh"]]),
                parse_failures=sum(not r["parsed"] for r in rows),
                conflict=sum(r["conflict"] for r in rows))

def main():
    verify_lock()
    root=TEMP/"predictions"
    seal=json.loads((D/"SEALED.json").read_bytes())
    need(encode(seal)==(root/"SEALED.json").read_bytes())
    need(seal["freeze"]==sha((D/"FROZEN.sha256").read_bytes()))
    seen,train=training()
    need(len(seen)==seal["training_signatures"] and train==seal["training"])
    out={}
    for group in ("en","en-10k"):
        rows=[]
        for task,_,raw in tasks(group,"test"):
            tag=group+"_"+str(task)
            record=seal["sources"][tag]
            private=(root/tag).read_bytes()
            need(record["source"]==sha(raw) and record["predictions"]==sha(private))
            info=measure(raw,json.loads(private),seen)
            rows+=info
            out[tag]=summarize(info)
            print(tag,out[tag]["all"]["arms"],out[tag]["fresh"]["n"],flush=True)
        out[group]=summarize(rows)
    if len(sys.argv)==2 and sys.argv[1]=="--write":
        exclusive(D/"RESULTS.json",encode(out))
    else:
        need(encode(out)==(D/"RESULTS.json").read_bytes())
if __name__=="__main__":main()
