"""Independent tensor audit of the diagnostic threshold class. tau2-derived numeric input only."""
from hashlib import sha256
import json
import numpy as np

DATA = None


def moves(d):
    cases = d["cases"]
    n = len(cases)
    m = d["width"]
    assert n<63 and m<=14
    # Keep only the first threshold in each constant-output segment with its multiplicity.
    moves = []
    for j in range(m):
        limits = sorted({0,18}|{row[0][j]+1 for row in cases})
        options = []
        for t,end in zip(limits,limits[1:]):
            eq = sum((int(v[j]>=t)==(known>>j&1))<<i for i,(v,_,known) in enumerate(cases))
            options.append((t,end-t,eq))
        moves.append((max(eq.bit_count() for _,_,eq in options),j,options))
    return sorted(moves)


def assemble(d):
    # First identify feasible prefixes and remove those with no completion.
    data = moves(d)
    start = sum((count==goal.bit_count())<<i for i,(_,count,goal) in enumerate(d["cases"]))
    mask = (1<<d["nb"])-1
    levels = [{start}]
    for _,j,values in data:
        nxt = set()
        for prior in levels[-1]:
            for _,_,eq in values:
                y = prior&eq
                if (y&mask).bit_count()>=d["floor"] and (y>>d["nb"]).bit_count()>=d["target"]:
                    nxt.add(y)
        levels.append(nxt)
    links = []
    for i in range(len(data)-1,-1,-1):
        _,j,values = data[i]
        allowed = {v:k for k,v in enumerate(sorted(levels[i+1]))}
        keep = set()
        edges = []
        radix = 18**j
        for x in sorted(levels[i]):
            group = [(allowed[x&z],a*radix,count) for a,count,z in values if (x&z) in allowed]
            if group:
                keep.add(x)
                edges.append(group)
        levels[i] = keep
        links.append(edges)
    assert levels[0]=={start}
    # Codes and multiplicities fit signed int64. Every prefix has at least one completion.
    prefix = np.zeros((1,3),dtype=np.int64)
    prefix[0,2] = 1
    for edges in reversed(links):
        flat = np.array([row for group in edges for row in group],dtype=np.int64)
        sizes = np.array([len(group) for group in edges],dtype=np.int64)
        base = np.cumsum(sizes)-sizes
        active = prefix[:,0]
        counts = sizes[active]
        origin = np.repeat(np.arange(len(active)),counts)
        offsets = base[active]-np.cumsum(counts)+counts
        indices = offsets[origin]+np.arange(len(origin))
        result = flat[indices]
        result[:,1] += prefix[origin,1]
        result[:,2] *= prefix[origin,2]
        prefix = result
    return prefix[:,1:].copy()


def scan(d,torch=None):
    packed = assemble(d)
    m = d["width"]
    nb = d["nb"]
    rows = d["cases"]
    votes = np.array([item[0] for item in rows],np.int64)
    goals = np.array([[(item[2]>>k)&1 for k in range(m)] for item in rows],np.int64)
    sizes = np.array([item[1] for item in rows],np.int64)
    bench = np.array(d["bench"],np.int64)
    powers = np.array([18**j for j in range(m)],np.int64)

    def array(x):
        return x if torch is None else torch.as_tensor(x,dtype=torch.int64,device="cuda")

    votes,goals,sizes,bench,powers = map(array,(votes,goals,sizes,bench,powers))
    counters = np.zeros((4,2),dtype=np.int64)
    high = np.full(3,-1,dtype=np.int64)
    signature = sha256()
    for i in range(0,len(packed),16384):
        raw = packed[i:i+16384]
        x = array(raw)
        levels = (x[:,0:1]//powers)%18
        action = votes[None,:,:]>=levels[:,None,:]
        guesses = action.sum(2)
        hits = (action*goals).sum(2)
        total = guesses+sizes
        exact = (total==2*hits)
        score = (20000*hits+10000*(total==0))//(total+(total==0))
        if torch is not None:
            assert score.is_cuda and score.dtype==torch.int64
        b_hits = exact[:,:nb].sum(1)
        c_hits = exact[:,nb:].sum(1)
        ok = (b_hits>=d["floor"])&(c_hits>=d["target"])
        assert bool(ok.all())
        b = score[:,:nb].sum(1)
        c = score[:,nb:].sum(1)
        delta = 16*score[:,nb:,None]-bench
        passed = ok&(b>=d["required"])
        better = passed&(delta.sum(1)>16*100*(len(rows)-nb)).all(1)
        yes = better&((delta>0).sum(1)>(delta<0).sum(1)).all(1)
        for j,z in enumerate((ok,passed,better,yes)):
            counters[j,0] += int(z.sum())
            counters[j,1] += int((z*x[:,1]).sum())
        for j,(z,v) in enumerate(((passed,c),(passed,c_hits),(yes,c))):
            high[j] = max(high[j],int(((v+1)*z).max())-1)
        output = (b*1000001+c)*2+yes
        arr = output if torch is None else output.cpu().numpy()
        signature.update(arr.astype("<i8").tobytes())
    return dict(count=counters.tolist(),peak=high.tolist(),digest=signature.hexdigest(),
                order=sha256(packed.astype("<i8").tobytes()).hexdigest())


if __name__=="__main__":
    import torch
    assert torch.cuda.is_available()
    result = [scan(d,torch) for d in DATA]
    torch.cuda.synchronize()
    with open("cube_gpu.json","x") as f:
        json.dump(dict(results=result,device=torch.cuda.get_device_name(0)),f,sort_keys=True)
