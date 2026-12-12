"""Independent verification of the paired permutation numerator and denominator."""
import independent as r
from pathlib import Path
from math import factorial,lcm
import argparse
import json
import numpy as np

HERE=Path(__file__).resolve().parent


def histogram(M):
    # dp[mask] is the histogram of matching first rows to exactly this set of columns.
    n=len(M)
    dp={0:(0,np.ones(1,np.int64))}
    for i in range(n):
        nxt={}
        for mask in range(1,1<<n):
            if mask.bit_count()!=i+1:
                continue
            terms=[]
            for j in range(n):
                if mask&(1<<j):
                    start,count=dp[mask^(1<<j)]
                    terms.append((start+int(M[i,j]),count))
            lo=min(k for k,_ in terms)
            hi=max(k+len(x) for k,x in terms)
            a=np.zeros(hi-lo,dtype=np.int64)
            for k,x in terms:
                a[k-lo:k-lo+len(x)]+=x
            assert a.sum()==factorial(i+1)
            nxt[mask]=(lo,a)
        dp=nxt
    (lo,freq),=dp.values()
    total=M.sum()
    threshold=abs(n*np.trace(M)-total)
    tail=int(freq[abs(n*(lo+np.arange(len(freq)))-total)>=threshold].sum())
    return dict(total=int(freq.sum()),tail=tail,distinct_totals=int((freq>0).sum()))


def normalized(frames,center):
    if center:
        frames=frames-frames.mean(2,keepdims=True)
    scale=np.sqrt(np.sum(frames**2,axis=(2,3),keepdims=True))
    return frames/np.maximum(1.e-10,scale)


def recompute(data,table,bank):
    support=[min(len(u[0]) for u in x[24:])-19 for x in data]
    base=lcm(*support)
    combined=np.zeros((2,12,12),np.int64)
    cases=[]
    rows=0
    for st,w in zip(data,support):
        n=w+12
        shape=(24,n,8,32)
        feat=[]
        for k in [0,1]:
            allrows=np.stack([r.window(c[k])[:n] for c in st[24:]])
            z=r.features(allrows.reshape(-1,8,32),table)
            feat.append([z[i].reshape(shape) for i in [0,5]])
        for center in [0,1]:
            for rank in [12,32]:
                stats=np.zeros((2,12,12),np.int64)
                for j,arm in enumerate(['Linear','Exact']):
                    sides=[normalized(v[j],center) for v in feat]
                    U,V=[bank[f'{s}_{center}_{arm}'][:,:rank] for s in ['U','V']]
                    W=U@V.T
                    paired=np.zeros((24,24),np.int64)
                    for direction in [0,1]:
                        src,dst=sides[direction],sides[1-direction]
                        for start in range(6,6+w):
                            q=(src[:,start]@(W.T if direction else W)).reshape(24,256)
                            key=dst[:,start+np.array(r.OFFSETS)].reshape(120,256)
                            values=(q@key.T).reshape(24,24,5)
                            assert np.all(np.sum(abs(values-values[:,:,2:3])<=r.TOL,axis=2)==1)
                            win=values.argmax(2)==2
                            paired+=win.T if direction else win
                            rows+=win.size
                    grouped=paired.reshape(12,2,12,2)
                    stats[0]+=(2*j-1)*(grouped[:,0,:,0]+grouped[:,1,:,1])
                    stats[1]+=(2*j-1)*(grouped[:,0,:,1]+grouped[:,1,:,0])
                combined+=stats*(base//w)
                cases.append(int(np.trace(stats[0]-stats[1])))
    return combined,8*4*base,cases,rows


def run(archive,folder,bank_path):
    report=json.loads((HERE/'DONORS.json').read_text())
    assert r.digest(archive)==report['archive']
    assert r.digest(folder/'PAIR.npz')==report['pair']
    weights=dict(np.load(folder/'PAIR.npz',allow_pickle=False))
    control=json.loads((r.ROOT/'av_boundary/RESULT.json').read_text())
    raw,_,_=r.read_archive(archive,control['pins'])
    data,_=r.normalize(raw,dict(mean=weights['mu'],std=weights['sd']))
    table=np.load(bank_path,allow_pickle=False)['table']
    assert r.dbytes(table.tobytes())==report['table']
    (P,Q),den,checks,rows=recompute(data,table,weights)
    out=dict(donors_sha256=r.digest(HERE/'DONORS.json'),direct_ranking_rows=rows,
             dyad_denominator=den,check_sums=checks)
    for k,M in [('interaction',P-Q),('within_emotion',P)]:
        h=histogram(M)
        assert h['total']==report['primary'][k]['total']
        assert h['tail']==report['primary'][k]['tail']
        effect=lambda x:float((len(x)*np.trace(x)-x.sum())/(len(x)*(len(x)-1)*den))
        assert abs(effect(M)-report['primary'][k]['estimate'])<1.e-14
        deletes=[effect(np.delete(np.delete(M,i,axis=0),i,axis=1)) for i in range(12)]
        assert r.peak(np.asarray(deletes)-report['primary'][k]['delete_both'])<1e-14
        out[k]=dict(estimate=effect(M),**h)
    return out


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for k in ['archive','folder','bank','output']:
        ap.add_argument(k,type=Path)
    a=ap.parse_args()
    report=run(a.archive,a.folder,a.bank)
    with a.output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)

