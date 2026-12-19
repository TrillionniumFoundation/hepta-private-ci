"""Exact intersection of the 88-class signed rule subfamily using sorted witnesses."""
from bisect import bisect_left
from collections import Counter
from pathlib import Path
import argparse,hashlib,json,time
from multiprocessing import get_context
from itertools import combinations_with_replacement
import numpy as np
from bitfit import family,pack
from shift import training
from world import Suite

END=76204
WIDTH=17

def stream(x):
    yield from family(x,False)
    for i,r in enumerate(family(x,True)):
        if i%9>=2:yield r

def encode(values):
    bitmask=0
    body=0
    for j,v in sorted(values.items(),reverse=True):
        assert 0<=j<14 and 0<=v<=END
        bitmask|=1<<j
        body=body<<WIDTH|v
    return bitmask.to_bytes(2,'little')+body.to_bytes((WIDTH*len(values)+7)//8,'little')

def decode(raw):
    mask=int.from_bytes(raw[:2],'little')
    body=int.from_bytes(raw[2:],'little')
    r={}
    for j in range(14):
        if mask>>j&1:
            r[j]=body&((1<<WIDTH)-1)
            body>>=WIDTH
    if encode(r)!=raw:raise ValueError('bad packed array')
    return r

def seek(options,query):
    out={}
    for j,lower in query.items():
        idx=bisect_left(options[j],lower)
        out[j]=options[j][idx] if idx<len(options[j]) else END
    return out

def worker(pipe,x,y):
    # A local owner receives a fixed authorized demo partition at setup.
    # Subsequent requests are monotone per coalition; restarting resets cursors.
    wanted=[pack(c) for c in y.T]
    keep={v:[] for v in wanted}
    for i,(mask,_,_) in enumerate(stream(x)):
        if mask in keep:keep[mask].append(i)
    assert i+1==END
    options=[keep[v] for v in wanted]
    try:
        pipe.send_bytes(b'ready')
        while True:
            raw=pipe.recv_bytes()
            if not raw:return
            pipe.send_bytes(encode(seek(options,decode(raw))))
    finally:
        pipe.close()

def merge(peers):
    tab={j:{} for j in peers}
    requests={j:{k:0 for k in range(14)} for j in peers}
    costs=Counter()
    while requests:
        costs['rounds']+=1
        for j,q in requests.items():
            data=encode(q)
            peers[j].send_bytes(data)
            costs.update(request=len(data),packets=1,queries=len(q))
        for j,q in requests.items():
            raw=peers[j].recv_bytes()
            costs.update(response=len(raw),packets=1)
            answer=decode(raw)
            assert q.keys()==answer.keys() and all(q[k]<=v<=END for k,v in answer.items())
            if END in answer.values():return None,costs
            tab[j].update(answer)
        maxima={k:max(t[k] for t in tab.values()) for k in range(14)}
        requests={}
        for j,t in tab.items():
            behind={k:v for k,v in maxima.items() if t[k]<v}
            if behind:requests[j]=behind
        assert costs['rounds']<=END+1
    costs['payload']=costs['request']+costs['response']
    costs['framed']=costs['payload']+4*costs['packets']
    costs['with_digest']=costs['framed']+32*costs['packets']
    return [maxima[k] for k in range(14)],costs

def model(codes,catalog):
    out=np.zeros((22,14),np.int64)
    for k,code in enumerate(codes):
        lits,t=catalog[code]
        out[-1,k]=1-2*t
        for j,v in lits:
            out[j,k]+=2*(2*v-1)
            out[-1,k]+=2*(1-v)
    return out

def test():
    sets=[[i for i in range(5) if mask>>i&1] for mask in range(32)]
    class Memory:
        def __init__(self,idx):self.options=[sets[idx]]*14
        def send_bytes(self,raw):self.data=encode(seek(self.options,decode(raw)))
        def recv_bytes(self):return self.data
    checks=0
    for a,b in combinations_with_replacement(range(32),2):
        v,costs=merge({0:Memory(a),1:Memory(b)})
        inter=set(sets[a])&set(sets[b])
        assert v==([min(inter)]*14 if inter else None)
        checks+=1
    return checks

def main(s):
    x,y,g=training(s,groups=True)
    d=Path(__file__).resolve().parent
    official=json.loads((d/'evidence/consensus.json').read_bytes())
    start=time.perf_counter_ns()
    ctx=get_context('spawn')
    peers={}
    jobs=[]
    for j in range(4):
        conn,w=ctx.Pipe()
        peer=ctx.Process(target=worker,args=(w,x[g%4==j],y[g%4==j]))
        peer.start()
        w.close()
        peers[j]=conn
        jobs.append(peer)
    catalog=[(lits,t) for m,lits,t in stream(np.zeros((1,21),int))]
    assert len(catalog)==END
    for p in peers.values():assert p.recv_bytes()==b'ready'
    startup=time.perf_counter_ns()-start
    results={}
    try:
        for mask in range(1,16):
            active={j:v for j,v in peers.items() if mask>>j&1}
            a=time.perf_counter_ns()
            codes,costs=merge(active)
            elapsed=time.perf_counter_ns()-a
            head=model(codes,catalog)
            sha=hashlib.sha256(head.astype('<i8').tobytes()).hexdigest()
            row=official['panels'][str(mask)]
            assert sha==row['head']
            results[mask]=dict(codes=codes,cost=costs,sha=sha,query_ns=elapsed,
                        raw_bytes=(row['rows']*35+7)//8,table_bytes=3161*len(active))
    finally:
        for p in peers.values():p.send_bytes(b'')
        for job in jobs:
            job.join()
            assert job.exitcode==0
    return dict(count=END,negative_controls=test(),owners=4,setup_ns=startup,panels=results)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('out',type=Path)
    a=p.parse_args()
    z=main(Suite(a.repo))
    print(z['panels'][15])
    a.out.write_text(json.dumps(z,indent=2,sort_keys=True)+'\n')
