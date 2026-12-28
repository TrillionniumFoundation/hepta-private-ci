"""Rebuild all forecasts using byte-string contexts and rational weight allocation."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

from lineage_source import check,digest,wire

HERE=Path(__file__).resolve().parent
M=65536
B=125
CODES=("never","always","half","last","lag48","lag336","kt0","kt1","kt2","kt3","kt4","kt8","kt16","kt24","slot","slot_last")
ARMS=CODES+("mean","ew","follow","reset","inherit","mid","kt_switch","kt_last32","share")


def half(x,n):
    q,r=divmod(x,n)
    return q+int(r+r>=n)


def blend(weights,forecasts):
    return half(sum(a*b for a,b in zip(weights,forecasts,strict=True)),sum(weights))


def revise(weights,predictions,v,actual):
    a=abs(v-M*actual)
    step=2*M*M
    w=[]
    for mass,p in zip(weights,predictions,strict=True):
        x=mass*a*(a-abs(p-M*actual))
        w.append(mass-((-x)//step))
    check(min(w)>0 and sum(w)<1<<29)
    return w


def shrink(old):
    den=sum(old)
    # Allocate by rank, not by sorting. The ideal is (den+16*w_i)*2**23/den.
    pairs=[divmod((den+16*w)*(1<<23),den) for w in old]
    left=(1<<28)-sum(a for a,r in pairs)
    result=[]
    for i,(v,r) in enumerate(pairs):
        rank=sum((b,-j)>(r,-i) for j,(a,b) in enumerate(pairs))
        result.append(v+int(rank<left))
    check(sum(result)==1<<28)
    return result


def reconstruct(labels):
    seq=bytes(labels)
    observed=Counter()
    ones=Counter()
    prefix=bytes()
    hist=[0]*16
    fixed=[1<<24]*16
    out=[]
    traces=[]
    candidate=fixed
    for g in range(4):
        fresh=[1<<24]*16
        if g:
            candidate=shrink(candidate)
        h=hashlib.sha256()
        cost=[0]*len(ARMS)
        positives=changes=0
        for t in range(g*B,(g+1)*B):
            check(len(prefix)==min(336,t))
            cells=[prefix[-d:] if t>=d else None for d in (1,2,3,4,8,16,24)]
            keys=[b"",*cells,("slot",t%48),("pair",t%48,prefix[-1]) if t else None]
            predictions=[0,M,M>>1]
            for k in (1,48,336):
                predictions.append(M*prefix[-k] if len(prefix)>=k else M>>1)
            for key in keys:
                predictions.append(half(M*(1+2*ones[key]),2+2*observed[key]))
            check(len(predictions)==16)
            mean=half(sum(predictions),16)
            best=min(range(16),key=hist.__getitem__)
            masses=[math.exp(-(x-hist[best])/8589934592) for x in hist]
            avg=math.fsum(w*q for w,q in zip(masses,predictions,strict=True))/math.fsum(masses)
            ew=math.floor(avg+0.5)
            reset=blend(fresh,predictions)
            old=blend(fixed,predictions)
            new=blend(candidate,predictions)
            rec=prefix[-32:]
            short=half(M*(2*sum(rec)+1),2*len(rec)+2)
            transitions=sum(a!=b for a,b in zip(seq[:t],seq[1:t]))
            bit=half(M*(2*transitions+1),2*max(1,t))
            change=M-bit if t and prefix[-1] else bit
            row=[2*q for q in predictions+[mean,ew,predictions[best],reset,old]]
            row.extend([reset+old,2*change,2*short,2*new])
            for q in row:
                h.update(bytes((q>>16,(q>>8)&255,q&255)))
            actual=seq[t]
            positives+=actual
            changes+=int(reset!=new)
            for j,q in enumerate(row):
                err=(2*M-q if actual else q)**2
                cost[j]+=err
                if j<16:
                    hist[j]+=err//4
            candidate=revise(candidate,predictions,new,actual)
            fixed=revise(fixed,predictions,old,actual)
            fresh=revise(fresh,predictions,reset,actual)
            for key in keys:
                if key is not None:
                    observed[key]+=1
                    ones[key]+=actual
            prefix=prefix[-335:]+bytes([actual])
        traces.append(h.hexdigest())
        out.append(dict(sums=cost,changed=changes,trace=h.hexdigest(),weights=digest(candidate)))
    return out,traces


def total(blocks):
    result=[0]*len(ARMS)
    for row in blocks:
        for j,v in enumerate(row):
            result[j]+=v
    return result


def run(folder):
    def grab(name):
        return json.loads((HERE/("reg70_"+name+".json")).read_bytes())
    issues=grab("frame")
    inventory=grab("inventory")
    reference=grab("lock")
    score=grab("score")
    check(len(inventory)==135 and len(issues)==500 and not reference["meta"]["skipped"])
    check(score["proof"]==digest(reference) and tuple(score["arms"])==tuple(reference["arms"])==ARMS)
    check(score["unit"]==reference["unit"]==4*M*M)
    blocks=[]
    fingerprints=set()
    streams=[]
    for j,(path,oid,length) in enumerate(inventory):
        raw=(folder/oid).read_bytes()
        check(len(raw)==length and hashlib.sha1(b"blob %d\0"%length+raw).hexdigest()==oid)
        solved=json.loads(raw)["resolved"]
        bits=[int(key in solved) for key in issues]
        check(sum(bits)==len(solved))
        fingerprints.add(bytes(bits))
        streams.append([j,bits])
        steps,traces=reconstruct(bits)
        check(reference["traces"][j]==[j,traces])
        sums=total(b["sums"] for b in steps)
        check(score["rows"][j]==[j,len(solved),digest(steps),sums[-1],sums[19],sums[20]])
        blocks.append(steps)
    check(digest(streams)==reference["meta"]["bits"])
    check(len(fingerprints)==len(streams)==reference["count"]==score["unique_count"])
    stage=[total(s[g]["sums"] for s in blocks) for g in range(4)]
    sub=[total(a["sums"] for a in s) for s in blocks]
    all_values=total(stage)
    check(stage==score["stages"] and all_values==score["total"]==score["unique"])
    check([sum(row[g]["changed"] for row in blocks) for g in range(4)]==score["changed"])
    check(4*sum(sum(y) for i,y in streams)*M**2==all_values[0])
    def deletes(rows):
        return [total(rows[:k]+rows[k+1:]) for k in range(len(rows))]
    minus=deletes(sub)
    drop=deletes(stage)
    check(drop==score["omission_stage"])
    diff=[max(r[-1]-r[i] for r in minus) for i in range(len(ARMS)-1)]
    check(diff==score["worst_diff_omit_submission"])
    for name,op in (("wins",int.__lt__),("ties",int.__eq__)):
        check([sum(op(row[-1],row[i]) for row in sub) for i in range(len(ARMS)-1)]==score[name])
    def better(arr):
        return all(row[-1]<min(row[:-1]) for row in arr)
    flags=dict(overall=better([all_values]),unique=better([all_values]),
               every_stage_omission=better(drop),every_submission_omission=better(minus),
               vs_reset=all(row[-1]<row[19] for row in stage[1:]))
    check(score["criteria"]==flags and score["numeric_gate"]==all(flags.values()) and not score["authority"])
    repos={}
    for t,key in enumerate(issues):
        name=key.rsplit("-",1)[0]
        repos[name]=repos.get(name,0)+1
    return dict(score=digest(score),sources=len(sub),issues=len(issues),
                forecasts=len(sub)*len(issues)*len(ARMS),repos=repos,
                recorded=sum(sum(y) for i,y in streams),criteria=flags,
                submission_best=[sum(row[-1]<min(row[:-1]) for row in sub),len(sub)],
                omissions=[sum(better([row]) for row in group) for group in (minus,drop)],
                by_stage=[dict(n=len(sub)*B,low=ARMS[row.index(min(row))],
                               delta_reset=row[-1]-row[19],delta_inherit=row[-1]-row[20])
                          for row in stage])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
