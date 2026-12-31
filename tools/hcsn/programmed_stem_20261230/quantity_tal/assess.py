"""Only after publication of all answer stream digests. Retain all source positions."""
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
import sys,json,re
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import MAIN,ARMS,sha,need,paths,verified,display,lock,SIZE,pack,PAGE,BITS,BRIDGE,LAYER
from prepare import rows,choices
from quantity_external.judge import counts,changed

def recover(w,panel,submission):
    p,a=paths(w)
    meta=json.loads(verified(p/"panel.json",panel))
    sealed=json.loads(verified(a/"first/SEALED.json",submission))
    need(lock(w)==sealed["plan"]==meta["plan"])
    need(sealed["n"]==meta["kept"] and meta["total"]==SIZE)
    need(meta["primary"]==sealed["primary"]==MAIN)
    need(meta["questions"]==sealed["questions"] and sealed["readout"]==LAYER)
    need(set(meta["arms"])==set(ARMS)==set(sealed["runs"]) and sealed["pages"]==[BITS,BRIDGE,PAGE])
    texts=json.loads(verified(a/"heldout.json",meta["questions"]))
    links=json.loads(verified(p/"mapping.json",meta["mapping"]))
    need(len(links)==len(texts)==len(set(r["at"] for r in links))==meta["kept"])
    streams={}
    for arm in ARMS:
        rec=sealed["runs"][arm]
        raw=verified(a/"first"/(arm+".json"),rec["digest"])
        ys=json.loads(raw)
        need(type(ys) is list and raw==pack(ys) and len(ys)==len(texts))
        need(all(v is None or (type(v) is str and str(F(v))==v) for v in ys))
        need(sum(z is not None for z in ys)==rec["issued"])
        streams[arm]=ys
    need(streams["parent"]==streams["parent_formula"])
    need(streams["initial"]==streams["direct"])
    need(all(a is None or a==b for a,b in zip(streams["strict"],streams[MAIN])))
    return meta,links,texts,streams,sealed

def score(w,panel,submission):
    meta,links,texts,streams,sealed=recover(w,panel,submission)
    docs,corpus=rows(paths(w)[0],labels=True)
    need(corpus==meta["source"])
    truth=[]
    invalid=Counter()
    for q,r in zip(texts,links,strict=True):
        row=docs[r["at"]]
        need(q==row["problem"])
        mapping=choices(row["answer_option_list"]) if row["qtype"]=="single_choice" else None
        need((mapping is not None)==r["numeric"])
        key=row["answer_value"]
        if mapping is None:
            invalid["non_numeric_options"]+=1
            truth.append(None)
        elif type(key) is str and key.strip() in mapping:
            truth.append(mapping[key.strip()])
        else:
            invalid["invalid_key"]+=1
            truth.append(None)
    n=len(truth)
    for arm in ARMS:streams[arm].extend([None]*(SIZE-n))
    truth.extend([None]*(SIZE-n))
    parts={"all":list(range(SIZE)),"projected":list(range(n))}
    for name,test in {
        "numeric":lambda z:z["numeric"],"not_numeric":lambda z:not z["numeric"],
        "trigger":lambda z:z["scope"],"numeric_trigger":lambda z:z["numeric"] and z["scope"],
        "strict_surface":lambda z:z["older_filter"]=="pass",
        "other_surface":lambda z:z["older_filter"]!="pass"}.items():
        parts[name]=[i for i,r in enumerate(links) if test(r)]
    for name in set(r["family"] for r in links):
        parts["family_"+name]=[i for i,r in enumerate(links) if r["family"]==name]
    metrics={}
    for key,indices in parts.items():
        output={}
        for name,vals in streams.items():
            z=counts(vals,truth,indices)
            need(z["net"]==sum(0 if vals[i] is None else 1 if vals[i]==truth[i] else -4 for i in indices))
            output[name]=[z[c] for c in ("issued","correct","wrong","net")]
        changes=changed(streams[MAIN],streams["parent"],truth,indices)
        metrics[key]=dict(n=len(indices),target_present=sum(truth[i] is not None for i in indices),arms=output,
                     parent_changes=changes,issued_unscorable=sum(streams[MAIN][j] is not None and truth[j] is None for j in indices),
                     minimum_issued=(len(indices)*3+19)//20)
    def passed(group):
        g=metrics[group]
        own=g["arms"][MAIN]
        return bool(g["n"]>=30 and own[0]>=g["minimum_issued"] and own[3]>0 and
                    own[3]>=g["arms"]["parent"][3] and not invalid["invalid_key"] and not sealed["exceptions"])
    decisive=sum(x is not None and x==t and x!=y for x,t,y in zip(streams["strict"],truth,streams["parent"]))
    hard=metrics["all"]["arms"]
    return dict(plan=meta["plan"],panel=panel,submission=submission,main=MAIN,
                columns=["issued","correct","wrong","net"],uncertain=invalid,
                quarantined=SIZE-n,groups=metrics,whole_gate=passed("all"),numeric_gate=passed("numeric"),
                new_correct_from_continuation=decisive,chain_gain=hard[MAIN][3]-hard["parent"][3],
                improved_by_continuation=bool(decisive and hard[MAIN][3]>hard["parent"][3] and passed("all")),
                no_accepted_continuation=not hard["strict"][0])

if __name__=="__main__":
    _,w,panel,submission=sys.argv
    sys.stdout.buffer.write(display(score(Path(w).resolve(),panel,submission)))
