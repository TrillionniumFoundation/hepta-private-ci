"""Scoring only. Verify all sealed streams before grounding any answer."""
from pathlib import Path
import sys,json
from fractions import Fraction as F
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from replay import fixed,verified,display,need,pack,sha,MAIN,PANELS,PAGE,ARMS,BITS,bare
from quantity_external.judge import (load_all,paths,question,reference,rows,sources,
                                    read_blob,counts,changed)
LOCKS={
 "primary":("b08da46c7d7cde36e0dfacb3030ba5cdf932ac60fcf52ce24aab113e7670b49e",
            "38e4bdb1f3ddefeacbecceebbe9f63fc1b40ce6b78bf193196ab02bad9ba8cef"),
 "challenge":("24b7a0823c8e1229130298fc32f5f55320d5c37c86d8e3620b65b410561584e5",
              "d3090a8bbfd9977c72ce413c73d27970ced2cd9428b861f0f8a56272b34ae9af")}

def recover(work,folder,digest):
    record=json.loads(verified(folder/"SEALED.json",digest))
    need(record["plan"]==fixed(work) and record["field"]==BITS and record["page"]==PAGE)
    need(record["primary"]==MAIN and set(record["panels"])==set(PANELS))
    streams={}
    for key in PANELS:
        row=record["panels"][key]
        question,old=bare(work,key)
        need(row["n"]==len(question) and set(row["runs"])==set(ARMS))
        need(row["questions"]==PANELS[key][-2])
        vals={}
        for arm in ARMS:
            r=row["runs"][arm]
            raw=verified(folder/key/(arm+".json"),r["digest"])
            a=json.loads(raw)
            need(type(a) is list and len(a)==len(old) and pack(a)==raw)
            need(sum(v is not None for v in a)==r["issued"])
            need(all(v is None or type(v) is str and str(F(v))==v for v in a))
            vals[arm]=a
        need(vals["old"]==old==vals["protect_zero"] and not any(vals["zero"]))
        need(vals[MAIN]==vals["protect_formula"] and vals["guarded"]==vals["formula"])
        for arm in ("guarded","formula","zero","explicit","permissive"):
            combined=vals[MAIN if arm=="guarded" else "protect_"+arm]
            need(all(j==(o if o is not None else k) for o,j,k in zip(old,combined,vals[arm])))
        streams[key]=vals
    return streams

def gold(work,key):
    queries,old=bare(work,key)
    if key=="previous":
        raw=verified(work/"quantity_next/private/labels.json",
            "7429a6b8556b96dcdd89dc600ff57b8f121fc90d422a84a3092fa342ea8e765b")
        items=json.loads(raw)
        return [z["target"] for z in items],[z["lang"] for z in items]
    arms,meta=load_all(work,key,*LOCKS[key])
    need(arms[MAIN]==old)
    folder,area=paths(work,key)
    links=json.loads(verified(folder/"map.json",meta["mapping"]))
    bank={}
    for spec in sources(key):
        raw=read_blob(folder,spec)
        need(sha(raw)==meta["corpus"][spec["config"]])
        bank[spec["config"]]=rows(work,spec,raw,with_labels=True)
    truth=[]
    for q,r in zip(queries,links,strict=True):
        record=bank[r["source"]][r["index"]]
        need(question(record)==q)
        truth.append(reference(key,record))
    return truth,[z["source"] for z in links]

def review(work,folder,digest):
    streams=recover(work,folder,digest)
    results={}
    for key,data in streams.items():
        expected,src=gold(work,key)
        n=len(data[MAIN])
        need(len(expected)==len(src)==n)
        parts={"all":list(range(n))}
        numeric=[i for i,t in enumerate(expected) if t is not None]
        if len(numeric)<n:parts["numeric"]=numeric
        for label in sorted(set(src)):
            if len(set(src))>1:parts[label]=[i for i,s in enumerate(src) if s==label]
        groups={}
        for g,idx in parts.items():
            stats={}
            for arm in ARMS:
                z=counts(data[arm],expected,idx)
                stats[arm]=[z[v] for v in ("correct","wrong","issued","net")]
                need(stats[arm][0]==sum(data[arm][i]==expected[i]!=None for i in idx))
            change=changed(data[MAIN],data["old"],expected,idx)
            need(set(change)<={"null_to_hit","null_to_miss"})
            groups[g]=dict(n=len(idx),arms=stats,gain=stats[MAIN][3]-stats["old"][3],
                changes=change,notation_repair=changed(data[MAIN],data["protect_explicit"],expected,idx),
                previous_conflicts=sum(data["old"][i] is not None and data["guarded"][i] is not None
                 and data["old"][i]!=data["guarded"][i] for i in idx),
                unscoreable_issued=sum(expected[i] is None and data[MAIN][i] is not None for i in idx),
                net_positive=stats[MAIN][3]>0,minimum_issued=(3*len(idx)+19)//20,
                enough=20*stats[MAIN][2]>=3*len(idx))
        results[key]=groups
    dev=results["primary"]["all"]
    return dict(sealed=digest,columns=["correct","wrong","issued","net"],main=MAIN,panels=results,
                development_gate=dev["enough"] and dev["net_positive"],
                cross_panel_nonloss=all(g["gain"]>=0 for name in ("challenge","previous")
                      for g in results[name].values()),blind=False)

if __name__=="__main__":
    _,work,folder,seal=sys.argv
    sys.stdout.buffer.write(display(review(Path(work).resolve(),Path(folder).resolve(),seal)))
