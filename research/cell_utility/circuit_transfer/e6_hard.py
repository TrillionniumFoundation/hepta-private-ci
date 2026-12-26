"""Solve the minimum norm halfspace problem, then certify the actual saved words."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import tempfile
import time

import numpy as np

from e6_matrix import problem, MATRIX, TARGETS
from e6_rank import exact_shifts
from registered_native import build, checked, INDEX, snapshots
from registered_replay import pin,verify

PAD = 2.0**-26
TOL = 2.0**-36
LIMIT = 2048


def closest(A,b):
    """Dual insertion, dropping blocking rows while preserving active equalities."""
    n,d = A.shape
    active,lam = [],np.zeros(0)
    rhs = b+PAD
    x = np.zeros(d)
    steps = drops = dependent = 0
    while steps<LIMIT:
        residual = rhs-A@x
        i = int(np.argmax(residual))
        if residual[i]<=TOL:
            verify(len(active)==len(set(active))==len(lam) and np.all(lam>=0),"dual signs")
            return x,active,lam,dict(steps=steps,drops=drops,dependent=dependent)
        verify(i not in active,"active residual drift")
        inserted = 0.
        while steps<LIMIT:
            steps += 1
            a = A[i]
            if len(active):
                mat = A[active].T
                q,_,rank,_ = np.linalg.lstsq(mat,a,rcond=None)
                verify(rank==len(active),"working rank")
                z = a-mat@q
            else:
                q,z = np.zeros(0),a
            hit = np.flatnonzero(q>1e-13)
            if len(hit):
                ratios = lam[hit]/q[hit]
                at = int(hit[np.argmin(ratios)])
                t1 = lam[at]/q[at]
            else:
                at,t1 = None,np.inf
            denom = float(z@z)
            if denom<=1e-24:
                dependent += 1
                t2 = np.inf
            else:
                t2 = (rhs[i]-float(a@x))/denom
            t = min(t1,t2)
            verify(np.isfinite(t) and t>=0,"no stable feasible step")
            inserted += t
            lam = lam-t*q
            verify(np.min(lam,initial=0)>-1e-10,"dual underflow")
            lam = np.maximum(0,lam)
            if t2<=t1:
                active.append(i)
                lam = np.append(lam,inserted)
                # Refit the active equalities and their multipliers from QR.
                orth,r = np.linalg.qr(A[active].T,mode="reduced")
                verify(len(active)<=d and np.min(np.abs(r.diagonal()))>1e-12,"dependent active")
                w = np.linalg.solve(r.T,rhs[active])
                x = orth@w
                lam = np.linalg.solve(r,w)
                verify(np.min(lam,initial=0)>-1e-10,"refit multiplier")
                lam = np.maximum(0,lam)
                break
            active.pop(at)
            lam = np.delete(lam,at)
            drops += 1
            x = (lam@A[active] if active else np.zeros(d))+inserted*a
    raise ValueError("iteration cap")


def lower(A,b,indices,lam):
    """Feasible dual of the original problem, without padding or a radius multiplier."""
    verify(len(indices)==len(lam) and len(set(indices))==len(indices),"active ids")
    v = [F(0)]*A.shape[1]
    gain = F(0)
    for i,m in zip(indices,lam):
        t = F(float(m))
        verify(0<=i<len(A) and t>=0,"dual")
        gain += t*F(float(b[i]))
        for j in np.flatnonzero(A[i]):
            v[j] += t*F(float(A[i,j]))
    return gain-sum(q*q for q in v)/2


def head(network):
    words = np.frombuffer(network,dtype="<f8")
    return np.column_stack((words[4128:4272].reshape(3,48),words[4320:4323])).ravel()


def transact(h,codec,base,d):
    old = head(base.network)
    new = old.copy()
    changed = d!=0
    new[changed] += d[changed]
    net = bytearray(base.network)
    v = np.frombuffer(net,dtype="<f8")
    v[4128:4272] = new.reshape(3,49)[:,:48].ravel()
    v[4320:4323] = new[48::49]
    bound = dict(expected_model_revision=base.model_revision,expected_profile_id=base.profile_id)
    patch = codec.make_p641_patch(base,bytes(net),**bound)
    rows = list(struct.iter_unpack("<IQQ",patch[12:]))
    verify(all(i in INDEX for i,_,_ in rows),"mask")
    actual = checked(h,patch,base.network)
    verify(actual==bytes(net),"native")
    after,receipt = codec.materialize_candidate(base,actual,**bound)
    model = codec.decode_checkpoint(after)
    reread = codec.network_words(model)
    verify(reread==actual and codec._protected(model)==base.protected,"persistence")
    inverse = patch[:12]+b"".join(struct.pack("<IQQ",i,y,x) for i,x,y in rows)
    back = checked(h,inverse,reread)
    gzip_original = codec.restore_candidate_bytes(base,after,receipt,back,
        expected_current_checkpoint_sha256=sha256(after).hexdigest(),**bound)
    verify(gzip_original==base.checkpoint and back==base.network,"restoration")
    return after,head(reread),receipt


def fit(h,codec,base,pairs,k):
    a,b = pairs[k]
    A,rhs = [np.concatenate([x,y]) for x,y in zip(pairs["safety"],(a,b))]
    t = time.process_time_ns()
    d,ids,lam,counts = closest(A,rhs)
    elapsed = time.process_time_ns()-t
    bound = lower(A,rhs,ids,lam)
    candidate,new,receipt = transact(h,codec,base,d)
    old = head(base.network)
    actual = sum((F(float(y))-F(float(x)))**2 for x,y in zip(old,new))
    verify(actual==F(receipt["actual_squared_difference"])<=base.maximum_radius**2,"saved radius")
    safety = exact_shifts(*pairs["safety"],old,new)
    anchor = exact_shifts(a,b,old,new)
    verify(safety["violated"]==anchor["violated"]==0,"saved feasibility")
    upper = actual/2
    verify(upper>=bound,"weak duality")
    return candidate,dict(status="feasible",candidate=pin(candidate),cpu_solver_ns=elapsed,
             active=len(ids),counts=counts,changed=receipt["changed_words"],
             safety=safety,anchor=anchor,squared_norm=str(actual),
             lower=str(bound),upper=str(upper),gap=float(upper-bound),restored=True)


def run(hia,cc,path,source,archive):
    pairs = problem(archive)
    codec,bag = snapshots(source,archive)
    base = bag["original_complete_e6"]
    with tempfile.TemporaryDirectory() as tmp:
        kernel,meta = build(hia,cc,path,Path(tmp))
        results = {}
        for k in TARGETS:
            if not len(pairs[k][1]):
                results[k] = dict(status="no_anchor")
                continue
            try:
                _,results[k] = fit(kernel,codec,base,pairs,k)
            except (ValueError,ArithmeticError,np.linalg.LinAlgError) as err:
                results[k] = dict(status="not_certified",reason=str(err)[:110])
    return dict(matrix=MATRIX,source=pin(base.checkpoint),native=meta,padding=PAD,
                radius=str(base.maximum_radius),results=results,adoption=False,
                actual_policy_evaluated=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
