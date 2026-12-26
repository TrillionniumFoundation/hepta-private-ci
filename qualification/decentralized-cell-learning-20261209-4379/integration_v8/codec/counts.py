"""Lossless sufficient-statistic factorization for a fixed public vocabulary of states. No raw text in transport."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'teacher'))
from smallio import *
import struct,zlib
from fractions import Fraction
from multiprocessing import get_context
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
RD=HERE.parent/'runtime_tau'
PANEL=(RD/'PANEL.json').read_bytes()
assert sha(PANEL)=='6847722e678e4347848decae71fe636f8e5d13973c4b5a13f8166feacba4346b'
S=json.loads(PANEL)
index={tuple(r['projection']):r['id']for r in S}
assert len(index)==len(S)==168 and list(index)==sorted(index)
assert all(i==r['id']for i,r in enumerate(S))
def code(dm,px):
    b,v,l,s,u,n=px
    return index[dm,b,v,l,min(n,2),min(len(s),5)]
def epoch(dm):
    return hashlib.sha256((sha(PANEL)+dm+json.dumps(roster_cache[dm])+'iid-ep-v1-q30').encode()).digest()
def grouped(d):
    shards={p:{t:defaultdict(list)for t in 'gs'}for p in d.full}
    for i in d.train():
        p,t,k,tr=d.keys[i]
        shards[p][t][(k,tr)].append((code(d.dm,d.rows[i][4]),int(d.y[i])))
    return [[list(g[t].values())for t in 'gs'] for g in shards.values()]
def encode(dm,group):
    raw=bytearray();C=defaultdict(Fraction)
    assert all(group) and len(group)==2
    for episodes in group:
        for items in episodes:
            w=Fraction(50,len(episodes)*len(items))
            for r,a in items:
                C[r,a]+=w
                raw+=struct.pack('<BBd',r,a,float(w))
    assert sum(C.values())==100
    payload=bytearray()
    for (r,a),mass in sorted(C.items()):payload+=struct.pack('<BBq',r,a,round(mass*2**30))
    msg=epoch(dm)+struct.pack('<H',len(C))+zlib.compress(payload,6)
    return (msg,34+len(zlib.compress(raw,6)),len(raw)//10,len(C),os.getpid())
def decode(dm,s):
    if s[:32]!=epoch(dm):raise ValueError('epoch')
    n,=struct.unpack_from('<H',s,32)
    m=len(roster_cache[dm]);data=zlib.decompress(s[34:])
    if len(data)!=10*n or n>len(S)*m:raise ValueError('length')
    C=np.zeros((len(S),m),dtype=np.int64)
    last=(-1,-1)
    for r,a,v in struct.iter_unpack('<BBq',data):
        if not (last<(r,a)and r<len(S) and S[r]['projection'][0]==dm and a<m and 0<v<=100*2**30):raise ValueError('entry')
        C[r,a]=v;last=(r,a)
    if abs(int(C.sum())-100*2**30)*2>n:raise ValueError('mass')
    return C
def cold(dm,group):
    # Independently assign each episode count by exact fraction, no payload order assumption.
    A=Counter()
    for source in group:
        for items in source:
            for key,n in Counter(items).items():
                A[key]+=Fraction(50*n,len(source)*len(items))
    M=np.zeros((168,len(roster_cache[dm])),dtype=np.int64)
    for k,v in A.items():M[k]=round(v*2**30)
    return M
def collect(d,pool=None):
    dm=d.dm
    shards=grouped(d)
    if pool:res=[p.result()for p in [pool.submit(encode,dm,g) for g in shards]]
    else:res=[encode(dm,g)for g in shards]
    assert len(res)*100*2**30<2**63
    owners=np.stack([decode(dm,p[0]) for p in res])
    ref=np.stack([cold(dm,g) for g in shards])
    assert np.array_equal(owners,ref)
    agg=owners.sum(0)
    assert np.array_equal(agg,owners[::-1].sum(0))
    for i in range(len(res)):
        assert np.array_equal(agg-owners[i],np.delete(ref,i,axis=0).sum(0))
    j=d.train()
    counts=np.zeros_like(agg,dtype=float)
    w=episode_weight([d.keys[i]for i in j])
    for q,i in enumerate(j):counts[code(dm,d.rows[i][4]),d.y[i]]+=w[q]
    diff=abs(agg*2.**-30-counts)
    assert diff.max()<=len(res)*2.**-31+1.e-8
    return agg,dict(owner_count=len(res),row_count=sum(t[2] for t in res),messages=len(res),
        compressed_histogram_bytes=sum(len(t[0]) for t in res),compressed_compact_row_bytes=sum(t[1]for t in res),
        nonzero_bins=sum(t[3] for t in res),workers=len(set(v[4]for v in res)),withdrawals=len(res),
        aggregate_sha=sha(agg.astype('<i8').tobytes()),max_abs_diff=float(diff.max()),epoch_sha=epoch(dm).hex())
def run():
    train,_=dataset('dev')
    out={}
    with ProcessPoolExecutor(8,mp_context=get_context('fork')) as pool:
        for dm,d in train.items():
            M,meta=collect(d,pool)
            out[dm]=meta
            print(dm,meta,flush=True)
    (HERE/'counts.json').write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
if __name__=='__main__':run()
