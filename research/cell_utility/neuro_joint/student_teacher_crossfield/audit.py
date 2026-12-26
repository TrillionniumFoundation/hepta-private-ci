"""Check every competitive code, protocol byte and executable winner for a one-bit field."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

import numpy as np

from . import support as alt

HERE=Path(__file__).parent
ORIGIN=HERE.parent/"student_teacher_crossmix"
check=alt.check
NAMED=("none","pending","delivered","status","plural","union","except")


def prepare(keys,mass,default):
    full=json.loads((ORIGIN/"models.json").read_bytes())["models"]["012"]["full"]
    weights=np.array(full,np.int64)
    x=np.array([list(k) for k in keys],np.int64).reshape(-1,7,85)
    local=x@weights.T
    branches=[local[:,:,0]]
    for i in range(1,8):
        branches.append(sum(local[:,:,j+1] for j in range(3) if i&(1<<j)))
    picked=np.stack(branches,axis=1).argmax(axis=-1)
    base=np.array(default)
    flags=(x[:,0,16]>0)+2*x[:,0,3]
    masks=(picked==base[:,None])@(1<<np.arange(8))
    codes=flags*256+masks
    check(codes.max()<1024)
    changes=np.zeros((1024,9,4,8),np.int64)
    for j in range(8):
        diff=mass[np.arange(len(x)),:,:,picked[:,j]]-mass[np.arange(len(x)),:,:,base]
        np.add.at(changes[:,:,:,j],codes,diff)
    return codes,base,picked,changes


def exact_values(table,labels):
    # Partition the old agreement classes by the one new bit. A fixed cartesian array
    # retains empty request classes at zero rather than dropping them.
    active=table[(table!=0).any(axis=(1,2,3))]
    A=active[:,labels].sum(axis=1)
    B=active[:,~labels].sum(axis=1)
    combined=np.concatenate([A,B],axis=0)
    best=np.where(combined.min(axis=1)>=0,combined.sum(axis=1),0).max(axis=1)
    return sorted(map(int,best),reverse=True)


def exercise(proposal,fee,layout,mass):
    flags,base,votes,changes=layout
    source=b64decode(proposal["frame"],validate=True)
    check(sha256(source).hexdigest()==proposal["sha256"] and len(source)==proposal["bytes"]<=34)
    code=proposal["field"]
    if fee:
        check(int.from_bytes(source[:fee],"little")==code)
    frame=source[fee:]
    check(frame[:6]==b"AG01\x01\x00" and len(frame)==10+3*proposal["decoded_entries"])
    count=int.from_bytes(frame[6:10],"little")
    check(len(frame)==10+3*count)
    table=np.zeros(2048,np.int64)
    previous=-1
    for offset in range(10,len(frame),3):
        key=int.from_bytes(frame[offset:offset+2],"big")
        index=frame[offset+2]
        check(previous<key<2048 and 1<=index<=8)
        table[key]=index
        previous=key
    gains=np.zeros(4,np.int64)
    modified=np.zeros(4,np.int64)
    for i in range(9):
        addresses=flags+1024*((code>>i)&1)
        called=table[addresses]
        selected=np.where(called==0,base,votes[np.arange(len(votes)),called-1])
        gains+=np.array([int(mass[np.arange(len(votes)),i,j,selected].sum()-
                               mass[np.arange(len(votes)),i,j,base].sum()) for j in range(4)])
        modified+=mass[selected!=base,i].sum(axis=(0,2))
    fields=((code>>np.arange(9))&1).astype(bool)
    for key in np.flatnonzero(table):
        group=fields if key>=1024 else ~fields
        delta=changes[key%1024,group,:,table[key]-1].sum(axis=0)
        check(min(delta)>=0 and delta.sum()>0)
    check(gains.tolist()==proposal["gain"] and modified.tolist()==proposal["switch"])
    check(gains.sum()==proposal["gross"]==sum(exact_values(changes,fields)[:(34-fee-10)//3]))
    return dict(entries=count,bytes=len(source),sum=int(gains.sum()))


def check_code(atoms):
    rows=[]
    for status,plural,either,exclude in atoms:
        rows.append((0,status==1,status==2,status!=0,plural,either,exclude))
    return {key:sum(int(v)<<i for i,v in enumerate(col))
            for key,col in zip(NAMED,zip(*rows,strict=True),strict=True)}


def run():
    cpu=process_time_ns()
    wall=perf_counter_ns()
    body=(HERE/"bounds.json").read_bytes()
    data=json.loads(body)
    for k,expected in data["files"].items():
        check(sha256((HERE/k).read_bytes()).hexdigest()==expected)
    evidence=json.loads((ORIGIN/"audit.json").read_bytes())
    keys,mass,default=alt.inventory(data,evidence)
    report=alt.verify(keys,mass,data)
    structure=prepare(keys,mass,default)
    codes=check_code(data["atoms"])
    check(codes=={**data["masks"],"none":0})
    packets={}
    for k,claim in data["deploy"]["available"].items():
        check(codes[k]==claim["field"])
        packets[k]=exercise(claim,0,structure,mass)
    scores=[]
    for m in range(512):
        arr=((m>>np.arange(9))&1).astype(bool)
        scores.append(exact_values(structure[3],arr))
    for name,fee in (("host_optimal",0),("stored_optimal",2)):
        plan=data["deploy"][name]
        check(plan["gross"]==max(sum(row[:(24-fee)//3]) for row in scores))
        packets[name]=exercise(plan,fee,structure,mass)
    return dict(digest=sha256(body).hexdigest(),audit=report,codes=len(scores),packets=packets),\
        dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,clocks=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(clocks,indent=2,sort_keys=True),file=f)
    print(json.dumps(result,indent=2,sort_keys=True))
