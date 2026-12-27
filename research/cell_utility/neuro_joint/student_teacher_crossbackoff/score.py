"""Evaluate registered predictions, preserving exact task weights and previously sealed controls."""
from hashlib import sha256
from fractions import Fraction as F
from pathlib import Path
from math import lcm
from struct import unpack
from time import process_time_ns,perf_counter_ns
import json
import numpy as np
import sys

from .mapping import HERE, digest, check
from .policy import FIELDS, METHODS
from ..student_teacher_crossdeadline.audit import events, TEACHERS
from ..student_teacher_crossdeadline.utility import compact

D = HERE.parent/"student_teacher_crossdeadline"
BASE = D/"results.json"
DECISIONS = HERE/"actions.json"
SCORES = ("saving","volume","op_hits","handoff_hits","false_alerts","op_recall",
          "handoff_recall","wins","losses","worst","best")
EXTRA = ("pending_rate","prior_saving","prior_pending","increment","extra_op",
         "extra_handoff","extra_false","increment_wins","increment_losses","passes")


def round10(x):
    if type(x) is F:
        return round(float(x),10)
    if type(x) is dict:
        return {k:round10(v) for k,v in x.items()}
    if type(x) in (tuple,list):
        return [round10(v) for v in x]
    return x


def collect(repo, ledger, table):
    info = json.loads(DECISIONS.read_bytes())
    check(tuple(info["columns"])==FIELDS and digest(ledger)==info["receipts"]["ledger"])
    check(digest(table)==info["archive"])
    for key,code in info["files"].items():
        check(digest(HERE/key)==code)
    logs = events(repo)
    pairing = sha256()
    scores = {}
    with table.open("rb") as counts,ledger.open("rb") as baseline:
        check(counts.read(4)==b"HBR1" and baseline.read(4)==b"DLC1")
        for entry in info["records"]:
            mode,intent = entry["mode"],entry["intent"]
            n,u,jobs=unpack("<IIH",baseline.read(10))
            check((n,u,jobs)==(entry["events"],entry["states"],468))
            raw = baseline.read(2*n)
            queue=np.frombuffer(raw,dtype="<u2")
            baseline.seek(63*u,1)
            payload=counts.read(u*9*len(FIELDS))
            check(sha256(payload).hexdigest()==entry["stamp"])
            actions=np.frombuffer(payload,np.uint8).reshape(u,9,len(FIELDS))
            timeline=logs[intent]
            labels=bytes(row[4 if mode=="service_lookup" else 5] for row in timeline)
            pairing.update(raw)
            pairing.update(labels)
            keys=sorted({row[0] for row in timeline})
            group=np.zeros((3,len(keys),9,4,len(FIELDS)),dtype=np.int64)
            y=np.zeros((3,len(keys),4),dtype=np.int64)
            for event,state,label in zip(timeline,queue,labels,strict=True):
                k,t=keys.index(event[0]),event[2]
                group[t,k,:,label,:]+=actions[state]
                y[t,k,label]+=468
            for idx,name in enumerate(TEACHERS):
                scores[mode,name,intent]=group[idx],y[idx]
        check(not baseline.read(1) and not counts.read(1))
    check(pairing.hexdigest()==json.loads((D/"pair.json").read_bytes())["paired"])
    return scores


