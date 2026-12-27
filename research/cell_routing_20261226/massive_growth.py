"""Separate new examples, unacknowledged replicas and fixed-data partition effects."""
from hashlib import sha256
import sys
import numpy as np

from massive_cell import demonstrations,respond
from massive_curvature_fit import encode,decode,restore
from massive_data import ROOT,N,FRONT,dataset
from massive_match import third
from massive_panel import body,digest,require
from massive_prior import external

SIZES = (8,16,32,64,128,256,512,712)
CELLS = (1,2,4,8,16,32,64)
RUNS = range(16)
DIAG = 64*np.eye(64)


def permute(task,seed):
    require(0<=seed<16,"permutation")
    ids = [str(x[1]) for x in task.examples[:N]]
    require(len(set(ids))==N,"distinct sources")
    def key(i):
        return sha256(("scale104/"+str(seed)+"/"+ids[i]).encode("ascii")).digest()
    return np.asarray(sorted(range(N),key=key),dtype=int)


def problem(blocks=None):
    task,bank = dataset()
    demo = demonstrations(task,bank)["center"]
    v = external(task)
    tests = dict(v=v,t=third(task)) if blocks is None else blocks(task)
    query = np.vstack([d.examples for d in tests.values()])
    return task,demo,v.x[:N],2*v.p,tests,query


def moments(x,labels):
    codes = np.rint(31*x).astype(np.int64)
    require(np.max(abs(codes))<=124 and np.all(codes[:,-1]==31) and
            np.array_equal(codes/31,x),"coordinates")
    y = np.eye(60,dtype=np.int64)[labels]
    return codes.T@codes,codes.T@y


def center(a,b,prior,replicas=1):
    g = a/(31*31)
    d = b/31-g@prior
    return prior+np.linalg.solve(DIAG/replicas+g,d)


def predicted(query,prior,weight,labels,owner):
    before = respond(query@prior,owner)
    after = respond(query@weight,owner)
    supported = np.bincount(labels,minlength=60)>0
    result = np.where(supported[before]&supported[after],after,before)
    return after,result


def points(tests,actions):
    start = 0
    out = []
    for d in tests.values():
        stop = start+len(d.y)
        h = (actions[start:stop]==d.y).reshape(-1,10)
        out.extend([int(h[:,:4].sum()),int(h[:,4:].sum())])
        start = stop
    require(start==len(actions),"rows")
    return out


def stream(task,demo,x,prior,tests,query):
    paths = []
    for seed in RUNS:
        order = permute(task,seed)
        trace = []
        for n in SIZES:
            chosen = order[:n]
            ix = np.sort(chosen[demo.supporters[chosen]>0])
            y = demo.actions[ix]
            a,b = moments(x[ix],y) if len(ix) else (np.zeros((64,64)),np.zeros((64,60)))
            weight = center(a,b,prior)
            raw,gated = predicted(query,prior,weight,y,task.owner)
            trace.append([n,len(ix),len(set(y.tolist())),*points(tests,raw),*points(tests,gated)])
        paths.append(trace)
    require(all(path[-1]==paths[0][-1] for path in paths),"same union")
    counts = np.array(paths)
    return dict(paths=paths,totals=counts.sum(axis=0).tolist(),drops=(np.diff(counts[:,:,3:],axis=1)<0)
                .sum(axis=(0,1)).tolist())


def repeat(task,demo,x,prior,tests,query):
    idx,y = demo.admit(15,7)
    z = x[idx]
    a,b = moments(z,y)
    once = center(a,b,prior)
    records = []
    for count in CELLS:
        labels = np.tile(y,count)
        aa,bb = moments(np.tile(z,(count,1)),labels)
        require(np.array_equal(aa,count*a) and np.array_equal(bb,count*b),"replication")
        weighted = center(aa,bb,prior)
        require(np.max(abs(weighted-center(a,b,prior,count)))<=1e-11,"effective ridge")
        raw,gated = predicted(query,prior,weighted,y,task.owner)
        # Repeated physical copies of each id are not new independent rows.
        unique = np.unique(np.tile(idx,count))
        good = center(*moments(x[unique],demo.actions[unique]),prior)
        require(np.array_equal(good,once),"deduplication")
        records.append([count,*points(tests,raw),*points(tests,gated)])
    return records


def partition(task,demo,x,prior,seed,count):
    order = permute(task,seed)
    total_a = np.zeros((64,64),dtype=np.int64)
    total_b = np.zeros((64,60),dtype=np.int64)
    vectors = []
    edits = []
    rounded = []
    admitted = []
    clipped = 0
    for cell in range(count):
        group = order[cell::count]
        members = np.sort(group[demo.supporters[group]>0])
        if not len(members):
            continue
        y = demo.actions[members]
        a,b = moments(x[members],y)
        total_a+=a
        total_b+=b
        admitted.extend(members)
        e = center(a,b,prior)-prior
        q = np.rint(1024*e)
        require(np.isfinite(q).all(),"nonfinite")
        clipped+=int(np.count_nonzero(abs(q)>127))
        q = np.clip(q,-127,127)
        # Only the factor sizes enter this logical simulation.
        stub = dict(peer=cell%4,ref=digest([seed,count,cell]),stamp=digest(members.tolist()))
        g = a/961
        # Existing four-peer packet's local slot repeats in each group of four.
        # Membership and scope stay distinct; no routing authorization is simulated.
        factor = decode(encode(g,stub,8),stub,8)
        edits.append(e)
        rounded.append(q/1024)
        vectors.append(factor)
    idx,y = demo.admit(15,7)
    require(np.array_equal(np.sort(admitted),idx),"partition")
    a,b = moments(x[idx],y)
    require(np.array_equal(a,total_a) and np.array_equal(b,total_b),"merge")
    exact = center(total_a,total_b,prior)
    return len(edits),clipped,y,dict(exact=exact,add=prior+sum(edits),wire=prior+sum(rounded),
                             eight=prior+restore(vectors,rounded))


def partitions(task,demo,x,prior,tests,query):
    result = {}
    exact_out = None
    for count in CELLS:
        rows = []
        for seed in RUNS:
            used,clipped,y,models = partition(task,demo,x,prior,seed,count)
            exact = models["exact"]
            logical = [used,used*3972,used*5100,clipped]
            rules = []
            for name in ("exact","add","wire","eight"):
                w = models[name]
                _,ans = predicted(query,prior,w,y,task.owner)
                if name=="exact":
                    if exact_out is None:
                        exact_out = ans
                    require(np.array_equal(ans,exact_out),"repartition")
                rules.append([int(np.count_nonzero(exact_out!=ans)),*points(tests,ans)])
            rows.append([logical,*rules])
        result[str(count)] = rows
    return result


def analyze(blocks=None):
    data = problem(blocks)
    task,demo,x,p,tests,query = data
    base = points(tests,respond(query@p,task.owner))
    return dict(order=list(tests),inputs=[digest(d.description) for d in tests.values()],
                prior=base,growth=stream(*data),repeat=repeat(*data),cells=partitions(*data))


if __name__=="__main__":
    if len(sys.argv)==1:
        report = analyze()
    else:
        require(sys.argv[1:]==["fourth"],"arguments")
        from massive_guard import fourth
        report = analyze(lambda t:dict(f=fourth(t)))
    sys.stdout.buffer.write(body(report)+b"\n")
