"""Score potential partial feedback by exact rank-one changes on verified decisions."""
from pathlib import Path
from hashlib import sha256
import os
import sys
import json
import numpy as np
import menu_budget as b

m,check = b.m,b.check


def compare(gram,hyp,x,g,inspect):
    # Update W conditionally on the proposed first action being correct.
    w = np.linalg.solve(gram,hyp)
    inv = np.linalg.solve(gram,x.T).T
    r = (np.eye(hyp.shape[1])[g]-x@w)/(1+(x*inv).sum(axis=1)[:,None])
    before = inspect@w
    after = before[None,:,:]+(inv@inspect.T)[:,:,None]*r[:,None,:]
    return w,inv,r,m.top(before),m.top(after.reshape(-1,len(r[0]))).reshape(after.shape[:2])


def verify(gram,hyp,features,g,inspect,record):
    w,inv,r,_,choices = record
    err = 0.
    for start in range(0,len(g),48):
        at = slice(start,start+48)
        x = features[at]
        raw = np.linalg.solve(gram+x[:,:,None]*x[:,None,:],
                              hyp+x[:,:,None]*np.eye(hyp.shape[1])[g[at],None,:])
        err = max(err,float(np.abs(raw-w-inv[at,:,None]*r[at,None,:]).max()))
        check(err<1e-10)
        direct = m.top((inspect@raw).reshape(-1,hyp.shape[1])).reshape(len(raw),len(inspect))
        check(np.array_equal(direct,choices[at]),"route difference")
    return err


def hit(head,cat,y):
    restricted = np.where(cat[None,:]==cat[y][:,None],head,-np.inf)
    return m.top(restricted)==y


def conditional(x,y,cat,train,tests,features,g,verify_all):
    gram = x[train].T@x[train]+4*np.eye(x.shape[1])
    rhs = x[train].T@np.eye(18)[cat[y[train]]]
    w = np.linalg.solve(gram,x[train].T@np.eye(60)[y[train]])
    inspect = x[tests]
    menu_ok = hit(inspect@w,cat,y[tests])
    values = compare(gram,rhs,features,g,inspect)
    err = verify(gram,rhs,features,g,inspect,values) if verify_all else None
    before,after = values[-2:]
    first = before==cat[y[tests]]
    delta = (after==cat[y[tests]]).astype(int)-first.astype(int)
    return delta.sum(axis=1),delta@menu_ok.astype(int),int((first&menu_ok).sum()),err


def rank(rows,kind,scores):
    def order(row):
        i,d,n,q,_ = row
        factor = 1 if kind=="opposite" else -1
        return (factor*scores[i,d],n,-q,i,d)
    return sorted(rows,key=order)


def received(rows,cap,kind,scores,yes):
    answers = {}
    events = []
    for i,g,*_ in rank(rows,kind,scores):
        if len(events)==cap:
            break
        if i in answers:
            continue
        result = yes(i,g)
        events.append([i,g,int(result)])
        if result:
            answers[i] = g
    return events


def estimate(x,y,cat,approved,queries,verify_all):
    to = np.asarray(queries)
    vectors = x[to[:,0]]
    target = to[:,1]
    base = np.flatnonzero(approved)
    verified = np.zeros_like(y)
    verified[base] = y[base]
    hidden = [conditional(x,verified,cat,base[base!=j],[j],vectors,target,verify_all) for j in base]
    domains = sum(r[0] for r in hidden)
    actions = sum(r[1] for r in hidden)
    dev = conditional(x,y,cat,base,np.arange(m.N,m.DEV),vectors,target,verify_all)
    def lookup(scores):
        return dict(zip(queries,map(int,scores),strict=True))
    checks = dict(train=sum(r[2] for r in hidden),dev=dev[2],candidates=len(queries),
                  max_error=max(v[-1] for v in hidden+[dev]) if verify_all else None,
                  solved=(len(base)+1)*len(queries) if verify_all else 0,
                  comparisons=(len(base)+m.DEV-m.N)*len(queries) if verify_all else 0)
    return dict(decision=lookup(actions),opposite=lookup(actions),domain=lookup(domains),dev=lookup(dev[1])),checks


def recheck(x,y,cat,old,picked,use_dev):
    approved = np.flatnonzero(old)
    add = np.array(list(picked),dtype=int)
    labels = cat[y].copy()
    labels[add] = [picked[i] for i in add]
    sets = [(approved,np.arange(m.N,m.DEV))] if use_dev else [(approved[approved!=i],[i]) for i in approved]
    answer = 0
    for original,at in sets:
        a = np.r_[original,add]
        group = m.top(x[at]@m.coefficients(x,labels,18,a))
        right = hit(x[at]@m.coefficients(x,y,60,original),cat,y[at])
        answer += int((right&(group==cat[y[at]])).sum())
    return answer


def report(root,seal=None,verify_all=True):
    data = m.documents(root)
    groups,x0,xt,second,cat,home,lang,approved,known,domains,truth = b.prepare(data)
    training = m.layout(data["massive_panel"])[2][:m.DEV].copy()
    training[np.flatnonzero(~approved)] = 0
    x,_ = m.teacher(data,"m",[np.flatnonzero(cat==d) for d in range(18)])
    x = x[:m.DEV]
    queries = [(i,g) for rows in groups for i,g,*_ in rows]
    check(len(set(queries))==len(queries)==1084)
    scores,checks = estimate(x,training,cat,approved,queries,verify_all)
    pre = {}
    for key,values in scores.items():
        results = {}
        for cap in b.BUDGET:
            logs = [received(rows,cap,key,values,lambda i,g:bool(domains[i]==g)) for rows in groups]
            extra = {i:g for line in logs for i,g,v in line if v}
            use = approved.copy()
            row = np.where(approved,known,-1)
            for i,g in extra.items():
                check(not use[i])
                use[i] = True
                row[i] = g
            w = b.stats(x0,home,use,row)
            prediction = m.compose(xt@w,second,cat)
            scoring = scores["dev" if key=="dev" else "decision"]
            addition = sum(scoring[i,g] for i,g in extra.items())
            check_count = recheck(x,training,cat,approved,extra,key=="dev")
            results[str(cap)] = dict(asked=sum(map(len,logs)),events=m.digest(logs),accepted=len(extra),
                sum_predicted=addition,combined=check_count-checks["dev" if key=="dev" else "train"],
                predictions=prediction.tolist())
        pre[key] = results
    receipt = m.digest(pre)
    if seal:
        with seal.open("xb") as file:
            file.write(m.encode(pre))
            file.flush()
            os.fsync(file.fileno())
    baseline = np.array(pre["decision"]["0"]["predictions"])==truth
    check(int(baseline.sum())==211)
    for key,results in pre.items():
        for cap,row in results.items():
            ok = np.array(row.pop("predictions"))==truth
            d = ok.astype(int)-baseline
            row.update(correct=int(ok.sum()),added=int((d>0).sum()),lost=int((d<0).sum()),
                     per_locale=[int(d[lang==k].sum()) for k in range(4,10)])
        check(results["1000"]["correct"]==248 and results["1000"]["accepted"]==53)
    focus = pre["decision"]["32"]
    passed = focus["correct"]>=239 and min(focus["per_locale"])>=0 and focus["correct"]>214
    return dict(verified=checks,results=pre,receipt=receipt,passed=passed,production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
