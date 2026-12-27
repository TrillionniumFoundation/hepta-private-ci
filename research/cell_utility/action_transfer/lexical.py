"""Column support counts and a local transition matrix. No dialog contents in receipts."""
from hashlib import blake2b
from time import perf_counter_ns
import numpy as np
from scipy.sparse import csr_matrix
from .archive import need
from .events import session,identity,STEPS


def ident(term):
    return int.from_bytes(blake2b(term.encode(),digest_size=8).digest(),"little")%16384


def encode(dataset,classes):
    ids = {name:i for i,name in enumerate(classes)}
    ind = [0]
    cols = []
    hashes,shards,labels,lens = [],[],[],[]
    for row in dataset:
        key,seq = session(row)
        if not seq:
            continue
        hashes.append(key)
        shards.append(key[0]%8)
        lens.append(len(seq))
        history = set()
        for words,y in seq:
            active = set()
            for j,v in enumerate(words):
                active.add(ident("u "+v))
                if j:
                    active.add(16384+ident("b "+words[j-1]+" "+v))
                history.add(32768+ident("p "+v))
            cols.extend(sorted(active))
            cols.extend(sorted(history))
            ind.append(len(cols))
            labels.append(ids.get(y,-1))
    return dict(indices=np.array(cols,np.int32),ptr=np.array(ind,np.int64),
                hashes=np.array(hashes,dtype="V32"),shard=np.array(shards),sizes=np.array(lens),
                y=np.array(labels,np.int32))


def layout(data,k,narrow):
    a = data["indices"]
    b = data["ptr"]
    width = (256,256,128) if narrow else (16384,)*3
    if narrow:
        group = a//16384
        a = np.take([0,256,512],group)+a%np.take(width,group)
    x = csr_matrix((np.ones(len(a),dtype=np.int32),a,b),shape=(len(b)-1,sum(width)))
    x.sum_duplicates()
    x.sort_indices()
    x.data.fill(1)
    y = data["y"]
    n = data["sizes"]
    prev = np.roll(y,1)
    j = np.arange(len(y))-np.repeat(np.cumsum(n)-n,n)
    prev[j==0] = k
    prev[prev<0] = k+1
    pos = np.minimum(STEPS-1,j)
    shard = np.repeat(data["shard"],n)
    return x,width,y,prev,pos,shard


def local(z,use,k):
    x,width,y,prev,t,_ = z
    need(y[use].min()>=0,"label outside train")
    rows = x[use]
    cat = np.repeat(y[use],np.diff(rows.indptr))
    count = np.bincount(rows.indices*k+cat,minlength=sum(width)*k)
    trans = np.bincount(((k+2)*t[use]+prev[use])*k+y[use],minlength=STEPS*(k+2)*k)
    return np.concatenate([count,trans])


def compact(stats):
    idx, = np.nonzero(stats)
    n = stats[idx]
    need(len(stats)<2**32 and max(n)<2**32,"uint32")
    # Envelope: total positions in the agreed grid, count of nonzero entries.
    return (np.array([len(stats),len(n)],dtype="<u4").tobytes()
            +np.column_stack([idx,n]).astype("<u4").tobytes())


def restore(packet,expected_size):
    w = np.frombuffer(packet,dtype="<u4")
    need(len(w)>=2 and int(w[0])==expected_size and len(w)==2+2*int(w[1]),"width or length")
    idx,val = w[2::2],w[3::2]
    need(np.all(idx<expected_size) and np.all(idx[1:]>idx[:-1]) and np.all(val>0),"entries")
    a = np.zeros(expected_size,np.int64)
    a[idx] = val
    return a


def fit(stats,width,k):
    count = stats[:sum(width)*k].reshape(-1,k)
    trans = stats[sum(width)*k:].reshape(STEPS,k+2,k)
    steps = trans.sum(axis=1)
    n = steps.sum(axis=0)
    need(np.all(n>0) and np.all((count>=0)&(count<=n)),"class support")
    rate = (count.sum(axis=1,keepdims=True)+.5)/(n.sum()+1)
    prior = (n+.5)/(n.sum()+.5*k)
    stage = (steps+16*prior)/(steps.sum(axis=1,keepdims=True)+16)
    c = (trans+16*stage[:,None,:])/(trans.sum(axis=2,keepdims=True)+16)
    alpha = np.repeat([32.,32.,128.],width)[:,None]
    gain = np.log((count+alpha*rate)/((n+alpha)*rate))
    return gain,np.log(c),np.log(np.broadcast_to(prior,c.shape)),count.sum(axis=1)>0


def collect(z,k):
    start = perf_counter_ns()
    refs = [local(z,z[-1]==p,k) for p in range(8)]
    counts = perf_counter_ns()
    frames = [compact(r) for r in refs]
    recovered = [restore(blob,len(refs[0])) for blob in frames]
    need(all(np.array_equal(a,b) for a,b in zip(refs,recovered,strict=True)),"wire")
    total = sum(recovered)
    wire = perf_counter_ns()
    weights = fit(total,z[1],k)
    got = perf_counter_ns()
    need(np.array_equal(total,sum(refs[::-1])),"reverse")
    need(np.array_equal(total,local(z,np.ones(len(z[-1]),bool),k)),"pooled")
    delete = []
    for p in range(8):
        left = total-recovered[p]
        cold = local(z,z[-1]!=p,k)
        need(np.array_equal(left,cold),"deletion")
        g = fit(left,z[1],k)
        need(identity(*g)==identity(*fit(cold,z[1],k)),"cold")
        delete.append(identity(*g))
    end = perf_counter_ns()
    result = dict(transmission=[len(b) for b in frames],full=len(total)*8*8,
                  trained=identity(*weights),withdraw=delete,cells=len(total))
    return weights,result,[counts-start,wire-counts,got-wire,end-got]
