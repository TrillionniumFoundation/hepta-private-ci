"""Native CellHeadV1 vs a bounded independent Q24 reference and frozen decisions."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys
import numpy as np
from .mass_clock import solve,unit
from .mass_direct import best
from .mass_inputs import D,T,admit,code,data,need
from .mass_menu import features
from .mass_menu_score import panels,predict
from .mass_score import HERE,decision

Q = 1<<24


def q(x):
    need(np.isfinite(x).all() and np.max(np.abs(x))<=8,"unrepresentable")
    return np.rint(x*Q).astype("<i8")


def reference(x,w):
    a,b = q(x),q(w)
    need(int(np.abs(a).max())*int(np.abs(b).max())*64<2**63,"i64 risk")
    p = a@b
    s = np.sign(p)*(np.abs(p)//Q)
    need(np.max(np.abs(s))<=8*Q,"output range")
    return s


def sources(root):
    x,y,lang,_,f,_ = data(root,True)
    ix,truth = admit(y,lang,f)
    a,_ = features(root,"e")
    b,_ = features(root,"v")
    ws,*_ = predict(root)
    raw = json.loads((HERE/"mass_score.json").read_bytes())["rows"]
    saved = json.loads((HERE/"mass_menu_score.json").read_bytes())["panels"]
    z = unit(x)
    w = solve(x[ix],truth)
    need(decision(best(z@w))==raw["selected_15_7"]["decision"],"M")
    yield "M",z,w,y
    for key in ["shift","any"]:
        labels = [y[:D]]
        for name,u,t,_ in panels(root):
            need(decision(best(u@ws[key]))==saved[name][key]["actions"],key+name)
            labels.append(t)
        yield key,np.vstack((a,b[:2200])),ws[key],np.concatenate(labels)


def frame(items):
    buf = bytearray(b"MCELL001")
    for key,x,w,y in items:
        need(x.shape==(len(y),64) and w.shape==(64,60),"shape")
        buf.extend(len(y).to_bytes(4,"little"))
        buf.extend(q(w.T).tobytes())
        buf.extend(q(x).tobytes())
    return buf


def evaluate(x,w,y,block):
    s = reference(x,w)
    actual = block[:,:60]
    need(np.array_equal(actual,s),"native score")
    pick = block[:,60]
    need(np.array_equal(pick,s.argmax(1)),"winner reduction")
    raw = x@w
    prior = best(raw)
    norm = np.abs(x).sum(1)+np.abs(w).sum(0).max()
    # At most 128 basic fp64 operations on entries <= 8. Includes norm rounding.
    bound = norm/(2*Q)+64/(4*Q**2)+1/Q+1e-9
    error = np.abs(raw-s/Q).max(1)
    need(np.all(error<=bound),"bound")
    gap = np.diff(np.partition(raw,-2,axis=1)[:,-2:],axis=1).ravel()
    clear = gap>2*(bound+59e-10)
    changed = prior!=pick
    need(not changed[clear].any(),"clear")
    equal = (s==s.max(1)[:,None]).sum(1)>1
    out = {}
    for j,sl in enumerate([slice(D,T),slice(T,None)]):
        old,new,label = prior[sl],pick[sl],y[sl]
        if not len(label):
            continue
        chosen = np.arange(len(label))%10>=4
        def hits(p):
            return int(np.sum((p==label)&chosen))
        out[str(j+1)] = dict(rows=int(chosen.sum()),prior=hits(old),native=hits(new),
                             fixes=hits(np.where(new==old,-1,new)),losses=hits(np.where(new==old,-1,old)),
                             native_actions=decision(new))
    count = lambda sel:int(np.count_nonzero(sel))
    return dict(rows=len(y),matches=s.size,winners=decision(pick),
                certified=count(clear),ties=count(equal),changed=count(changed),
                changed_unique=count(changed&~equal),changed_cell=count(prior//15!=pick//15),
                strict_cross=count(changed&~equal&(prior//15!=pick//15)),
                max_error=float(error.max()),max_bound=float(bound.max()),
                scores=sha256(actual.tobytes()).hexdigest(),tests=out)


def run(root,exe):
    items = list(sources(root))
    buf = frame(items)
    out = subprocess.run([exe],input=buf,stdout=subprocess.PIPE,check=True,timeout=60).stdout
    scores = np.frombuffer(out,dtype="<i8").reshape(-1,61)
    result = {}
    start = 0
    for k,x,w,y in items:
        result[k] = evaluate(x,w,y,scores[start:start+len(x)])
        start += len(x)
    need(start==len(scores)==14912,"rows")
    return dict(models=result,input=sha256(buf).hexdigest(),output=sha256(out).hexdigest(),
                calls=start,heads=4*start,checks_per_type=len(items))


if __name__=="__main__":
    print(code(run(*sys.argv[1:])))
