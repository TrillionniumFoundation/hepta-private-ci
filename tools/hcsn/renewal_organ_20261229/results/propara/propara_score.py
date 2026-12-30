"""ProPara independent blind grid scorer. No third-party dependencies.
The JSON reference reader runs only after program, seal, projection, roster,
shapes and every output digest have passed their checks.
"""
import argparse,json,os,re
from pathlib import Path
from collections import Counter
from propara_grid import (DIGEST,REV,projected,salt,grid,axes,denominators,check,
                          sha,jsonb,source,visible,write)
ARM=re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,47}")
H=re.compile("[0-9a-f]{64}")
TAGS=("absent","unknown","named")
DELTA=("same","create","destroy","move","resolution")
MEASURES=("post","raw_post","terminal","initial","trajectory","paragraph",
          "post_tag","post_exists","named_location","transition",
          "changed_cells","stable_cells","changed_event","named_written",
          "named_available","named_unwritten","terminal_tag")

def norm(s):
    return " ".join(s.casefold().split())

def tag(s):
    if not s:return "abstain"
    if s=="-":return "absent"
    if s=="?":return "unknown"
    return "named"

def event(a,b):
    if not a or not b:return "abstain"
    if a==b:return "same"
    if a=="-":return "create"
    if b=="-":return "destroy"
    if a=="?" or b=="?":return "resolution"
    return "move"

def distinct(pairs):
    d={}
    for k,v in pairs:
        check(k not in d,"duplicate key")
        d[k]=v
    return d

def validate(base,split,private,folder,seal,program,input_hash,pairs):
    check(split in ("dev","test"),"expected held-out partition")
    check(all(H.fullmatch(s) for s in (seal,program,input_hash)),"hash format")
    sb=(folder/"seal.json").read_bytes()
    check(sha(sb)==seal,"seal")
    m=json.loads(sb,object_pairs_hook=distinct)
    check(m["input"]==input_hash and m["program"]==program,"program/input")
    check(type(m["outputs"])is dict and m["outputs"],"empty output roster")
    seed=(private/"order.key").read_bytes()
    pub=json.loads((private/"identity.json").read_bytes())
    check(pub["source_sha256"]==DIGEST[split] and pub["split"]==split,"split")
    check(pub["order_commitment"]==sha(salt(split,seed)),"key")
    data=(private/"input.jsonl").read_bytes()
    check(sha(data)==input_hash==pub["projection"]["sha256"],"input digest")
    order=projected(base,split,seed)
    check(data==b"".join(jsonb(v) for _,v in order),"source reconstruction")
    pred={}
    for k,v in m["outputs"].items():
        check(ARM.fullmatch(k) and H.fullmatch(v),"output name or digest")
        b=(folder/(k+".jsonl")).read_bytes()
        check(sha(b)==v and b.endswith(b"\n"),"output digest/terminator")
        lines=b[:-1].split(b"\n")
        check(len(lines)==len(order),"output row count")
        a=[json.loads(t.decode("utf8")) for t in lines]
        check(all(grid(r,x) for (_,r),x in zip(order,a)),"output shape")
        pred[k]=a
    check(len(pairs)==len(set(pairs)),"duplicate comparison")
    for pair in pairs:
        u,v=pair.split("/")
        check(u in pred and v in pred and u!=v,"comparison")
    return order,pred,m,seed

def references(base,split,order):
    lines=source(base,split)
    target=[]
    for i,row in order:
        x=json.loads(lines[i])
        check(row==visible(lines[i]),"visible fields")
        y=x["states"]
        check(grid(row,y) and all(norm(v) for seq in y for v in seq),"bad reference")
        target.append(y)
    return target

def eval_arm(order,pred,ref):
    hits={k:[] for k in MEASURES}
    ct=Counter()
    tags=Counter()
    events=Counter()
    exists=Counter()
    for (_,row),attempt,truth in zip(order,pred,ref,strict=True):
        par={k:[] for k in MEASURES}
        text=norm(" ".join(row["sentence_texts"]))
        seqs=[""]+[norm(" ".join(row["sentence_texts"][:j+1])) for j in range(len(row["sentence_texts"]))]
        for x0,y0 in zip(attempt,truth,strict=True):
            x=list(map(norm,x0))
            y=list(map(norm,y0))
            par["initial"].append(x[0]==y[0])
            par["trajectory"].append(x==y)
            par["terminal"].append(x[-1]==y[-1])
            par["terminal_tag"].append(tag(x[-1])==tag(y[-1]))
            for j in range(1,len(y)):
                a,b=x[j],y[j]
                ta,tb=tag(a),tag(b)
                et,ey=event(x[j-1],a),event(y[j-1],b)
                ea="abstain" if not a else ("absent" if a=="-" else "present")
                eb="absent" if b=="-" else "present"
                tags[tb,ta]+=1
                events[ey,et]+=1
                exists[eb,ea]+=1
                par["post"].append(a==b)
                par["raw_post"].append(x0[j]==y0[j])
                par["post_tag"].append(ta==tb)
                par["post_exists"].append(ea==eb)
                par["transition"].append(et==ey)
                par["stable_cells" if ey=="same" else "changed_cells"].append(a==b)
                if ey!="same":
                    par["changed_event"].append(et==ey)
                if tb=="named":
                    par["named_location"].append(a==b)
                    par["named_written" if b in text else "named_unwritten"].append(a==b)
                    if b in seqs[j]:
                        par["named_available"].append(a==b)
                ct["post_abstentions"]+=int(not a)
                ct["predicted_named"]+=int(ta=="named")
                ct["predicted_named_not_substring"]+=int(ta=="named" and a not in text)
                ct["terminal_abstentions"]+=int(j==len(y)-1 and not a)
        par["paragraph"].append(all(par["trajectory"]))
        for k in MEASURES:
            hits[k].append(par[k])
    def tally(L):
        num=sum(sum(x) for x in L)
        den=sum(len(x) for x in L)
        return {"n":den,"correct":num,"accuracy":num/den if den else None}
    return hits,{"scores":{k:tally(s) for k,s in hits.items()},
        "extra_counts":dict(ct),
        "macro_paragraph_post":sum(sum(x)/len(x) for x in hits["post"])/len(order),
        "tags":confusion(tags,TAGS),"existence":confusion(exists,("absent","present")),
        "events":confusion(events,DELTA)}

