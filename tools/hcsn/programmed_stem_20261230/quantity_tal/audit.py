"""Reconstruct the retained order, and independently detect overlap via trigram postings."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
import json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import verified,sha,need,paths,lock,display,SIZE
from prepare import rows,clean,choices,in_scope,examples
from prior import old
from quantity_external.rules import feature,family

def overlap(refs,questions):
    h=len(refs)
    traced=refs+questions
    arrays=[feature(q) for q in traced]
    seq=set()
    for j,(_,signature) in enumerate(arrays):
        if not signature:continue
        if j>=h:need(signature not in seq,"order collision")
        seq.add(signature)
    summary={}
    for channel,name in enumerate(("plain","numbers_removed","renamed")):
        sizes=[]
        posting=defaultdict(list)
        literal=set()
        similar=0
        maximum=Fraction(0)
        for j,(views,_) in enumerate(arrays):
            z=views[channel]
            trips=set(zip(z,z[1:],z[2:]))
            if j>=h:
                need(z and z not in literal,"collision")
                count=Counter()
                for token in trips:count.update(posting.get(token,()))
                for i,matches in count.items():
                    total=len(trips)+sizes[i]-matches
                    need(5*matches<4*total,"near collision")
                    if 5*matches>=3*total:
                        similar+=1
                        maximum=max(maximum,Fraction(matches,total))
            for token in trips:posting[token].append(j)
            literal.add(z)
            sizes.append(len(trips))
        summary[name]=dict(pairs_at_least_60pct=similar,maximum_if_at_least_60pct=str(maximum) if similar else None)
    return summary

def audit(w,panel):
    p,_=paths(w)
    meta=json.loads(verified(p/"panel.json",panel))
    need(meta["plan"]==lock(w) and meta["total"]==SIZE)
    questions=json.loads(verified(p/"questions.json",meta["questions"]))
    links=json.loads(verified(p/"mapping.json",meta["mapping"]))
    need(len(questions)==len(links)==meta["kept"]==len(set(r["at"] for r in links)))
    need(questions==sorted(questions,key=lambda q:sha(b"tal.inference.1\0"+q.encode())))
    ids,docs=examples(p)
    records,key=rows(p)
    need(key==meta["source"])
    for q,r in zip(questions,links,strict=True):
        record=records[r["at"]]
        need(record["problem"]==q and clean(q) is None)
        need(not any(str(record[x]) in ids for x in ("qid","queId")))
        need(family(q)==r["family"] and in_scope(q)==r["scope"])
        need(r["numeric"]==(record["qtype"]=="single_choice" and choices(record["answer_option_list"]) is not None))
    old_rows,h=old(w)
    need(h==json.loads((D/"HISTORY.json").read_bytes()))
    comp=overlap(old_rows+docs,questions)
    n=len(questions)
    return dict(panel=panel,plan=meta["plan"],verified=n,quarantined=SIZE-n,prior_pairs=(len(old_rows)+len(docs))*n,
                self_pairs=n*(n-1)//2,proximity=comp,labels_read=False)

if __name__=="__main__":
    _,w,panel=sys.argv
    sys.stdout.buffer.write(display(audit(Path(w).resolve(),panel)))
