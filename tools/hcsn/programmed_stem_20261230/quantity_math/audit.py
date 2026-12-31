"""Post-score audit only. No replacement candidate is used in the registered arms."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction as F
import json,re,sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent)]
from quantity_math import Machine,image
from quantity_math.syntax import clean
from quantity_math.field import CONFIGURATION
from quantity_math.score import checked,sha,verify_streams,display,OLD_SEAL,OLD_MAP,need,pack
PLAN="6957fc7989b10e44f2ebd2d14966876350cb8b9e3a7b4390abe1e35b09993aa7"
SEAL="7ba932862cf4b4a8660566a65a3a45eb2dd5e292ede459cc000ae68069dd340f"
SCORES="ab5f5b100c5c6ad285a64da1d65b69c10d8d8f18e19c9564ca577c41366d859b"
BOUNDARY=re.compile(r"(?<=[一-龥])．(?=\s*\$+\s*[0-9])")

def meta_test(m):
    n=0
    for a in range(1,9):
        for b in range(1,9):
            for c in range(1,9):
                tail=f"{a}+{b}-{c}$$"
                # The two input conventions have distinct intended meanings.
                sentence="计算．$$"+tail
                decimal="计算$$."+tail
                need(clean(sentence,CONFIGURATION)==clean(decimal,CONFIGURATION))
                x,y=F(a+b-c),F(a,10)+b-c
                need(x!=y and m.answer(sentence)==m.answer(decimal)==str(y))
                need(m.answer(BOUNDARY.sub("。",sentence))==str(x))
                need(m.answer(BOUNDARY.sub("。",decimal))==str(y))
                n+=1
    return dict(pairs=n,same_cleaned=n,different_targets=n,
                frozen_wrong_sentence=n,frozen_right_decimal=n,
                after_boundary_rewrite_correct=2*n)

def rebuild(streams,targets,subset,stress):
    valid=bad=empty=lost=missing_issued=0
    arms={}
    for k,z in streams.items():
        values=[(z[i],targets[i]) for i in subset]
        measured=[(y,t) for y,t in values if not stress or t is not None]
        valid=sum(y is not None and t is not None and F(t)==F(y) for y,t in measured)
        empty=sum(y is None for y,_ in measured)
        bad=len(measured)-valid-empty
        lost=sum(0 if y is None else 1 if t is not None and F(y)==F(t) else -4 for y,t in measured)
        missing_issued=sum(y is not None and t is None for y,t in values)
        arms[k]=[valid,bad,empty,lost,missing_issued]
    return arms

def audit(w,out,repeat):
    need(sha((D/"PLAN.sha256").read_bytes())==PLAN)
    scores=json.loads(checked(D/"RESULTS.json",SCORES))
    meta,rows=verify_streams(out,SEAL)
    need((D/"SEALED.json").read_bytes()==(out/"SEALED.json").read_bytes())
    expected={Path("SEALED.json")}|{Path(s)/(k+".json") for s,v in rows.items() for k in v}
    for path in (out,repeat):
        need(set(p.relative_to(path) for p in path.rglob("*.json"))==expected)
    need(all((out/f).read_bytes()==(repeat/f).read_bytes() for f in expected))
    held=json.loads(checked(D/"HOLDOUT.json",meta["holdout"]))
    a=w/"quantity_math/private"
    source=json.loads(checked(a/"queries.json",held["questions"]))
    key=json.loads(checked(a/"goals.json",held["goals"]))
    distinct={}
    for i,(q,(tag,value)) in enumerate(zip(source,key,strict=True)):
        if q in distinct:need(key[distinct[q]][1]==value)
        else:distinct[q]=i
    need(len(distinct)==held["distinct"])
    stress=[z[1] for z in key]
    for tag,part in scores["synthetic"].items():
        ids=[i for i,v in enumerate(key) if tag=="all" or v[0]==tag]
        need(rebuild(rows["synthetic"],stress,ids,True)==part["arms"])
    u=rebuild(rows["synthetic"],stress,distinct.values(),True)["math"]
    from quantity_tal.assess import recover
    from prepare import choices,rows as read,paths
    receipt,links,queries,prior,_=recover(w,OLD_MAP,OLD_SEAL)
    docs,h=read(paths(w)[0],labels=True)
    need(h==receipt["source"] and len(docs)==2000)
    z=rows["seen"]
    need(z["old"]==prior["complete"])
    m=Machine(image())
    categories=defaultdict(Counter)
    counterfactual=Counter()
    trace=Counter()
    targets=[]
    for i,(q,info) in enumerate(zip(queries,links,strict=True)):
        record=docs[info["at"]]
        need(record["problem"]==q)
        choiceset=choices(record["answer_option_list"]) if record["qtype"]=="single_choice" else None
        need(bool(choiceset)==info["numeric"])
        ref=record["answer_value"]
        t=choiceset.get(ref.strip()) if choiceset and type(ref) is str else None
        targets.append(t)
        y,r,proof=m.prove(q)
        need(y==z["math"][i])
        if t is not None and re.search(r"\\[a-z]+|\$",q):trace[r]+=1
        key="empty" if y is None else "missing" if t is None else "right" if y==t else "wrong"
        if proof:
            col=categories[proof["frame"]]
            col[key]+=1
            if choiceset and y not in choiceset.values():col["outside_options"]+=1
        qq=BOUNDARY.sub("。",q)
        if qq!=q:
            counterfactual["matched"]+=1
            v=m.answer(qq)
            if y!=v:
                counterfactual["changed"]+=1
                counterfactual["prior_"+key]+=1
                counterfactual["new_"+("empty" if v is None else "missing" if t is None else "right" if v==t else "wrong")]+=1
    groups={"projected":range(len(queries)),"numeric":[i for i,t in enumerate(targets) if t],
            "numeric_tex":[i for i,t in enumerate(targets) if t and re.search(r"\\[a-z]+|\$",queries[i])],
            "non_numeric":[i for i,t in enumerate(targets) if not t],"all":range(2000)}
    targets.extend([None]*(2000-len(queries)))
    for stream in z.values():stream.extend([None]*(2000-len(queries)))
    for g,ids in groups.items():need(rebuild(z,targets,ids,False)==scores["seen"][g]["arms"])
    increase=scores["seen"]["all"]["changes"]
    dev_gate=(increase.get("new_correct",0)>0 and increase.get("new_wrong",0)==0 and
              scores["seen"]["numeric_tex"]["arms"]["protected"][3]>scores["seen"]["numeric_tex"]["arms"]["old"][3])
    return dict(seal=SEAL,results=SCORES,repeated_identical_files=len(expected),
                groups_recalculated=len(groups)+len(scores["synthetic"]),all_arm_scores_reproduced=True,
                synthetic_distinct=len(distinct),synthetic_distinct_math=u,
                seen_math_issued=categories,seen_numeric_tex_stages=trace,
                after_score_boundary=counterfactual,synthetic_pairs=meta_test(m),dev_gate=dev_gate)

if __name__=="__main__":
    _,w,f,r=sys.argv
    sys.stdout.buffer.write(display(audit(*[Path(x).resolve() for x in [w,f,r]])))
