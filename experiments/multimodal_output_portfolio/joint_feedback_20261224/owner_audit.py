"""Reconcile signed outcomes with independently valued actions, reducing to aggregate facts."""
from pathlib import Path
from hashlib import sha256
from statistics import mean
import json
import math
import os

from owner_protocol import STEPS,N,check
from request_book import numbers
from request_run import sha


def read(path):
    return json.loads(Path(path).read_bytes())


def fit(rows):
    out=[]
    for key in ("read","abstain"):
        values=[x[3]for x in rows if x[1][1]==key]
        check(values,"incomplete training history")
        q,r=divmod(sum(values),len(values))
        out.append(q+int(2*r>len(values)or (2*r==len(values)and q%2==1)))
    return out


def audit(data,ref,explore=False):
    check(ref["n"]==len(ref["results"])==20 and ref["ce_gap"]<1.e-6 and ref["integer_gap"]<=1400,"independent CE")
    by={}
    for panel,active,high,dig,ce,label in ref["results"]:
        key=(panel,("abstain","read")[active],high*256)
        row=(dig,ce,label)
        check(by.setdefault(key,row)==row,"duplicate fixture")
    check(len(by)==18,"support")
    unserved=[]
    next_gaps=[]
    current=[]
    held=[]
    details=[]
    for i,d in enumerate(data):
        check(d["schedule"]==i and d["success"] and d["processes"]==2,"flight")
        scores=d["events"]
        check(len(scores)==len(STEPS),"record count")
        actions=[]
        for j,(digest,meta,ce,val,sent) in enumerate(scores):
            p,a,fee=meta
            check(p==(0,0,1,1,2,3,3,4)[j]and fee==(0 if j<2 else 256*int((j>=5)^bool(i))),"pricing")
            check(by[tuple(meta)]==(digest,ce,val) and val==round((.5+math.atan(ce)/math.pi)*(1<<32)),"bound response")
            check(0<=sent<=N*int(a=="read"),"paid only")
            actions.append(a)
        check(actions[:2]==["read","abstain"],"training")
        parent="abstain"
        phases=[]
        for stage,(k,n)in enumerate(((2,2),(5,5)),1):
            trained=fit(scores[:n])
            check(trained==d["fit"+str(n)],"stored operator")
            nominal="read" if trained[0]>trained[1]else "abstain"
            proposal=nominal
            if explore and stage==2 and nominal==parent:
                proposal="read"if parent=="abstain"else "abstain"
            check(actions[k:k+2]==[proposal,parent],"B offer")
            adopt=scores[k][3]>scores[k+1][3]
            winner=proposal if adopt else parent
            check([adopt,winner]==d["decision"+str(stage)]and actions[k+2]==winner,"selection and use")
            gaps=[]
            for j in (k,k+2):
                index,_,fee=scores[j][1]
                best=max(by[index,a,fee][1] for a in ("read","abstain"))
                actual=by[index,winner,fee][1]
                check(best>=actual,"binary envelope")
                gaps.append(best-actual)
                if j==k+2:
                    current.append(actual)
                    held.append(by[index,parent,fee][1])
            unserved.append(gaps[0])
            next_gaps.append(gaps[1])
            phases.append(dict(n=n,parent=parent,fit=nominal,proposed=proposal,adopted=adopt,
                               selected=winner,use_equal=True,recovered=True,fee=scores[k][1][2]))
            parent=winner
        record={k:d[k]for k in ("test","binary","cli","seconds","schedule","log","processes","code","thread_stack")}
        details.append(dict(**record,events=len(scores),phases=phases,paid=N*actions.count("read"),
                    forwarded=sum(x[-1]for x in scores),commitment=sha256(numbers(scores)).hexdigest()))
    check(len(data)==2 and data[0]["binary"]==data[1]["binary"] and
          data[0]["cli"]==data[1]["cli"],"one version")
    return dict(reference_count=ref["n"],ce_gap=ref["ce_gap"],integer_gap=ref["integer_gap"],cases=details,
        mean_B_regret=mean(unserved),missed_B=sum(x>1.e-10 for x in unserved),
        mean_C_regret=mean(next_gaps),missed_C=sum(x>1.e-10 for x in next_gaps),
        C_gain_against_parent=mean(x-y for x,y in zip(current,held)),mean_C=mean(current))


def run():
    home=Path(os.environ["OWNER_HOME"])
    events=read(home/"trials.json")
    ref=read(home/"tensor-reference.json")
    check(len(events)==4 and all(z["error"]=="elapsed" and not z["success"] and z["code"]==101 for z in events[:2]),"first run")
    summary=audit(events[2:],ref)
    check(all(x["cli"]==events[0]["cli"] and x["binary"]==events[0]["binary"] for x in events),"identity")
    files=("LEARN_REQUEST.md","owner_run.py","owner_audit.py","owner_protocol.py","owner_overlay.py",
           "owner_panels.py","owner_predict.py","owner_evaluate.py","owner_reference.py","panel_bridge.rs",
           "request_book.py","test_storage.py","request-evaluation.json")
    out=dict(**summary,sources={k:sha(k)for k in files},manifest=sha(home/"manifest80.json"),
         run=sha(home/"trials.json"),used_dev=True,storage="tmpfs",initial_disk=events[:2])
    print({k:v for k,v in summary.items() if k!="cases"})
    with open("owner-learn.json","x")as f:
        json.dump(out,f,indent=2,sort_keys=True,allow_nan=False)
        f.write("\n")


if __name__=="__main__":
    run()
