"""Development replay of the two approved MASSIVE 1.1 test views, using aggregate metrics."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
if __package__:
    from . import field as f
else:
    import field as f
from bilingual.evaluate import grade,load
from bilingual.lex import encode as legacy

HERE=Path(__file__).resolve().parent
LOCALES=("en-US","zh-CN")
# Stored aggregate decisions from the two previous development runs. Evaluation only.
EARLIER={
    "en-US":("159c32864be893fa3399c7f58bb29faca85b68c32ea35952f206f6e3ec54c0d9",
             "5aeadeb9beb44813701920ac602b3a4ed85785c2d53f2af50b5420c87e4f1ce6"),
    "zh-CN":("52f3e876f014615073b7425ebe32ba189baa75e54cc72cccc640768b9d9d827e",
             "69875551f622b84bf80a6482222a3f8560b35b1049c86d555e74efc22f6083ee")}


def check(ok,message):
    if not ok:
        raise ArithmeticError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def compare(new,old,gold):
    same=new==old
    valid=gold>=0
    fixed=(~same)&(new==gold)
    harmed=(~same)&(old==gold)
    return dict(changed=int((~same).sum()),positive_fixed=int((fixed&valid).sum()),
         positive_regressed=int((harmed&valid).sum()),negative_fixed=int((fixed&~valid).sum()),
         negative_regressed=int((harmed&~valid).sum()))


def audit(rows,reference):
    t=[text for _,text,_ in rows]
    x=[f.encode(text) for text in t]
    prior=[legacy(text,f.params()) for text in t]
    w=f.assets()[3]
    score={key:np.stack([f.infer(a,key) for a in x]) for key in f.ARMS}
    pred={k:np.array([f.choose(a,b,w) for a,b in zip(x,v,strict=True)],dtype='i1') for k,v in score.items()}
    for arm in f.ARMS:
        check(np.array_equal(f.predict_batch(iter(t),arm),pred[arm]),"public API drift")
    pred["legacy"]=np.array([f.choose(a,f.infer(a,"clock"),f.params()) for a in prior],dtype="i1")
    for arm,kw in [("unscoped",dict(scoped=False)),("scoped",dict(refined=False))]:
        earlier=[f.encode(text,**kw) for text in t]
        pred[arm]=np.array([f.choose(a,f.infer(a,"clock"),w) for a in earlier],dtype="i1")
    evidence_diff=np.array([not np.array_equal(a,b) for a,b in zip(x,prior,strict=True)])
    clock=pred["clock"]
    check(not ((clock!=pred["legacy"])&~evidence_diff).any(),"unchanged evidence drift")
    # Only the evaluation below sees labels or sample membership.
    y=np.array([f.LABELS.index(l) if l in f.LABELS else -1 for _,_,l in rows])
    choices={k:grade(v,y) for k,v in pred.items()}
    check(choices["legacy"]==reference,"original baseline")
    pairs={k:compare(clock,v,y) for k,v in pred.items() if k!="clock"}
    role_max=np.stack([a.max(0) for a in x])
    obj=role_max[:,:3]>=w["minimum_object"]
    ok=((role_max[:,6]<w["outside"])&(obj.sum(1)==1)&
        ((role_max[:,6]<w["veto"])|(role_max[:,:3].max(1)>role_max[:,6])))
    check(not ((clock>=0)&~ok).any(),"gate bypass")
    act=role_max[:,3:6]>=w["minimum_action"]
    collapsed=ok&~obj[:,2]&act.any(1)&~np.any(act&(score["clock"][:,3:6]!=0),axis=1)
    act[~act.any(axis=1),0]=True
    allowed=np.c_[obj[:,0,None]&act,obj[:,1,None]&act,obj[:,2]]&ok[:,None]
    nondeg=allowed[np.arange(len(y)),y]&(y>=0)
    allzero=np.array([not a.any() for a in x])
    check(not np.any(clock[allzero]>=0),"zero evidence accepted")
    a=choices["clock"]
    fp=Counter(label for (_,_,label),correct,proposed in zip(rows,y,clock,strict=True)
              if correct<0 and proposed>=0)
    criteria=dict(positive_rate=10*a["correct"]>=7*a["n"],
                  negative_rate=100*a["false_positive"]<=a["negative"],
                  macro_advantage=all(a["macro"]>choices[k]["macro"] for k in f.ARMS if k!="clock"))
    return dict(n=len(t),classification=choices,clock_vs=pairs,criteria=criteria,
        evidence_changed=int(evidence_diff.sum()),unchanged_rows=int((~evidence_diff).sum()),
        zero_fallback_with_cues=int(collapsed.sum()),nondegenerate_upper_bound=int(nondeg.sum()),support_passing_object_gate=int((ok&(y>=0)).sum()),
        negatives_passing_object_gate=int((ok&(y<0)).sum()),
        multi_action_support=int(((allowed.sum(1)>1)&(y>=0)).sum()),
        zero_inputs=int(allzero.sum()),false_positives_by_group=fp,
        max_abs_change_vs_clock={k:float(np.max(abs(v-score["clock"]))) for k,v in score.items() if k!="clock"},
        changed_score_rows={k:int(np.any(v!=score["clock"],axis=1).sum()) for k,v in score.items() if k!="clock"})


def run(path):
    data=load(path)
    check(set(data)==set(LOCALES) and all(len(x)==2974 for x in data.values()),"unexpected view")
    old=json.loads((f.ROOT/"bilingual/RESULTS.json").read_bytes())["language"]
    results={}
    for locale in LOCALES:
        results[locale]=audit(data[locale],old[locale]["outcomes"]["hia48"])
        check(tuple(results[locale]["classification"][key]["digest"] for key in ("unscoped","scoped"))
              ==EARLIER[locale],"previous development version drift")
        print(locale,[(k,v["correct"],v["false_positive"],round(v["macro"],6))
                       for k,v in results[locale]["classification"].items()],flush=True)
    return dict(version=f.VERSION,evidence=[*f.ROLES],labels=[*f.LABELS,"rejected_or_unsupported"],
        files={name:digest(HERE/name) for name in ("field.py","parameters.py","WEIGHTS.json","evaluate.py")},
        development=results,meets_rates=all(v["criteria"]["positive_rate"] and v["criteria"]["negative_rate"]
                           for v in results.values()),
        strict_clock_advantage=all(v["criteria"]["macro_advantage"] for v in results.values()),
        executed=False,authority="DENY_ALL")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("view",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    blob=(json.dumps(run(args.view),sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    output=HERE/"RESULTS.json"
    if args.save:
        with output.open("xb") as out:
            out.write(blob)
    else:
        check(blob==output.read_bytes(),"replay mismatch")
    print(output.name,sha256(blob).hexdigest())
