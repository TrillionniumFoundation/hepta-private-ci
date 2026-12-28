"""Rescale legacy state at each boundary, without blending the resulting predictions."""
from reg69_geometry import archive
from reg67_pool import Pool,U,W,load
from reg68_source import read
from reg68_trial import EXPERTS,G
from lineage_source import check,digest,wire
from pathlib import Path
import sys
import json

HERE=Path(__file__).resolve().parent


def initialize(source,k):
    check(len(source)==16 and 0<=k<=16)
    # Largest remainder on a common denominator. Lower indices break equal remainders.
    s=sum(source)
    den=16*16*s
    num=[W*((16-k)*s+16*k*x) for x in source]
    check(sum(num)==W*den)
    floor=[v//den for v in num]
    left=W-sum(floor)
    order=sorted(range(len(num)),key=lambda j:(-(num[j]%den),j))
    for j in order[:left]:
        floor[j]+=1
    check(sum(floor)==W and min(floor)>0)
    check(all(abs(x*den-v)<den for x,v in zip(floor,num,strict=True)))
    if k==0:
        check(floor==[W//16]*16)
    return tuple(floor)

def run(archive_rows,fns,prior):
    stages=archive_rows[1:]
    check(len(stages)==3)
    baseline=[b["sums"]["reset"] for b in prior["blocks"][1:]]
    rows=[]
    # Counterfactual local boundary (original incoming archive) and recursively modified history.
    for k in range(17):
        next_source=prior["weights"][0]
        record=[]
        for g,stage in enumerate(stages):
            start=prior["weights"][g]
            alternatives=([start] if k==0 or g==0 or start==next_source else [start,next_source])
            results=[]
            for weights in alternatives:
                policy=Pool(fns,EXPERTS)
                policy.weights=initialize(weights,k)
                trace=[]
                changed=0
                for inputs,r,q,y in stage:
                    v=policy.propose(dict(zip(EXPERTS,inputs,strict=True)))
                    if k==0:
                        check(v==r)
                    changed+=int(v!=r)
                    trace.append(v)
                    policy.observe(y)
                check(policy.round==G)
                results.append((dict(loss=policy.loss[0],delta=policy.loss[0]-baseline[g],
                                     changed=changed,trace=digest(trace)),policy.weights))
            next_source=results[-1][1]
            record.append(dict(local=results[0][0],recursive=results[-1][0],out=digest(next_source)))
        rows.append(record)
    summary={}
    for key in ("local","recursive"):
        array=[[x[key]["delta"] for x in row] for row in rows]
        check(array[0]==[0,0,0])
        common=[i for i,z in enumerate(array) if max(z)<0]
        total=min((sum(row),k) for k,row in enumerate(array))
        worst=min((max(row),k) for k,row in enumerate(array))
        oracle=[min((z[j],k) for k,z in enumerate(array)) for j in range(3)]
        summary[key]=dict(common=common,aggregate=total,worst=worst,oracle=oracle,deltas=array)
    return dict(controls=baseline,summary=summary,rows=rows)


if __name__=="__main__":
    fns=load(Path(sys.argv[2]))
    labels,src=read(Path(sys.argv[1]))
    expected=json.loads((HERE/"reg68_score.json").read_bytes())
    check(src==expected["source"])
    prior=expected["result"]
    data=archive(labels,fns,prior)
    sys.stdout.buffer.write(wire(run(data,fns,prior)))
