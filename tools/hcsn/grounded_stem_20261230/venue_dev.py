"""Development support for named-entity binding. Uses only the two known suites and validation."""
import json,sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import venue_sensor as v
import bitod_eval as b
from booking_trial import pin
from booking_desk_gate import lines
from booking_next import TOPICS,REFERENCE
D=Path(__file__).resolve().parent


def known(root):
    for lang in ("en","zh"):
        source,docs=b.dataset(root/(lang+"_valid.json"),None)
        import booking_strict as old
        for n,doc in enumerate(docs):
            for (h,t),(gold,q,tags) in zip(b.visible([doc]),b.references([doc]),strict=True):
                if q is not None:
                    x=old.predict(h,t)
                    yield "public",lang,n,h,t,x,q["name"]
    import booking_reg_policy as reg
    tickets={z["row"]:z["details"] for z in lines(D/"booking_tickets.jsonl","a9f4be6dbe7017acb768bc481b6f3a345685aa56f43d0eafd6345ea1e8a6cb7e")}
    for name,topic,ref in [
      ("pilot",lines(D/"booking_topics.jsonl","0808c7579b6f370fd2806d5445cf9bb187ed079455a9683a2d5182e548542bce"),tickets),
      ("new",lines(D/"booking_next_topics.jsonl",TOPICS),
         {r["row"]:r["expected"] for r in lines(D/"booking_next_reference.jsonl",REFERENCE) if r["expected"]["commit"]})]:
        for i,case in enumerate(topic):
            if i not in ref:
                continue
            h,t=case["history"],case["utterance"]
            x=reg.predict(h,t)
            yield name,("zh" if v.old._ZI.search(str(case)) else "en"),i,h,t,x,ref[i]["venue"]


def rows(root):
    for src,lang,n,h,t,x,name in known(root):
        target=v.key(name)
        options=v.observe(h,t,x["intent"],x["name"])
        prev=v.key(x["name"])==target if x["name"] else False
        valid=any(v.key(c)==target for c,f in options)
        present=any(target in v.key(z) for _,z in [*h,("USER",t)])
        yield src,lang,n,x["commit"],prev,valid,present,[(v.key(c)==target,list(f)) for c,f in options]


def profile(root):
    result={}
    for src,lang,n,sent,prev,valid,present,opts in rows(root):
        counts=result.setdefault(src+"_"+lang,Counter())
        counts["cases"]+=1
        counts["offered"]+=sent
        counts["old_match"]+=prev
        counts["available"]+=valid
        counts["literal_in_turn"]+=present
        counts["old_only"]+=prev and not valid
        counts["in_pool_not_old"]+=valid and not prev
        counts["max_candidates"]=max(counts["max_candidates"],len(opts))
        if opts:
            ranked=sorted([(sum(a*b for a,b in zip(v.INITIAL,k,strict=True)),i,ok) for i,(ok,k) in enumerate(opts)],reverse=True)
            if ranked[0][0]>0 and (len(ranked)==1 or ranked[0][0]!=ranked[1][0]):
                counts["first"]+=ranked[0][-1]
            else:
                counts["ambiguous"]+=1
        else:
            counts["empty"]+=1
    return result


if __name__=="__main__":
    print(json.dumps(profile(Path(sys.argv[1])),sort_keys=True))
