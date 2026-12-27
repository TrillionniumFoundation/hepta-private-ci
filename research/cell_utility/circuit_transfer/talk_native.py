"""Exact rescaling from signed integer word counts to the fixed eight-lane HIA input."""
import numpy as np
from scipy import sparse

import native_head as native
from talk_data import need
from talk_cover import SUBSET,OPTIONS

LANES = 8
SIZE = 2056
BITS = (8,12,16,20,24)


def stage_features(z):
    x = z.tocsr(copy=True)
    need(x.shape[1]==SIZE and 0<x.shape[0]<=4096 and x.has_canonical_format)
    need(np.array_equal(x.data,x.data.astype(np.int64)) and (abs(x.data)<=3).all())
    need(np.all(x[:,-1].toarray()==1) and np.all(x.data!=0))
    data = x.data.astype(np.int64)*(native.Q//4)
    index = x.indices.copy()
    bias = index==SIZE-1
    index[bias] = native.DIM-1
    data[bias] = native.Q
    out = sparse.csr_matrix((data,index,x.indptr.copy()),shape=(x.shape[0],native.DIM))
    need(out.has_canonical_format)
    return out


def stage_weights(q):
    need(q.ndim==2 and q.shape[0]==SIZE and 1<=q.shape[1]<=157)
    need(q.dtype==np.int64 and np.all((q>=-2*native.Q)&(q<=2*native.Q)))
    out = np.zeros((native.DIM,((q.shape[1]+LANES-1)//LANES)*LANES),dtype=np.int64)
    out[:SIZE-1,:q.shape[1]] = q[:-1]*4
    out[-1,:q.shape[1]] = q[-1]
    return [(out[:,i:i+LANES]+8*native.Q).astype("<u4").tobytes()
            for i in range(0,out.shape[1],LANES)]


def score(kernel,z,q):
    chunks = stage_weights(q)
    byte_count = calls = 0
    rows = []
    for start in range(0,z.shape[0],2350):
        x = stage_features(z[start:start+2350])
        frames = native.frames(x,LANES,chunks)
        need(all(len(f)<=native.MAX_FRAME for f in frames))
        block = native.execute(kernel,frames,x.shape[0],LANES)
        need(not np.any(block[:,q.shape[1]:]))
        rows.append(block[:,:q.shape[1]])
        byte_count += sum(map(len,frames))+block.nbytes
        calls += len(frames)
    return np.vstack(rows),[calls,byte_count]


def cover(active):
    return SUBSET[np.ix_(active,OPTIONS[4])].astype(np.int64)


def select(values,active,table):
    membership = values@table
    return (active[values.argmax(axis=1)],OPTIONS[4][membership.argmax(axis=1)])


def separation(table):
    overlap = table.T@table
    sizes = np.diag(overlap)
    return sizes[:,None]+sizes[None,:]-2*overlap


def certify(s,gap,l1,expected):
    # The winner's and rival's common summands cancel exactly.
    winner = s.argmax(axis=1)
    rows = np.arange(len(s))
    margin = 2*(s[rows,winner,None]-s)
    limits = l1[:,None]*gap[winner]
    ok = margin>limits
    ok[rows,winner] = True
    assured = ok.all(axis=1)
    different = winner!=expected
    return dict(different=int(different.sum()),accepted=int(assured.sum()),
                conflicts=int((different&assured).sum()))
