"""Apply earlier fixed 14-action students on the paired simulator-mode records."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

import bridge as br
from grow_trial import dump
from mode_scope import DOMAINS,INDEX,LOCK,MODES,PLAN,load_mode,original,sources
from roles_fit import run,predict,MODES as HEADS
from roles_input import matrix,MODULES
from teachers import HERE,require
from tele_data import TOPICS,partition
from workflow_eval import measure,grouped
from workflow_fit import AMOUNTS,PILOTS,TARGETS

ROUTES=tuple(i+j for i,j in product(MODULES,repeat=2))
METHODS=(*ROUTES,"flat","reply","all","learned")
COUNTS=("hits","right_tool","wrong_name","false_tool","miss","called","fifths")
RATES=("full","tools","reply","binary")
PRIMARY="workflow_op_128"
SCOPE="0e49ec27983c6705a25e9738782a4ac94f9cd1da40d710d9074f7d5bec468b75"


def receipt(d,y,g):
    m=measure(y,d,g)
    calls=m["right_tool"]+m["wrong_name"]+m["false_tool"]
    require(calls==int((d>0).sum()),"calls")
    # A correct tool earns one unit, any call costs one fifth.
    m.update(called=calls,fifths=5*m["right_tool"]-calls)
    return {k:m[k] for k in (*RATES,*COUNTS)}


def sumtable(tables):
    z=list(tables)
    require(len(z)>0 and all(set(t)==set(METHODS) for t in z),"records")
    return {m:{k:sum(t[m][k] for t in z)/len(z)
               if k in RATES else sum(t[m][k] for t in z)
               for k in (*RATES,*COUNTS)} for m in METHODS}


def upper(y,g):
    ok=y<14
    # On unrepresentable labels choose reply to avoid a fee.
    oracle=np.where(ok,y,0)
    a=receipt(oracle,y,g)
    require(a["full"]==grouped(g["full"],ok) and
            a["tools"]==grouped(g["tools"],ok) and a["hits"]==int(ok.sum()),"dictionary")
    return {k:a[k] for k in ("hits","full","tools","fifths")}


def student(x,y,g,model):
    heads,route=model
    pred={k:predict(x,k,heads[k]) for k in HEADS}
    result={k:receipt(pred[k],y,g) for k in ("all","flat")}
    result["reply"]=receipt(np.zeros(len(x),dtype=np.int64),y,g)
    for a,b in ROUTES:
        result[a+b]=receipt(np.where(x[:,0],pred[b],pred[a]),y,g)
    result["learned"]=result[route]
    for a,b in ROUTES:
        for k in (*RATES,*COUNTS):
            require(result[a+b][k]+result["UU"][k]==result[a+"U"][k]+result["U"+b][k],"role identity")
    return result


def grade(study,obs,teacher,left,selected,expected):
    examples=study.collect(teacher,2)
    p=br.panel(study,teacher,2)
    x=matrix(examples,obs)
    y=np.array([r.y for r in examples])
    require(study.blocks==left.blocks and study.cluster==left.cluster and tuple(r.sample for r in examples)==p.sample
            and (x[:,:65]==p.raw).all(),"aligned")
    require(len(y)==expected["n"] and int((y==14).sum())==expected["outside"]
            and int((y>0).sum())==expected["tools"] and int((x[:,0]==0).sum())==expected["user"],"support")
    cap=upper(y,p.group)
    scores=[student(x,y,p.group,selected[pilot]) for pilot in PILOTS]
    for score in scores:
        require(all(m[k]<=bound for k,bound in cap.items() for m in score.values()),"above ceiling")
    result=sumtable(scores)
    if not expected["user"]:
        require(all(result[a+b]==result["U"+b] for a,b in ROUTES),"single trigger")
    return dict(support=expected,upper=cap,scores=result)


def evaluate(folds,has_user,changed):
    require(len(folds)==6,"six folds")
    s=sumtable(r["scores"] for r in folds.values())
    stats={m:sum(t["support"][m] for t in folds.values()) for m in ("n","user","tools","outside","tasks","supported")}
    cap={k:sum(t["upper"][k] for t in folds.values()) for k in ("hits","full","tools","fifths")}
    for k in ("full","tools"):
        cap[k]/=6
    for k in ("hits","fifths"):
        cap[k]*=2
    require(stats["n"]-stats["outside"]==cap["hits"]//2,"coverage")
    a=s["UT"]
    rivals=[k for k in METHODS if k!="UT"]
    best=max(rivals,key=lambda k:s[k]["fifths"])
    counts={k:sum(v["scores"]["UT"]["fifths"]>v["scores"][k]["fifths"] for v in folds.values())
            for k in ("flat","reply","learned","all")}
    wins={k:sum(v["scores"]["UT"][k]>=v["scores"]["flat"][k] for v in folds.values()) for k in ("full","tools")}
    filled=stats["tasks"]==stats["supported"]
    numeric=(a["fifths"]>s[best]["fifths"] and counts["flat"]==counts["reply"]==6 and
             a["full"]>=s["flat"]["full"] and a["tools"]>=s["flat"]["tools"])
    return dict(support=stats,upper=cap,scores=s,rival=best,gap=a["fifths"]-s[best]["fifths"],
                wins=counts,noninferior=wins,numeric=numeric,observed_compatible=has_user and not changed and filled,
                qualified_on_record=numeric and has_user and not changed and filled)


def main(tele,wf,folder,out):
    catalog=sources()
    refs=original(tele,wf)
    students,regular,_,lock=run(tele)
    require(sha256(lock).hexdigest()==LOCK,"student")
    scope=(HERE/"mode_scope.json").read_bytes()
    require(sha256(scope).hexdigest()==SCOPE,"scope")
    manifest=json.loads(scope)
    require(manifest["source"]==INDEX and manifest["plan"]==PLAN and manifest["previous"]==LOCK
            and manifest["implementation"]==sha256((HERE/"mode_scope.py").read_bytes()).hexdigest(),"binding")
    train_sets={t:partition(regular,t) for t in TOPICS}
    files={}
    scores={}
    for domain in DOMAINS:
        for mode in MODES:
            studies,obs,report=load_mode(catalog,refs,folder,domain,mode)
            tag=domain+"_"+mode
            require(dump(report)==dump(manifest["reports"][tag]),"scope agreement")
            seen=all(v["roles"].get("user",0)>0 for v in report.values())
            changed=any(v["outside_names"]>0 for v in report.values())
            for amount in AMOUNTS:
                key=tag+"_"+amount
                folds={}
                for t,name in product(TOPICS,TARGETS):
                    heads={p:students[t,p,amount] for p in PILOTS}
                    folds[t+"_"+name]=grade(studies[t],obs,name,train_sets[t],heads,report[name]["held"][t])
                files["mode_"+key+".json"]=dump(folds)
                scores[key]=evaluate(folds,seen,changed)
    # Summarize by case in separate files to keep each receipt small.
    for k,v in scores.items():
        files["outcome_"+k+".json"]=dump(v)
    results={k:{j:y for j,y in v.items() if j!="scores"} for k,v in scores.items()}
    files["mode_score.json"]=dump(dict(results=results,scope=SCOPE,lock=LOCK,primary=PRIMARY,
        qualified=scores[PRIMARY]["qualified_on_record"],
        files={k:sha256(v).hexdigest() for k,v in files.items()},
        script=sha256((HERE/"mode_eval.py").read_bytes()).hexdigest()))
    out.mkdir(exist_ok=True,parents=True)
    for name,data in files.items():
        with (out/name).open("xb") as f:
            f.write(data)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
