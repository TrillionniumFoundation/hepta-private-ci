"""Compete across three sources, four smoothers, and multiple retained training sizes."""
import numpy as np
from suffix_inputs import check,sha
from suffix_train import MASK,EOS
from tree_fit import Tree


KINDS = ("joint8","joint64","types6","types2")
SIMPLE = tuple(k+s for k in KINDS for s in ("S","U"))
NAMES = SIMPLE+tuple("ABCD")


def verify(p):
    check(p.min()>0 and np.max(np.abs(p.sum(axis=-1)-1.))<1.e-10,"positive distribution")


def types(tree):
    marginal = tree.total
    support = np.count_nonzero(marginal,axis=1)
    den = support+marginal.sum(axis=1)
    check(support.min()>0,"unused node")
    p = np.empty_like(marginal,dtype=float)
    p[0] = (marginal[0]+support[0]/30)/den[0]
    for sl in tree.bands:
        p[sl] = (marginal[sl]+support[sl,None]*p[tree.parent[sl]])/den[sl,None]
    verify(p)
    return p


class Bank:
    def __init__(self,counts):
        t = Tree(counts)
        a,b,c = t.solve(8.),t.solve(64.),types(t)
        t.verify(a,8.)
        t.verify(b,64.)
        self.keys = t.keys.copy()
        self.p = np.stack((a,b,c),axis=1)
        verify(self.p)
        self.row = np.arange(t.size,dtype=np.int64)
        for sl in t.bands[2:]:
            self.row[sl] = self.row[t.parent[sl]]
        check(t.keys[self.row].max()<2048,"two-symbol limit")

    def index(self,h,j):
        idx = np.zeros(len(h),dtype=np.int64)
        active = np.arange(len(h))
        for d in range(min(6,j),0,-1):
            mark = 1<<(5*d)
            key = mark|(h[active]&(mark-1))
            slot = np.minimum(self.keys.searchsorted(key),len(self.keys)-1)
            hit = self.keys[slot]==key
            idx[active[hit]] = slot[hit]
            active = active[~hit]
            if not len(active):
                break
        return idx


def laws(banks,h,j):
    result = np.empty((len(h),len(banks),4,4,30),dtype=np.float64)
    for n,stage in enumerate(banks):
        for i,model in enumerate(stage):
            row = model.index(h,j)
            result[:,n,:3,i] = model.p[row]
            result[:,n,3,i] = model.p[model.row[row],2]
    result[:,:,:,3] = result[:,:,:,:3].mean(axis=3)
    return result.reshape(len(h),-1,30)


def initial(k):
    check(k>0,"stages")
    arm = np.zeros((8,16*k))
    for i in range(4):
        off = 16*(k-1)+4*i
        arm[2*i,off:off+3] = 1./3
        arm[2*i+1,off+3] = 1.
    a = arm.mean(axis=0)
    b = np.tile(a[-16:],k)/k
    c = a.copy()
    if k>1:
        c[-16:] *= .75
        c[:-16] = .25*np.tile(a[-16:],k-1)/(k-1)
    init = np.vstack([arm,a,b,c,c])
    check((init>=0).all() and np.max(abs(init.sum(axis=1)-1))<=1.e-14,"prior")
    return init


def combine(p,v):
    out = np.einsum("be,bey->by",p,v)
    verify(out)
    return out


def consume(mass,observed,prior,reset):
    post = mass*observed
    post /= post.sum(axis=1,keepdims=True)
    if reset:
        post = (31*post+prior)/32
    return post


def generate(banks,prior,h,mass,j,arm):
    h = h.copy()
    mass = mass.copy()
    active = np.ones(len(h),dtype=bool)
    answer = np.full((8,len(h)),EOS,dtype=np.int64)
    # S and U and A have nonzero prior only at the latest scale.
    only_last = arm in SIMPLE or arm=="A"
    sources = banks[-1:] if only_last else banks
    if only_last:
        mass = mass[:,-16:]
        prior = prior[-16:]
    for depth in range(8):
        i, = np.nonzero(active)
        if not len(i):
            break
        prob = laws(sources,h[i],j+depth)
        y = combine(mass[i],prob).argmax(axis=1)
        answer[depth,i] = y
        mass[i] = consume(mass[i],prob[np.arange(len(i)),:,y],prior,arm=="D")
        h[i] = ((h[i]<<5)|y)&MASK
        active[i] = y!=EOS
    return answer


def posterior_checks(priors,expert,scored,lengths,history):
    # expert is per-request total negative log-likelihood for each elementary source.
    actual = np.column_stack([scored[key][:,0] for key in NAMES])
    gaps = {}
    for a,key in enumerate(NAMES[:-1]):
        active = priors[a]>0
        term = np.log(priors[a,active])-expert[:,active]
        independent = -np.logaddexp.reduce(term,axis=1)
        difference = float(np.max(abs(independent-actual[:,a])))
        excess = float(np.max(actual[:,a]+term.max(axis=1)))
        gaps[key] = dict(identity=difference,expert_excess=excess)
    b = scored["B"][:,0]
    c = scored["C"][:,0]
    d = scored["D"][:,0]
    a = scored["A"][:,0]
    snapshots = history+[a]
    reset = float(np.max(d-c-(lengths-1)*np.log(32./31)))
    latest = float(np.max(c-a-np.log(4./3)))
    retained = [float(np.max(b-prev-np.log(len(snapshots)))) for prev in snapshots]
    return dict(arms=gaps,d_vs_c=reset,c_vs_a=latest,b_vs_all=retained)


def verify_regret(proof):
    values = [proof["d_vs_c"],proof["c_vs_a"],*proof["b_vs_all"]]
    for x in proof["arms"].values():
        values.extend([x["identity"],x["expert_excess"]])
    check(np.isfinite(values).all() and max(values)<=1e-9,"online comparison")


def run_stage(banks,y,lengths,history):
    n = y.shape[1]
    check(len(lengths)==n and min(lengths)>=17,"requests")
    priors = initial(len(banks))
    m = {k:np.tile(v,(n,1)) for k,v in zip(NAMES,priors)}
    h = np.zeros(n,dtype=np.int64)
    scored = {k:np.zeros((n,5)) for k in NAMES}
    free = {}
    expert = np.zeros_like(m["A"])
    for j,token in enumerate(y):
        if j==8:
            for a,key in enumerate(NAMES):
                generated = generate(banks,priors[a],h,m[key],j,key)
                free[key] = sha(generated.astype("u1").tobytes())
                match = generated==y[8:16]
                scored[key][:,3] = match.mean(axis=0)
                scored[key][:,4] = match.all(axis=0)
        i, = np.nonzero(lengths>j)
        target = token[i]
        prob = laws(banks,h[i],j)
        row = np.arange(len(i))
        evidence = prob[row,:,target]
        expert[i] -= np.log(evidence)
        for a,key in enumerate(NAMES):
            s = scored[key]
            mass = m[key][i]
            p = combine(mass,prob)
            true = p[row,target]
            s[i,0] -= np.log(true)
            s[i,1] += (p*p).sum(axis=1)+1.-2.*true
            s[i,2] += p.argmax(axis=1)==target
            m[key][i] = consume(mass,evidence,priors[a],key=="D")
        h[i] = ((h[i]<<5)|target)&MASK
        del prob
    proof = posterior_checks(priors,expert,scored,lengths,history)
    history.append(scored["A"][:,0].copy())
    for s in scored.values():
        s[:,:3] /= lengths[:,None]
        check(np.isfinite(s).all() and s.min()>=-1.e-14,"scores")
    return scored,free,proof
