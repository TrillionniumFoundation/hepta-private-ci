"""Only the opening user turn is visible to the router. The label is learned, never supplied."""
from collections import Counter
from pathlib import Path
import json
import sys
import time
import numpy as np
from scipy.sparse import csr_matrix

from ..data import HERE,stream,require,events,dev_files
from ..suffix import merge,keys

K = 8


def opening(item):
    turn = item["turns"][0]
    require(turn["speaker"]=="USER","no opening user")
    w = events.TOKEN.findall(turn["utterance"].lower())
    return Counter([(word,) for word in w]+list(zip(w,w[1:])))


def questions(repo,split):
    src = dev_files(repo) if split=="dev" else events.data(repo,split)
    counts = []
    roster = {}
    lengths = []
    for filename,sha,data in src:
        roster[filename] = sha
        counts.extend(map(opening,data))
        lengths.append(len(data))
    upstream = HERE.parent/"transfer_domain"/("methods" if split=="dev" else "dialogue")
    name = "frozen.json" if split=="train" else "results.json"
    require(json.loads((upstream/name).read_bytes())["files"]==roster,"source changes")
    return counts,lengths


def dictionary(rows):
    df = Counter(token for row in rows for token in row)
    terms = sorted(t for t,v in df.items() if v>=8)
    return {k:(j,1+np.log((1+len(rows))/(1+df[k]))) for j,k in enumerate(terms)}


def design(rows,vocab):
    a,b,w = [],[],[]
    for i,row in enumerate(rows):
        for token,f in row.items():
            if token in vocab:
                j,idf = vocab[token]
                a.append(i)
                b.append(j)
                w.append(f*idf)
    x = csr_matrix((w,(a,b)),shape=(len(rows),len(vocab)),dtype=float)
    norms = np.sqrt(np.asarray(x.multiply(x).sum(axis=1)))
    return x.multiply(1/np.where(norms==0,1,norms)).tocsr()


def closest(x,centers):
    score = x@centers.T
    return np.argsort(-score,axis=1,kind="stable")


def cluster(x,k=K):
    rng = np.random.default_rng(24122700)
    seeds = [int(rng.integers(x.shape[0]))]
    norms = np.asarray(x.multiply(x).sum(axis=1)).ravel()
    min_d = np.full(len(norms),np.inf)
    while len(seeds)<k:
        j = seeds[-1]
        d = norms+norms[j]-2*(x@x[j].toarray()[0])
        min_d = np.minimum(min_d,np.maximum(d,0))
        min_d[seeds] = 0
        require(min_d.sum()>0,"insufficient distinct questions")
        seeds.append(int(rng.choice(len(norms),p=min_d/min_d.sum())))
    centers = x[seeds].toarray()
    for _ in range(20):
        selected = closest(x,centers)[:,0]
        summed = x.T@np.eye(k)[selected]
        den = np.linalg.norm(summed,axis=0)
        require((den>0).all(),"empty specialization")
        centers = (summed/den).T
    return centers


def vectors(repo,split,vocab,centers):
    rows,lengths = questions(repo,split)
    x = design(rows,vocab)
    return closest(x,centers),lengths


def train(repo):
    start = time.process_time_ns()
    rows,lengths = questions(repo,"train")
    vocab = dictionary(rows)
    x = design(rows,vocab)
    centers = cluster(x)
    owner = closest(x,centers)[:,0]
    permuted = np.random.default_rng(24122701).permutation(owner)
    size = np.bincount(owner,minlength=K)
    require(np.array_equal(size,np.bincount(permuted)) and size.sum()==16142,"roster")
    prob = size/len(owner)
    fitted = time.process_time_ns()
    pooled,seen = [],set()
    chunks = [[[] for _ in range(K)] for _ in range(2)]
    mass = np.zeros((2,K,K),dtype=int)
    at = 0
    for i,p in stream(repo,"train"):
        suffixes = keys(p)
        seen.update(p.strings)
        n = lengths[i]
        require(n==p.group.max()+1,"group offset")
        group = np.repeat(p.group,p.size)+at
        pooled.append(np.unique(suffixes,return_counts=True))
        for t,which in enumerate((owner,permuted)):
            label = which[group]
            mass[t,i%K] += np.bincount(label,minlength=K)
            for j in np.unique(label):
                chunks[t][j].append(np.unique(suffixes[label==j],return_counts=True))
        at += n
    total = merge(pooled)
    require(at==len(owner) and total[1].sum()==9885096,"lost targets")
    tables = [[merge(group) for group in group_set] for group_set in chunks]
    costs = []
    for t,group_set in enumerate(tables):
        rebuilt = merge(group_set)
        require(all(np.array_equal(a,b) for a,b in zip(total,rebuilt)),"lost counts")
        require(np.array_equal([v.sum() for _,v in group_set],mass[t].sum(axis=0)),"allocations")
        costs.append(dict(targets=mass[t].sum(axis=0).tolist(),sources=(mass[t]>0).sum(axis=0).tolist(),
            transitions=[len(z) for z,n in group_set],sparse_bytes=sum(12+12*len(z) for z,n in group_set)))
    finish = time.process_time_ns()
    result = dict(terms=len(vocab),dialogues=len(owner),sizes=size.tolist(),
        entropy=float(-prob@np.log2(prob)),empty=int((x.getnnz(axis=1)==0).sum()),counts=costs,
        global_transitions=len(total[0]),target_sum=int(total[1].sum()),exact=True)
    return (vocab,centers,tables,total,seen),result,dict(routing=fitted-start,count=finish-fitted)


if __name__=="__main__":
    _,r,c = train(Path(sys.argv[1]))
    print(json.dumps(dict(profile=r,cpu_ns=c),sort_keys=True,indent=2,allow_nan=False))