def confusion(tab,labels):
    rows={}; f1=[]
    for a in labels:
        cols={b:tab[a,b] for b in (*labels,"abstain")}
        tp=tab[a,a]
        predicted=sum(tab[b,a] for b in labels)
        support=sum(cols.values())
        score=2*tp/(predicted+support) if predicted+support else 0.0
        rows[a]={"predicted_counts":cols,"support":support,"f1":score}
        f1.append(score)
    return {"by_reference":rows,"macro_f1_fixed_classes":sum(f1)/len(f1)}

def compare(A,B):
    out={}
    for k in MEASURES:
        win=loss=both=n=0
        ds=[]
        for u,v in zip(A[k],B[k],strict=True):
            ds.append(sum(u)-sum(v))
            for x,y in zip(u,v,strict=True):
                win+=int(x>y)
                loss+=int(x<y)
                both+=int(x and y)
                n+=1
        hist=Counter(abs(d) for d in ds if d)
        # Each paragraph votes once by flipping the sign of its total.
        cnt=Counter({0:1})
        for d in filter(bool,ds):
            tmp=Counter()
            for old,c in cnt.items():
                tmp[old+d]+=c
                tmp[old-d]+=c
            cnt=tmp
        numerator=sum(c for d,c in cnt.items() if abs(d)>=abs(win-loss))
        denominator=1<<sum(hist.values())
        check(sum(ds)==win-loss and denominator==sum(cnt.values()),"cluster accounting")
        out[k]={"n":n,"gain":win,"loss":loss,"delta":win-loss,"both_correct":both,
                "paragraphs":len(ds),"better":sum(d>0 for d in ds),"worse":sum(d<0 for d in ds),
                "tied":sum(d==0 for d in ds),"absolute_delta":dict(hist),
                "two_sided_numerator":numerator,"denominator":denominator,"p_two_sided":numerator/denominator}
    return out

def overlap(root,order):
    train=projected(root,"train")
    paragraphs={tuple(norm(x)for x in v["sentence_texts"])for _,v in train}
    sents={norm(x) for _,v in train for x in v["sentence_texts"]}
    names={norm(x) for _,v in train for x in v["participants"]}
    return {"train_text_seen":sum(tuple(norm(x)for x in v["sentence_texts"])in paragraphs for _,v in order),
            "train_sentence_seen":sum(norm(x) in sents for _,v in order for x in v["sentence_texts"]),
            "train_participant_seen":sum(norm(x) in names for _,v in order for x in v["participants"]),
            "distinct_inputs":len({jsonb(v) for _,v in order})}

def score(root,split,private,folder,seal,program,input_hash,pairs):
    order,pred,m,seed=validate(root,split,private,folder,seal,program,input_hash,pairs)
    truth=references(root,split,order)
    hits={}; arms={}
    for k,a in pred.items():
        hits[k],arms[k]=eval_arm(order,a,truth)
    comparisons={p:compare(hits[p.split("/")[0]],hits[p.split("/")[1]]) for p in pairs}
    return {"split":split,"source":REV,"source_sha256":DIGEST[split],"input":input_hash,
            "seal":seal,"program":program,"outputs":m["outputs"],"order_key_after_seal":seed.hex(),
            "dimensions":denominators(order),"overlap":overlap(root,order),"arms":arms,
            "comparisons":comparisons}

if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("split",choices=["dev","test"])
    p.add_argument("private",type=Path)
    p.add_argument("predictions",type=Path)
    p.add_argument("seal")
    p.add_argument("program")
    p.add_argument("input")
    p.add_argument("report",type=Path)
    p.add_argument("comparisons",nargs="*")
    a=p.parse_args()
    rec=score(a.root,a.split,a.private,a.predictions,a.seal,a.program,a.input,a.comparisons)
    print(write(a.report,jsonb(rec)))