def compare(info,old,stage):
    table,total=info
    rows=table[:,:3] if stage==3 else table[:,3:]
    merged=rows.sum(axis=1)
    sizes=total.sum(axis=1)
    check(np.all(sizes>0) and total.sum(axis=0).tolist()==old["target"])
    factor=lcm(*map(int,sizes))
    rate=np.array([factor//int(n) for n in sizes],dtype=object)
    def mean(x):
        return F(int(rate@x.astype(object)),factor*len(sizes))
    def cost(takes):
        terms=4*takes[:,2:].sum(axis=1)-takes[:,:2].sum(axis=1)
        hits=[int(k) for k in takes.sum(axis=0)]
        recalls=[F(hits[i],int(total[:,i].sum())) if total[:,i].any() else None for i in (2,3)]
        scores=[F(int(v),int(n)) for v,n in zip(terms,sizes)]
        return (mean(terms),mean(takes.sum(axis=1)),hits[2],hits[3],hits[0]+hits[1],*recalls,
                int((terms>0).sum()),int((terms<0).sum()),min(scores),max(scores)),terms
    def field(name):
        return merged[:,:,FIELDS.index(name)]
    def volume(x):
        return mean(x.sum(axis=1))
    controls={tag:cost(field(tag))[0] for tag in (*METHODS,*("cold_"+k for k in METHODS))}
    checks={tag:int(field("mismatch_"+tag).sum()) for tag in METHODS}
    for k,compare_to in (("current","confirmed"),("cold_current","cold")):
        check(round10(controls[k])==old[compare_to])
    check(checks["current"]==old["mismatches"])
    overlap={k:volume(field(k)) for k in ("exact","coarse_candidate","cold_exact","cold_coarse_candidate")}
    strengths = []
    broad=field("bare")
    check(not broad.any())
    def choose(ids, mode, rest):
        src=rows[:,:,:,FIELDS.index(mode)]
        alt=rows[:,:,:,FIELDS.index(rest)] if rest else np.zeros_like(src)
        return np.where(ids[None,:,None],src,alt).sum(axis=1)
    for i,record in enumerate(old["choices"]):
        grant=np.array([not (i>>j&1) for j in range(rows.shape[1])])
        alert=choose(grant,"hard","bare")
        former=choose(grant,"prior_hard",None)
        check(np.all(alert>=former))
        now,pay=cost(alert)
        base,last=cost(former)
        wait=volume(choose(grant,"delay","bare_delay"))
        original=volume(choose(grant,"prior_delay","prior_bare_delay"))
        check(round10((*base,original))==record[:12])
        improvement=now[0]-base[0]
        extra=tuple(now[j]-base[j] for j in (2,3,4))
        passes=(now[0]>max(F(0),base[0],controls["backoff"][0]) and not now[8])
        strengths.append((*now,wait,base[0],original,improvement,*extra,
                          int((pay>last).sum()),int((pay<last).sum()),passes))
    check(strengths[-1][0]==strengths[-1][1]==0)
    return dict(tasks=len(sizes),targets=old["target"],opportunities=old["opportunities"],
                methods=controls,mismatches=checks,coverage=overlap,grants=strengths)


def assess(records):
    claims=[]
    for p in range(64):
        mark=[0]*7
        for name,item in records.items():
            teacher,intent,stage=name.split("/")
            if intent=="all":
                continue
            row=item["grants"][compact(p,int(stage))]
            criteria=[row[0]>0,row[14]>0,row[0]>item["methods"]["backoff"][0],
                      row[8]==0,row[20],False,False]
            if teacher=="claude" and intent=="service_issue":
                criteria[-2:]=[row[15]+row[16]>0,row[14]>0]
            mark=[x+int(y) for x,y in zip(mark,criteria,strict=True)]
        claims.append(mark)
    return claims


def evaluate(repo,ledger,table):
    tasks=collect(repo,ledger,table)
    reference=json.loads(BASE.read_bytes())
    modes={}
    for mode,book in reference["results"].items():
        cells={}
        for key,old in book["cells"].items():
            teacher,intent,step=key.split("/")
            selection=[value for (m,t,k),value in tasks.items() if mode==m and t==teacher and intent in (k,"all")]
            data=tuple(np.concatenate(piece) for piece in zip(*selection,strict=True))
            cells[key]=compare(data,old,int(step))
        modes[mode]=dict(cells=cells,tests=assess(cells))
    transcript=json.dumps(modes,default=str,separators=(",",":"),sort_keys=True).encode()
    return dict(prior=digest(BASE), files={k:digest(HERE/k) for k in ("score.py","actions.json","test_score.py")},
                exact=sha256(transcript).hexdigest(),columns=SCORES+EXTRA,grants=reference["grants"],
                tests=("positive","beats_old","beats_backoff","per_task","hard","claude_hit","claude_gain"),
                modes=round10(modes))


if __name__=="__main__":
    check(len(sys.argv)==5)
    cpu,wall=process_time_ns(),perf_counter_ns()
    scores=evaluate(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])),file=out)
    print(json.dumps(scores,sort_keys=True,separators=(",",":")))
