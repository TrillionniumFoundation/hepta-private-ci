"""Two-pass distributed feature screening and conditional readouts."""
from pathlib import Path
import json
import sys
import numpy as np
from scipy import sparse
from scipy.linalg import solve
from threadpoolctl import threadpool_limits
from .entry import (K,FIRST,SEEDS,HERE,need,measured,digest,bp,open_data,input_text,history,steps,
                    counts,verify,merged,deps,old_only,parts,lookup,emission,learn,
                    BINS,CONTEXT,incumbent,aggregate,compare,gate,Fraction)

WIDTHS = (128,0,32,256,1024)
MODES = ("main","swap_suffix","swap_entry","direct","argmax","transition","small","large","full")
BITS = dict(transition=0,small=32,large=256,full=1024)


def rank(pair,s):
    n,a = pair
    classes = n[s].sum(axis=(0,1)).astype(float)
    col = a[:,s].astype(float)
    size = classes.sum()
    mass = col.sum(axis=1)
    valid = (mass>0)&(mass<size)
    present = classes>0
    exp = mass[valid,None]*classes[None,present]/size
    score = np.zeros(len(a))
    score[valid] = np.sum((col[valid][:,present]-exp)**2*(1/exp+1/(classes[present]-exp)),axis=1)
    need(np.all(np.isfinite(score)))
    return np.argsort(-score.reshape(-1,BINS),kind="stable",axis=1)+BINS*np.arange(4)[:,None]


def dictionary(pair):
    return [rank(pair,s) for s in (0,1)]


def selected(order,w):
    return np.sort(order[:,:w].ravel())


def structure(x,prev,k):
    # previous decision, position, their interaction, user/reply length and bias
    a = np.column_stack((prev,11+k,21+11*k+prev,131+x[:,21:28].argmax(axis=1),
                         138+x[:,28:32].argmax(axis=1),np.full(len(k),142)))
    return sparse.csr_matrix((np.ones(a.size),a.ravel(),np.arange(len(a)+1)*6),shape=(len(a),143))


def contribution(data,m,columns):
    x,y,o = data
    p,s = history(y,o)
    common = structure(x,p,steps(o))
    gram = []
    for phase,cols in enumerate(columns):
        use = s==phase
        z = sparse.hstack([m[use][:,cols],common[use]],format="csr")
        gram.append(((z.T@z).tocsr(),z.T@np.eye(K)[y[use]]))
    return gram


def build(moments):
    coeff = []
    errors = []
    for sources in zip(*moments,strict=True):
        matrices,terms = zip(*sources,strict=True)
        f = sum(matrices)
        need((f-sum(matrices[::-1])).nnz==0)
        a = f.toarray()
        b = sum(terms)
        need(np.array_equal(b,sum(terms[::-1])))
        need(0<a[-1,-1]==b[-1].sum()<2**26)
        a.flat[::len(a)+1] += 8
        a[-1,-1] -= 8
        w = solve(a,b,assume_a="pos")
        err = np.max(abs(a@w-b))
        need(err<1e-7)
        errors.append(float(err))
        coeff.append(w)
    return coeff,errors


def fit(blocks,wide,w,order):
    cols = [selected(p,w) for p in order]
    rows,times = [],[]
    for i in range(8,14):
        q,t = measured(lambda:contribution(blocks[i][0],wide[i],cols))
        rows.append(q)
        times.append(t)
    (weights,err),cost = measured(lambda:build(rows))
    return (cols,weights),dict(parts=times,reduce=cost),err


def project(net,m):
    columns,weights = net
    return np.stack([m[:,j]@w[:len(j)] for j,w in zip(columns,weights,strict=True)],axis=1)


def scores(net,features,x,p,k):
    u = structure(x,p,k)
    a = np.column_stack([w[-143:] for w in net[1]])
    return features+(u@a).reshape(len(p),2,K)


def setup(mode,nets,m,previous):
    net = nets[BITS.get(mode,128)]
    extra = mode in ("swap_entry","swap_suffix")
    return net,project(net,m),emission(previous,m) if extra else None


def predict(base,mode,net,x,p,k,s,t,projection,prior,extra):
    z = scores(net,projection,x,p,k)
    if extra is not None:
        old = lookup(prior,extra,k,p)
        phase = 0 if mode=="swap_suffix" else 1
        z[:,phase] = old[:,phase]
    v,j = parts(z[:,0])
    if mode in ("direct","argmax"):
        active = z[:,0,:FIRST].argmax(axis=1)
    else:
        active = incumbent(base,x,p)
    u = np.where(v>t,j,active)
    return np.where(s,z[:,1].argmax(axis=1),u),v


def roll(base,mode,spec,x,o,t,prior):
    net,proj,extra = spec
    need(np.all(x[:,:K+1]==0))
    result = np.full(len(x),K,dtype=int)
    advantage = np.zeros(len(x))
    p = np.full(len(o)-1,K,dtype=int)
    s = np.zeros(len(p),dtype=bool)
    k = steps(o)
    for g in range(int(max(np.diff(o)))):
        r = np.flatnonzero(g<np.diff(o))
        i = o[r]+g
        action,v = predict(base,mode,net,x[i],p[r],k[i],s[r],t,proj[i],prior,
                           extra[i] if extra is not None else None)
        result[i] = action
        advantage[i] = v
        p[r] = action
        s[r] |= action>=FIRST
    need(result.max()<K)
    return result,advantage


