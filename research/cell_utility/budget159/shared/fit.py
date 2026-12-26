"""World-weighted independent summaries and fixed E6 rows. No probabilities enter the fit."""
from hashlib import sha256
import numpy as np
from ..order.solve import planes
from ..active.minimum import active
from ..writeback.compile import design,project
from ..writeback.study import timed
from ..causal.tree import END
from ..reproduce import require


def terminal(node):
    a,children = node
    if a in END:
        return {a}
    return set().union(*(terminal(child) for child in children))


def safe(old,new):
    """Only legal trees from expand are allowed. Match every possible branch on the prefix."""
    a,x = old
    b,y = new
    if b in END:
        return not y and terminal(old)=={b}
    return (a==b and len(x)==len(y)>0 and all(safe(i,j) for i,j in zip(x,y,strict=True)))


def pack(gram,rhs):
    return np.r_[gram[np.triu_indices(49)],rhs.ravel()].astype("<f8").tobytes()


def unpack(raw):
    require(type(raw) is bytes and len(raw)==10976,"frame")
    s = np.frombuffer(raw,dtype="<f8")
    require(np.isfinite(s).all(),"finite")
    a = np.zeros((49,49))
    i,j = np.triu_indices(49)
    a[i,j] = a[j,i] = s[:-147]
    return a,s[-147:].reshape(49,3)


def system(rows):
    g,h = (sum(x for x,y in rows),sum(y for x,y in rows))
    return g/len(rows)+np.eye(49)/4096,h/len(rows)


def direct(rows,radius):
    g,h = system(rows)
    return project(np.linalg.solve(g,h).T,radius)


def adam(rows,radius):
    g,h = system(rows)
    v = best = first = second = np.zeros((3,49))
    low = 0.
    for i in range(1,257):
        z = v@g
        grad = 2*(z-h.T)
        first = .9*first+.1*grad
        second = .999*second+.001*grad**2
        v = project(v-.01*(first/(1-.9**i))/(np.sqrt(second/(1-.999**i))+1.e-8),radius)
        value = float((v*(v@g-2*h.T)).sum())
        if value<low:
            best,low = v,value
    return best


def source(ctx,actor,public,radius,clock):
    direct_rows,local = [],[]
    for pub in public:
        old,target,x,d = timed(clock,"design",design,ctx,actor,pub)
        direct_rows.append((x.T@x/len(x),x.T@d/len(x)))
        if old==target:
            local.append(np.zeros((3,49)))
        else:
            a,b = timed(clock,"planes",planes,ctx,actor,pub,target,x)
            v,_,_ = timed(clock,"compile_one",active,a,b)
            local.append(project(v.reshape(3,49),radius))
    return direct_rows,local


def fit(ctx,actor,public,radius,clock):
    require(len(public)==256,"eight equal blocks")
    wires,average,pooled,individual = [],[],[],[]
    for i in range(8):
        block,weights = source(ctx,actor,public[i*32:i*32+32],radius,clock)
        pooled.extend(block)
        mean = tuple(np.mean(group,axis=0) for group in zip(*block))
        wires.append(pack(*mean))
        average.append(direct([mean],radius))
        individual.append(np.mean(weights,axis=0))
    summaries = [unpack(frame) for frame in wires]
    models = {"cells"+str(k):timed(clock,"solve_"+str(k),direct,summaries[:k],radius) for k in (1,2,4,8)}
    models["mean_local"] = project(np.mean(average,axis=0),radius)
    models["mean_active"] = project(np.mean(individual,axis=0),radius)
    models["adam"] = timed(clock,"adam",adam,summaries,radius)
    v = np.zeros((3,49))
    v[:,-1] = -1./64
    models["bias_g2"] = v
    ref = models["cells8"]
    changes = {k:float(np.max(np.abs(direct(z,radius)-ref))) for k,z in (
        ("central",pooled),("reverse",summaries[::-1]),("duplicate",summaries+summaries))}
    require(max(changes.values())<1.e-8,"numerical drift")
    meta = dict(frames=[sha256(w).hexdigest() for w in wires],frame_bytes=len(wires[0]),
                total_bytes=sum(map(len,wires)),max_difference=changes)
    return models,meta
