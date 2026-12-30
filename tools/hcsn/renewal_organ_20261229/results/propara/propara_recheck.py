"""Second route: provenance-checked author TSV and independent grid parsing.
Call only after JSON scoring with sealed permissions for this exact partition.
"""
from collections import Counter,defaultdict
from pathlib import Path
import argparse,hashlib,json,os,re
from propara_grid import keep

TSV={"train":"7ed2c5e1fbb153888d20548f3f319b336b7bafe8d9fb828c8ccec230864c2f59",
     "dev":"af82a57198201053a08021a3a6f98e82064da9e41bbde116e0a2c2c046547147",
     "test":"253ddf4757f0392a4f623f113e6116fb50469a67fd7575ade6cc50b1c7765917"}

def require(x):
    if not x:
        raise ValueError("TSV reconstruction mismatch")

def hexd(x):
    return hashlib.sha256(x).hexdigest()

def rows(root,split,seed):
    b=(root/f"grids.v1.{split}.tsv").read_bytes()
    require(hexd(b)==TSV[split])
    byid=defaultdict(list)
    for line in b.splitlines():
        if line.strip():
            pid,tail=line.split(b"\t",1)
            byid[pid].append(tail)
    result=[]
    for i,lines in enumerate(byid.values()):
        names=lines[0].decode().split("\t")[2:]
        steps=[v.decode().split("\t")[1] for v in lines if v.startswith(b"event")]
        item={"sentence_texts":steps,"participants":names}
        if not keep(item):
            continue
        # Only retained paragraphs, after the seal, have their state bytes decoded.
        table=[v.decode().split("\t")[2:] for v in lines if v.startswith(b"state")]
        require(len(table)==len(steps)+1 and all(len(row)==len(names)for row in table))
        out=[[table[t][j] for t in range(len(table))]for j in range(len(names))]
        if split=="train":
            key=i
        else:
            key=hexd(b"hepta-propara-grid-v1\x00"+split.encode()+bytes(1)+seed+i.to_bytes(4,"big"))
        result.append((key,item,out))
    return sorted(result,key=lambda z:z[0])

def canonical(s):
    return re.sub(r"\s+"," ",s.casefold()).strip()

def kind(v):
    return "abstain" if not v else "absent" if v=="-" else "unknown" if v=="?" else "named"

def change(u,v):
    if not u or not v:return "abstain"
    if u==v:return "same"
    if "-" in (u,v):return "create" if u=="-" else "destroy"
    if "?" in (u,v):return "resolution"
    return "move"

def audit(x,records):
    correct=defaultdict(set)
    counts=Counter()
    tags=Counter(); transitions=Counter()
    def record(key,value):
        if value:
            correct[key].add((i,counts[key]))
        counts[key]+=1
    require(len(x)==len(records))
    for i,(attempt,(_,inp,target)) in enumerate(zip(x,records)):
        require(len(attempt)==len(target))
        all_ok=True
        for pred,ref in zip(attempt,target):
            require(len(pred)==len(ref))
            a=list(map(canonical,pred))
            b=list(map(canonical,ref))
            for k,v in enumerate(b):
                if k==0:
                    record("initial",a[0]==v)
                    continue
                u=a[k]
                record("post",u==v)
                record("raw_post",pred[k]==ref[k])
                record("post_exists",bool(u) and (u=="-")== (v=="-"))
                record("post_tag",kind(u)==kind(v))
                record("transition",change(a[k-1],u)==change(b[k-1],v))
                tags[kind(v),kind(u)]+=1
                transitions[change(b[k-1],v),change(a[k-1],u)]+=1
                record("stable_cells" if v==b[k-1] else "changed_cells",u==v)
                if v!=b[k-1]:
                    record("changed_event",change(a[k-1],u)==change(b[k-1],v))
                if v not in ("?","-"):
                    record("named_location",u==v)
                    body=inp["sentence_texts"]
                    record("named_written" if v in canonical(" ".join(body)) else "named_unwritten",u==v)
                    if v in canonical(" ".join(body[:k])):
                        record("named_available",u==v)
            record("terminal",a[-1]==b[-1])
            record("terminal_tag",kind(a[-1])==kind(b[-1]))
            record("trajectory",a==b)
            all_ok &= a==b
        record("paragraph",all_ok)
    return counts,correct,tags,transitions

def second(root,folder,seal,program,input_hash,ref):
    raw=(folder/"seal.json").read_bytes()
    require(hexd(raw)==seal==ref["seal"])
    m=json.loads(raw)
    require(program==m["program"]==ref["program"] and m["input"]==input_hash==ref["input"])
    require(m["outputs"]==ref["outputs"] and set(m["outputs"])==set(ref["arms"]))
    pred={}
    for a,d in m["outputs"].items():
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}",a))
        blob=(folder/(a+".jsonl")).read_bytes()
        require(hexd(blob)==d)
        pred[a]=list(map(json.loads,blob.splitlines()))
    split=ref["split"]
    require(split in ("dev","test"))
    seed=bytes.fromhex(ref["order_key_after_seal"])
    r=rows(root,split,seed)
    packed=b"".join(json.dumps(z,ensure_ascii=False,separators=(",",":")).encode()+b"\n"for _,z,_ in r)
    require(hexd(packed)==input_hash)
    sets={}
    for arm,guesses in pred.items():
        c,s,t,e=audit(guesses,r)
        q=ref["arms"][arm]
        for k,score in q["scores"].items():
            require(c[k]==score["n"] and len(s[k])==score["correct"])
        for k,h in [("tags",t),("events",e)]:
            for label,row in q[k]["by_reference"].items():
                for guess,obs in row["predicted_counts"].items():
                    require(h[label,guess]==obs)
        sets[arm]=s
    for name,measures in ref["comparisons"].items():
        a,b=map(sets.get,name.split("/"))
        for k,t in measures.items():
            win=a[k]-b[k];loss=b[k]-a[k]
            require((len(win),len(loss),len(a[k]&b[k]))==(t["gain"],t["loss"],t["both_correct"]))
            d=Counter(i for i,_ in win)
            d.subtract(i for i,_ in loss)
            require(Counter(str(abs(v))for v in d.values()if v)==t["absolute_delta"])
            # Complementary integer subset-count check for paragraph signs.
            poly=[1]
            for d0 in d.values():
                z=abs(d0)
                if z:
                    poly=[i+j for i,j in zip(poly+[0]*z,[0]*z+poly)]
            numerator=sum(w for i,w in enumerate(poly)if abs(2*i+1-len(poly))>=abs(len(win)-len(loss)))
            require(sum(poly)==t["denominator"] and numerator==t["two_sided_numerator"])
    return {"verified":True,"split":split,"tsv":TSV[split],"paragraphs":len(r),
            "arms":len(sets),"contrasts":len(ref["comparisons"]),"measures":len(q["scores"]),
            "raw_input_reconstruction":True,"tag_and_event_tables":True,"paired_numerators":True}

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("predictions",type=Path)
    ap.add_argument("seal")
    ap.add_argument("program")
    ap.add_argument("input")
    ap.add_argument("report",type=Path)
    p=ap.parse_args()
    print(json.dumps(second(p.root,p.predictions,p.seal,p.program,p.input,json.loads(p.report.read_bytes())),sort_keys=True))