def calibrate(base,mode,nets,blocks,wide,prior,cuts):
    if mode=="argmax":
        return 0.
    values = []
    for i in (14,15):
        (x,y,o),mask = blocks[i]
        spec = setup(mode,nets,wide[i],prior)
        pred,v = roll(base,mode,spec,x,o,np.inf,prior)
        need(pred.max()<FIRST)
        values.extend(np.maximum.reduceat(v,o[:-1])[mask&old_only(y,o)].tolist())
    need(len(values)==2081)
    return cuts.threshold(values,Fraction(1,100))


def screen(blocks,wide):
    bank = [counts(blocks[i][0],wide[i]) for i in range(8,14)]
    pair = merged(bank)
    return bank,pair,dictionary(pair)


def deletes(blocks,wide,bank,order):
    result = verify(bank)
    differences = []
    n,a = merged(bank)
    for i,(u,v) in enumerate(bank):
        alt = dictionary((n-u,a-v))
        cold = dictionary(merged(bank[:i]+bank[i+1:]))
        need(all(np.array_equal(f,b) for f,b in zip(alt,cold,strict=True)))
        cols = [selected(p,128) for p in alt]
        changes = [len(set(selected(order[j],128))-set(cols[j])) for j in (0,1)]
        # Old local design matrices cannot be reused when the selected vocabulary changes.
        rows = [contribution(blocks[j][0],wide[j],cols) for j in range(8,14) if j!=i+8]
        coeff,_ = build(rows)
        differences.append(dict(swaps=changes,digest=digest((*cols,*coeff))))
    result["primary_removals"] = differences
    return result


def train(root,cuts):
    (prior,blocks),access = measured(lambda:open_data(root,False))
    wide,read = measured(lambda:{i:input_text(root,i) for i in range(8,16)})
    (bank,pair,order),first = measured(lambda:screen(blocks,wide))
    previous = learn(pair,"main")
    nets,models = {},{}
    clocks = dict(raw=access,text=read,screen=first,solve={},legacy={},calibrate={})
    for w in WIDTHS:
        (nets[w],times,err),total = measured(lambda:fit(blocks,wide,w,order))
        cols,weights = nets[w]
        models[w] = dict(digest=digest((*cols,*weights)),error=err)
        clocks["solve"][w] = dict(total=total,**times)
        print("width",w,file=sys.stderr,flush=True)
    bases,rules = {},{}
    for seed in SEEDS:
        b,clock = measured(lambda:bp(prior,seed))
        bases[seed] = b
        clocks["legacy"][seed] = clock
        clocks["calibrate"][seed] = {}
        cut = {}
        for mode in MODES:
            cut[mode],clocks["calibrate"][seed][mode] = measured(
                lambda:calibrate(b,mode,nets,blocks,wide,previous,cuts))
        rules[seed] = dict(cuts=cut,base=digest(b))
    remove,clocks["removal"] = measured(lambda:deletes(blocks,wide,bank,order))
    record = dict(models=models,rules=rules,rebuild=remove)
    return record,clocks,nets,bases,previous


def evaluate(base,mode,nets,blocks,wide,previous,t):
    entries,clocks = [],[]
    for i in range(16,20):
        data,mask = blocks[i]
        x,y,o = data
        spec,prep = measured(lambda:setup(mode,nets,wide[i],previous))
        net,proj,extra = spec
        def observed():
            p,s = history(y,o)
            return predict(base,mode,net,x,p,steps(o),s,t,proj,previous,extra)[0]
        ref,c1 = measured(observed)
        (pred,_),c2 = measured(lambda:roll(base,mode,spec,x,o,t,previous))
        a,b,d = compare(data,ref,pred)
        entries.append((a[mask],b[mask],d[mask]))
        clocks.append([prep,c1,c2])
    return aggregate(entries),clocks


def test(root,cuts):
    pin,_,nets,bases,previous = train(root,cuts)
    need(json.loads(json.dumps(pin))==json.loads((HERE/"selection_lock.json").read_bytes()))
    _,blocks = open_data(root,True)
    wide,read = measured(lambda:{i:input_text(root,i) for i in range(16,20)})
    ref = json.loads((HERE/"entry_score.json").read_bytes())
    docs,times = {},dict(read=read)
    for seed in SEEDS:
        main,trace = {},{}
        for mode in MODES:
            t = pin["rules"][seed]["cuts"][mode]
            main[mode],trace[mode] = evaluate(bases[seed],mode,nets,blocks,wide,previous,t)
        comp = {k:ref[str(seed)]["scores"][k] for k in ("closed","bp6","bp8")}
        tests = {k:gate(dict(main=v,**comp)) for k,v in main.items()}
        docs[seed] = dict(scores=main,checks=tests,passed=all(tests["main"].values()))
        times[str(seed)] = trace
        print("checked",seed,file=sys.stderr,flush=True)
    for mode in ("direct","argmax"):
        need(all(docs[i]["scores"][mode]==docs[41]["scores"][mode] for i in SEEDS))
    return docs,times


if __name__=="__main__":
    root,public = map(Path,sys.argv[1:3])
    cuts,_ = deps(public)
    with threadpool_limits(limits=1):
        if sys.argv[3]=="fit":
            data,cost,*_ = train(root,cuts)
        else:
            need(sys.argv[3]=="score")
            data,cost = test(root,cuts)
    def output(v):
        return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)
    Path(sys.argv[4]).write_text(output(cost)+"\n")
    print(output(data))
