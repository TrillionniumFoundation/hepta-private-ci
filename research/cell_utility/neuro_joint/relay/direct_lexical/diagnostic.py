"""No diagnostic sufficient statistic is sent to the root or retained in the training state."""
import numpy as np
from scipy.linalg import solve

from ..model import check


def normal(a,y):
    gram = a.T@a
    gram.flat[::len(gram)+1] += 4.
    return solve(gram,a.T@y,assume_a="pos")


def signal(a,y,idx):
    h = a[:,idx]
    coeff = normal(h,y)
    residual = y-h@coeff
    return a[:,65:].T@residual,residual,coeff


def form(rows,idx,mode):
    values = []
    for i,(a,y,shuffled) in enumerate(rows):
        if mode=="zeros":
            values.append(np.zeros(256))
            continue
        label = shuffled if mode=="labels" and i else y
        value,_,_ = signal(a,label,idx)
        if mode=="coordinates" and i:
            value = np.random.default_rng([17503,i]).permutation(value)
        values.append(value)
    return values


def approximate(incoming,x,total,mode):
    summed = np.sum(incoming,axis=0)
    if mode=="root":
        divisor = 4.+(total/len(x))*np.sum(x*x,axis=0)
    else:
        divisor = 4.+total/256.
    return summed/divisor


def audit(rows,idx,history,installed,lexical,values,incoming,mode):
    residuals = []
    optimality = 0.
    for a,y,_ in rows:
        _,r,b = signal(a,y,idx)
        optimality = max(optimality,float(np.max(abs(a[:,idx].T@r-4.*b))))
        residuals.append(r)
    r = np.concatenate(residuals)
    check(optimality<1.e-8,"local history")
    design,y,_ = (np.concatenate(cols) for cols in zip(*rows,strict=True))
    h,x = design[:,idx],design[:,65:]
    history_err = float(np.max(abs(history-normal(h,y))))
    check(history_err<1.e-9,"pooled history")
    gram = x.T@x
    exact = normal(x,r)
    target = x.T@r
    check(np.max(abs((gram+4.*np.eye(256))@exact-target))<1.e-8,"pooled lexical")
    if mode in ("isotropic","root"):
        check(np.max(abs(target-np.sum(values,axis=0)))<1.e-8,"pooled direction")
    diagonal = np.diag(gram)
    oracle = target/(4.+diagonal)
    iso = np.full(256,len(r)/256.)
    local = rows[0][0][:,65:]
    root = (len(r)/len(local))*np.sum(local*local,axis=0)
    joint = np.column_stack((h,x))
    joint_fit = normal(joint,y)
    b = installed[65:]
    def loss(g):
        return float(np.sum((x@g-r)**2)+4.*np.sum(g*g))
    def full(v):
        return float(np.sum((joint@v-y)**2)+4.*np.sum(v*v))
    def error(v):
        return float(np.linalg.norm(v-diagonal)/max(np.linalg.norm(diagonal),1.e-30))
    def off(v):
        return float(np.linalg.norm(np.diag(v)-gram)/max(np.linalg.norm(gram),1.e-30))
    optimum = loss(exact)
    gap = loss(b)-optimum
    joint_gap = full(np.r_[installed[idx],b])-full(joint_fit)
    norm = float(np.linalg.norm(b-exact))
    identity = float(abs(gap-4.*norm**2-np.linalg.norm(x@(b-exact))**2))
    check(identity<1.e-8 and min(gap,joint_gap)>=-1.e-8,"positive gap")
    return dict(local=optimality,history=history_err,diagonal_iso=error(iso),
                diagonal_root=error(root),matrix_iso=off(iso),matrix_root=off(root),
                incoming=float(np.max(abs(np.stack(incoming)-np.stack(values)))),
                outgoing=float(np.max(abs(lexical-b))),coefficient=norm,gap=gap,
                identity=identity,diagonal_gap=loss(oracle)-optimum,joint_gap=joint_gap,
                history_adjustment=float(np.linalg.norm(history-joint_fit[:len(idx)])))
