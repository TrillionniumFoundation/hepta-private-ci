"""Apply frozen rules to a known external panel. Compare ranks at identical numbers served."""
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
import numpy as np
from calibrate import (ARMS,BUDGETS,HERE,arguments,balance,check,digest,file,fp,
                       inspect,masks,model,rankings,raw,t)
import external

CAL="9718485d9f299ab20cea7a13e31b110f95e0495ae4b55ba97625288a0ef9ec70"
OLD="66c2c0fd064e169c72439841f44aecfd31ea32bf8db22a3de52ed9551cd07ee0"


def orderings(q,p):
    # Index hashes are fixed before labels and used only as a reproducible tie key.
    tie=np.array([digest(f"domain-rank-v1/{i}".encode()) for i in range(len(p))])
    order={name:np.lexsort((tie,-s)) for name,s in rankings(q,p).items()}
    order["hash"]=tie.argsort()
    return order


def grouped(p,q,y):
    same=p.argmax(1)==q.argmax(1)
    right=p.argmax(1)==y
    old=q.argmax(1)==y
    return dict(count=len(p),same=int(same.sum()),both_right=int((same&right).sum()),
                same_wrong=int((same&~right).sum()),disagree=int((~same).sum()),
                third_only_correct=int((~same&right).sum()),
                first_only_correct=int((~same&old).sum()),
                different_both_wrong=int((~same&~right&~old).sum()))


def prepare(q,p,cal):
    answers={}
    for percent in BUDGETS:
        row=cal["entries"][str(percent)]
        answers[percent]=masks(q,p,row["rules"],row["conformal_threshold"])
    order=orderings(q,p)
    counts={len(p)*x//100 for x in (10,25,50,75,90,100)}
    counts.update(int(mask.sum()) for mask in answers[5][0].values())
    return answers, order, sorted(counts)


def analyze(q,p,y,batch):
    answers, order, counts=batch
    wrong=p.argmax(1)!=y
    details={}
    for percent,(pred,set_) in answers.items():
        entry={k:inspect(m,wrong) for k,m in pred.items()}
        details[str(percent)]=dict(arms=entry,missed_true_class=int((~set_[np.arange(len(p)),y]).sum()),
                                   singleton_count=int((set_.sum(1)==1).sum()),
                                   empty_count=int((set_.sum(1)==0).sum()),
                                   ambiguous_count=int((set_.sum(1)>1).sum()))
    metrics={}
    for name,indices in order.items():
        errs=wrong[indices].astype(int).cumsum()
        curve=errs/np.arange(1,len(errs)+1)
        risk={str(k):dict(accepted=k,errors=int(errs[k-1]) if k else 0,
                          answered_risk=float(curve[k-1]) if k else None) for k in counts}
        metrics[name]=dict(aurc=float(curve.mean()), by_budget=risk,
                           ordering=digest(indices.astype(">i4").tobytes()))
    same_size={}
    for name,mask in answers[5][0].items():
        k=int(mask.sum())
        pairs={}
        for other,indices in order.items():
            alt=np.zeros(len(p),bool)
            alt[indices[:k]]=True
            check(int(alt.sum())==k)
            pairs[other]=dict(errors=int((wrong&alt).sum()), both_accepted=int((mask&alt).sum()),
                              shared_errors=int((wrong&alt&mask).sum()), alternate_risk=float(wrong[alt].mean()) if k else None)
        same_size[name]=dict(k=k,errors=int((mask&wrong).sum()), comparisons=pairs)
        if name in ARMS:
            check(pairs[name]["both_accepted"]==k)
    return dict(cohort=grouped(p,q,y),errors_full=int(wrong.sum()),prediction_digest=fp(p.argmax(1)),
                fixed=details,ranking=metrics,equal_count_5=same_size)


def run(data,heads,child):
    cal=json.loads(file(HERE/"CALIBRATION.json",CAL))
    file(HERE/"calibrate.py",cal["script"])
    params=model(data,heads,child)
    opt=file(data/"optdigits.tes",params[2]["data_sha256"][1])
    a=raw(params,t.sensor(opt,1797))
    check(t.fingerprint(*a)==cal["readouts"])
    ref=json.loads(file(balance.HERE/"EXTERNAL.json",OLD))
    fixed=json.loads((balance.HERE/"LOCK.json").read_text())
    file(balance.HERE/"external.py",fixed["local"]["external.py"])
    ext=file(data/"semeion.data",ref["source_digest"])
    inp=16*(external.overlap(8)@external.sample(ext)@external.overlap(5).T)
    b=raw(params,inp)
    check(fp(b[1].argmax(1))==ref["models"]["clock"]["source"]["predictions"])
    # Store all label-independent decisions before any score accounting.
    oa,ob=prepare(*a,cal),prepare(*b,cal)
    source=analyze(*a,t.labels(opt,1797),oa)
    target_y=external.truth(ext)
    target=analyze(*b,target_y,ob)
    check(np.bincount(target_y[b[0].argmax(1)==target_y],minlength=10).tolist()==
          ref["models"]["clock"]["literal"]["old_by_class"])
    for percent,entry in cal["entries"].items():
        check(entry["source_metrics"]==source["fixed"][percent]["arms"])
    return dict(scope="Known Optdigits calibration and Semeion cross-source replay only",
                authority="DENY_ALL",calibration=CAL,archived_external=OLD,
                script=digest(Path(__file__).read_bytes()),optical_calibration=source,semeion=target)


if __name__=="__main__":
    print(json.dumps(run(**arguments()),sort_keys=True,indent=1,allow_nan=False))
