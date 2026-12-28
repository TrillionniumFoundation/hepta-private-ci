"""Post-hoc feasibility only. Do not use held-out gains to choose an online policy."""
import base64
from hashlib import sha256
from itertools import combinations_with_replacement,permutations
import json
from pathlib import Path
import sys
import zlib

import numpy as np

D=6144
K=462
L=64
ORDERS=list(permutations(range(6)))
ROTATION=[ORDERS.index(p[1:]+p[:1]) for p in ORDERS]
GRID=sorted([w.count(j) for j in range(6)] for w in combinations_with_replacement(range(6),6))
W=np.array(GRID,dtype=np.int64)
RANK={tuple(w):i for i,w in enumerate(GRID)}
ASSIGN=np.array([[RANK[tuple(w[j] for j in p)] for w in GRID] for p in ORDERS])
STRENGTH=np.arange(L+1)[:,None,None]
CASES="8cb3905778281a8474af0132e8b32fdf10389ccc6e451da7037c463572d9ba5b"


def wire(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def check(v):
    if not v:
        raise ValueError("permutation check")


def read(src):
    packet=json.loads(src)
    raw=zlib.decompress(base64.b64decode(packet["payload"],validate=True))
    check(sha256(raw).hexdigest()==packet["digest"]==CASES and len(raw)==packet["size"])
    items=json.loads(raw)["cases"]
    check(len(items)==18)
    return items


def losses(path,weights,rows):
    deployed=W[path]
    m=np.array(weights,dtype=np.int64)
    total=int(m.sum())
    check(0<total<=K*2**20 and min(weights)>0)
    table=np.array(rows,dtype=np.int64)
    n0,n1=table[:,0],table[:,1]
    inputs=table[:,2:].T.copy()
    # Fold equivalent centers first, then calculate the 192 predictions in int64.
    coeff=np.stack([deployed[ids].T@m for ids in ASSIGN])
    check(np.all(coeff.sum(1)==6*total))
    full=(coeff@inputs)*K
    uniform=(deployed.sum(0)@inputs)*total
    den=L*K*total
    check(D*den<2**57 and full.max()<=D*K*total and uniform.max()<=D*K*total)
    parts=[]
    for k in range(0,len(ORDERS),24):
        v=full[k:k+24]
        num=STRENGTH*(v-uniform)+(L*uniform+den//2)
        q=num//den
        check(q.min()>=0 and q.max()<=D)
        parts.append((q*q)@n0+((D-q)**2)@n1)
    return np.concatenate(parts,axis=1)


def digest(data):
    return sha256(data.astype("<i8").tobytes()).hexdigest()


def compare(current,old,pure):
    check(current.shape==old.shape==(6,3,L+1,720))
    controls=[old,np.broadcast_to(current[:,:,0:1,0:1],current.shape),
              np.broadcast_to(pure[:,:,None,None],current.shape),current[:,:,:,ROTATION]]
    check((current[:,:,0]==controls[1][:,:,0]).all() and (old[:,:,0]==current[:,:,0]).all())
    check((old[:,0]==controls[1][:,0]).all())
    def review(which):
        total=current[which].sum((0,1))
        aggregate=current[which].sum(0)
        # [controls, sites, generation, strength, permutation]
        gain=np.stack([r[which]-current[which] for r in controls])
        allsites=gain.sum(1)
        safe=np.minimum(allsites,allsites-gain.max(1))
        bystage=safe.min(0)
        strict=bystage.min(0)
        ax=tuple(int(i) for i in np.unravel_index(strict.argmax(),strict.shape))
        carry=safe[:3].min((0,1))
        envelope=np.minimum(allsites[1],allsites[1]-gain[1].max(0))
        result=dict(sites=which,actual=bystage[:,-1,0].tolist(),
                    identity_best=int(strict[:,0].max()),identity_arg=int(strict[:,0].argmax()),
                    strict_choices=int((strict>0).sum()),optimum=int(strict[ax]),best=ax,
                    diagnostic_order=ORDERS[ax[1]],diagnostic_strength=ax[0],
                    diagnostic_by_control=safe[:,:,ax[0],ax[1]].tolist(),
                    stages_feasible=(bystage>0).sum((1,2)).tolist(),
                    stages_max=bystage.max((1,2)).tolist(),
                    best_without_rotation=int(carry.max()),
                    reset_max=int(envelope.min(0).max()),
                    reset_identity_max=int(envelope[:,:,0].min(0).max()),
                    positive_against_reset=int((envelope.min(0)>0).sum()),
                    actual_rank=1+int((total[-1]<total[-1,0]).sum()),
                    actual_ties=int((total[-1]==total[-1,0]).sum()),
                    stage_ranks=(1+(aggregate[:,-1]<aggregate[:,-1,:1]).sum(1)).tolist(),
                    transfer_digest=digest(strict))
        check(result["optimum"]>=int(strict[-1,0]))
        return result
    return dict(six=review(list(range(6))),four=review(list(range(2,6))),
                current=digest(current),lagged=digest(old),pure=digest(pure))


def run(packet):
    items=read(packet)
    now=[]
    old=[]
    pure=[]
    for path,weights,lag,rows,ref in items:
        a=losses(path,weights,rows)
        b=losses(path,lag,rows)
        check([a[-1,0],a[0,0],b[-1,0],a[-1,ROTATION[0]]]==ref[:4])
        now.append(a)
        old.append(b)
        pure.append(ref[4])
    data=np.array([now,old]).reshape(2,6,3,L+1,720)
    return dict(cases=CASES,outputs=int(data.size*192),losses=int(data.size),
                report=compare(*data,np.array(pure,dtype=np.int64).reshape(6,3)))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]).read_bytes())))
