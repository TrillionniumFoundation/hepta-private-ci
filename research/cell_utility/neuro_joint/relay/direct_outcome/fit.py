"""Centered ridge and independent exact elimination for the first cue mask."""
from fractions import Fraction
from math import lcm
import numpy as np

from prefix import CUES,Prefix
from stream_owner import require


DIM = 24
PENALTY = 4
DESIGNS = {"local":((0,0,8),),"source":((1,0,8),),"mix":((0,0,4),(1,0,4)),
           "complement":((0,4,4),(1,4,4)),"local16":((0,0,16),),"mix16":((0,0,8),(1,0,8))}


def authorized(pull,*,accepted=False):
    require(accepted is True and len(CUES)==DIM,"cue grant")
    event = pull()
    require(event["role"]=="user" and not event.get("tool_calls"),"visible user request")
    value = Prefix()
    value.observe_user(event.get("content"))
    mask = sum(1<<CUES.index(c) for c in value.cues)
    return mask.to_bytes(3,"little")


def exposure(messages):
    """Synthetic approval for the first public user event, no tool results."""
    before = 0
    for message in messages:
        role = message["role"]
        if role=="user":
            payload = authorized(lambda:message,accepted=True)
            return payload,before
        require(role in ("assistant","tool"),"role")
        before += int(role=="assistant")
    return None,before


def unpack(raw):
    require(type(raw) is bytes and len(raw)==3,"mask length")
    number = int.from_bytes(raw,"little")
    return tuple((number>>i)&1 for i in range(DIM))


def examples(design,panels,permuted):
    blocks,labels = [],[]
    for index,offset,count in DESIGNS[design]:
        entries = panels[index][4*offset:4*(offset+count)]
        require(len(entries)==count*4 and all(e["bits"] is not None for e in entries),"training coverage")
        inputs = [unpack(e["bits"]) for e in entries]
        y = [e["success"] for e in entries]
        groups = np.asarray(inputs,np.int64).reshape(count,4,DIM)
        blocks.append(np.roll(groups,1,axis=0).reshape(-1,DIM) if permuted else groups.reshape(-1,DIM))
        labels.extend(y)
    return np.vstack(blocks),np.array(labels,np.int64)


def centered(x,y):
    mean = x.mean(axis=0)
    a = x-mean
    coef = np.linalg.solve(a.T@a+PENALTY*np.eye(DIM),a.T@(y-y.mean()))
    return np.r_[coef,y.mean()-mean@coef]


def exact(x,y):
    require(x.shape==(len(y),DIM) and len(y)>0,"shape")
    require(np.isin(x,[0,1]).all() and np.isin(y,[0,1]).all(),"binary")
    a = np.column_stack((x,np.ones(len(y),np.int64)))
    matrix = a.T@a+np.diag([PENALTY]*DIM+[0])
    rhs = a.T@y
    work = np.column_stack((matrix,rhs)).tolist()
    width = DIM+1
    last = 1
    for i in range(width-1):
        pivot = work[i][i]
        require(pivot>0,"positive minor")
        for j in range(i+1,width):
            for k in range(i+1,width+1):
                value,residue = divmod(work[j][k]*pivot-work[j][i]*work[i][k],last)
                require(residue==0,"fraction-free reduction")
                work[j][k] = value
            work[j][i] = 0
        last = pivot
    answer = [Fraction(0)]*width
    for i in range(width-1,-1,-1):
        r = sum((work[i][j]*answer[j] for j in range(i+1,width)),Fraction(0))
        answer[i] = (work[i][-1]-r)/work[i][i]
    common = lcm(*(q.denominator for q in answer))
    numerators = [int(common*q) for q in answer]
    require(all(sum(c*w for c,w in zip(row,numerators,strict=True))==n*common
                for row,n in zip(matrix.tolist(),rhs.tolist(),strict=True)),"exact equation")
    return numerators,common


def probability(bits,model):
    nums,denom = model
    require(denom>0 and len(nums)==DIM+1,"model")
    numerator = nums[-1]+sum(a*b for a,b in zip(unpack(bits),nums[:-1],strict=True))
    chosen = min(max(numerator,0),denom)
    return chosen/denom,2*chosen<denom,2*chosen==denom
