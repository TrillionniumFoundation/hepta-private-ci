"""Recheck numerical records against exact references and the pre-existing native HIA verifier."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import numeric
from ..student_teacher_cert import native as hia

n,s=numeric.n,numeric.s
c,check=hia.c,s.check
HERE=s.HERE


def archives(source,results,reference):
    raw=(HERE/"numeric.json").read_bytes()
    experiment=json.loads(raw)
    check(experiment["files"]==numeric.identity())
    outcome=results.read_bytes()
    check(sha256(outcome).hexdigest()==experiment["archive"])
    records=np.frombuffer(outcome,dtype=n.DT).reshape(len(n.METHODS),s.COUNT)
    exact=json.loads((HERE/"oracle.json").read_bytes())
    targets=reference.read_bytes()
    check(sha256(targets).hexdigest()==exact["target"])
    check(sha256(source.read_bytes()).hexdigest()==exact["stream"])
    labels=np.frombuffer(targets,dtype="<i4").reshape(s.COUNT,s.w.N)
    edits,tables=s.load(source)
    changed=np.any(edits!=0,axis=1)
    check(changed[0])
    checked={}
    for name,rows in zip(n.METHODS,records,strict=True):
        check(np.array_equal(rows["changed"],changed))
        check(np.array_equal(rows["q"][:,5,:],labels))
        check(sha256(rows.tobytes()).hexdigest()==experiment["methods"][name]["trace"])
        if name=="woodbury":
            ranks=np.where(changed[1:],rows["rank"][1:],0)
            check(s.t.root(ranks.tolist())==exact["rank_digest"])
        checked[name]=rows
    return tables,checked,labels,np.flatnonzero(changed)[1:],sha256(raw).hexdigest()


def proposals(data,active):
    for name,rows in data.items():
        candidates=rows[active]
        for k,limit in enumerate(n.CHECKS):
            if name in ("chol","woodbury") and k:
                continue
            valid=(candidates["code"][:,:k+1]!=-1)
            check(np.all(valid[:,0]))
            final=valid.sum(axis=1)-1
            trace=np.arange(len(active)),final
            budget="first" if name in ("chol","woodbury") else str(limit)
            yield name+"/"+budget,candidates["q"][trace],candidates["code"][trace]


def assess(records,labels,active):
    reports={}
    for tag,q,code in proposals(records,active):
        error=np.abs(q.astype(np.int64)-labels[active])
        valid=~np.isin(code,[101,105,106])
        exact=(error.max(axis=1)==0)&valid
        check(not np.any((code==0)&~exact))
        reports[tag]=dict(steps=len(code),valid=int(valid.sum()),accepted=int((code==0).sum()),
                          exact=int(exact.sum()),exact_failed=int((exact&(code!=0)).sum()),
                          differs=int((valid&~exact).sum()),different_terms=int(np.count_nonzero(error[valid])),
                          worst=int(error[valid].max(initial=0)),l1=int(error[valid].sum()))
    return reports


def check_hia(tables,records,chain,hepta,compiler):
    counts=Counter()
    rejected=Counter()
    unsubmitted=Counter()
    started=s.clock.now()
    contexts=[c.context(h.tolist(),b.tolist()) for h,b in (s.unpack(row) for row in tables)]
    with hia.kernel(chain,hepta,compiler) as kernel:
        setup=s.clock.timing(started)
        stamp=s.clock.now()
        for rows in records.values():
            for ctx,row in zip(contexts,rows,strict=True):
                for i,status in enumerate(row["code"].tolist()):
                    if status in (-1,-2,-3,101,105,106):
                        unsubmitted[status]+=1
                        continue
                    q=row["q"][i].tolist()
                    f=row["f"][i].tolist()
                    wire=c.encode(q,f,28)
                    found=hia.verify(kernel,c.local(ctx,wire))
                    check(found==status and found in (0,102,103,104))
                    counts[found]+=1
                    if i==5:
                        check(found==0)
                        # Independently reject off-by-one in a rotating coordinate.
                        key=counts[0]%s.w.N
                        q[key]+=1 if q[key]<c.LIMIT else -1
                        bad=hia.verify(kernel,c.local(ctx,c.encode(q,f,28)))
                        check(bad!=0)
                        rejected[bad]+=1
        verify=s.clock.timing(stamp)
    return dict(matches=counts,not_submitted=unsubmitted,off_by_one=rejected,
                bytes_per_submission=c.size(28),input_per_check=c.LOCAL.size),dict(
                setup=setup,checks=verify,total=s.clock.timing(started))


def run(source,results,reference,chain,hepta,compiler):
    start=s.clock.now()
    tables,records,labels,active,identity=archives(source,results,reference)
    board=assess(records,labels,active)
    analysis=s.clock.timing(start)
    native,costs=check_hia(tables,records,chain,hepta,compiler)
    return dict(numeric=identity,output_heads=len(records)*len(labels),coefficients=len(records)*labels.size,
                mismatched=0,rank_verified=432,forecasts=board,hia=native),dict(
                reference=analysis,hia=costs,total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==8)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
