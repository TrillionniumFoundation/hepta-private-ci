"""Low-rank sender curvature and single-round correction of quantized local edits."""
from hashlib import sha256
from struct import Struct
import numpy as np

from massive_panel import require
from massive_residual_peer import STEP

RANKS = (0,1,2,4,8,16,32,64)
RIDGE = 64.
META = Struct("<4sBBH32s32s")
EYE = np.eye(64)


def encode(g,packet,k):
    require(k in RANKS[1:] and g.shape==(64,64) and np.isfinite(g).all() and
            np.array_equal(g,g.T) and 0<=packet["peer"]<4,"gram")
    ev,c = np.linalg.eigh(g)
    require(ev[0]>=-1e-9,"positive semidefinite")
    ids = np.arange(63,63-k,-1)
    rows = c[:,ids].T.copy()
    rows[rows[np.arange(k),np.argmax(abs(rows),axis=1)]<0]*=-1
    rows*=np.sqrt(np.maximum(ev[ids],0))[:,None]
    wire = rows.astype("<f2").tobytes(order="C")
    h = META.pack(b"HC03",packet["peer"],k,len(wire),bytes.fromhex(packet["ref"]),
                  bytes.fromhex(packet["stamp"]))
    blob = h+wire
    return blob+sha256(blob).digest()


def decode(blob,packet,k):
    require(k in RANKS[1:] and type(blob) is bytes and len(blob)==META.size+128*k+32 and
            sha256(blob[:-32]).digest()==blob[-32:],"frame")
    magic,rank,rows,n,scope,digest = META.unpack_from(blob)
    require((magic,rank,rows,n,scope.hex(),digest.hex())==
            (b"HC03",packet["peer"],k,128*k,packet["ref"],packet["stamp"]),"identity")
    v = np.frombuffer(blob,dtype="<f2",count=64*k,offset=META.size).reshape(k,64).astype(float)
    require(np.isfinite(v).all(),"finite")
    return v


def restore(vectors,local):
    require(len(vectors)==len(local)>0 and all(np.isfinite(q).all() and q.shape==(64,60)
            for q in local) and all(v.ndim==2 and v.shape[1]==64 for v in vectors),"dimensions")
    u = np.vstack(vectors)
    a = RIDGE*EYE+u.T@u
    rhs = RIDGE*sum(local)
    for v,q in zip(vectors,local,strict=True):
        rhs+=v.T@(v@q)
    return np.linalg.solve(a,rhs)


def compact(vectors,local):
    # Same update in the space of the selected rows. Useful when few directions are sent.
    u = np.vstack(vectors)
    total = sum(local)
    defect = np.vstack([v@(q-total) for q,v in zip(local,vectors,strict=True)])
    return total+u.T@np.linalg.solve(RIDGE*np.eye(len(u))+u@u.T,defect)


def quality(active,vectors,local,approx,ideal):
    require(len(active)==len(vectors)==len(local),"membership")
    defect = np.zeros_like(ideal)
    bound = 0.
    for (g,d,e,_),v,q in zip(active,vectors,local,strict=True):
        h = v.T@v
        # A(approx-ideal) = sum [(G-H)(approx-Q)+(G+lambda I)(Q-E)].
        defect+=(g-h)@(approx-q)+(g+RIDGE*EYE)@(q-e)
        bound+=np.linalg.norm(g-h,2)*np.linalg.norm(approx-q)+np.linalg.norm(g+RIDGE*EYE,2)*np.linalg.norm(q-e)
    a = RIDGE*EYE+sum(s[0] for s in active)
    error = np.linalg.norm(approx-ideal)
    tight = np.linalg.norm(defect)/RIDGE
    require(np.max(abs(a@(approx-ideal)-defect))<1e-10 and error<=tight+1e-11 and
            tight<=bound/RIDGE+1e-11,"identity")
    return [float(error),float(tight),float(bound/RIDGE)]


def corrected(data,states,packets,k):
    vectors = []
    costs = []
    for (g,_,_,_),packet in zip(states,packets,strict=True):
        if k==0:
            v = np.zeros((0,64))
        else:
            blob = encode(g,packet,k)
            v = decode(blob,packet,k)
            costs.append([len(blob),sha256(blob).hexdigest()])
        vectors.append(v)
    table = {}
    norms = {}
    for mask in range(1,16):
        ids = [j for j in range(4) if mask&(1<<j)]
        members = [states[i] for i in ids]
        vs = [vectors[i] for i in ids]
        target = np.linalg.solve(RIDGE*EYE+sum(s[0] for s in members),sum(s[1] for s in members))
        live = sum(s[3][3840:] for s in members)>0
        out = {}
        errors = {}
        for use_raw in (False,True):
            local = [s[2] if use_raw else s[3][:3840].reshape(60,64).T/STEP for s in members]
            t = restore(vs,local)
            if len(ids)==1:
                require(np.max(abs(t-local[0]))<1e-11,"singleton")
            if k*len(ids)<=64:
                require(np.max(abs(compact(vs,local)-t))<1e-11,"dual")
            key = "unrounded" if use_raw else "quantized"
            errors[key] = quality(members,vs,local,t,target)
            out[key] = 2*data.p+t
        table[mask] = (out,live)
        norms[str(mask)] = errors
    return table,norms,costs
