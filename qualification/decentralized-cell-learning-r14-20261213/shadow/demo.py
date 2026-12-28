"""Four trusted hosts, two independent readers, delayed terminals and durable restart."""
import os
for env in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[env]='1'
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import csv
from hashlib import sha256
import json
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from anchors import D,BASE
from node import Source,Replica,current,digest,fit,stats


def publish(path,src,op,payload):
    with closing(Source(path,src,create=op=='init')) as node:
        if op=='init':
            for u in payload:
                for role in ('user','provider'):
                    node.decide(u,0,role,True)
        elif op=='retire':
            node.decide(payload,0,'user',False)
        else:
            events,labels=payload
            assert node.observe(events)==len(events)
            assert node.observe(events)==0
            assert node.feedback(labels)==len(labels)
            assert node.feedback(labels)==0
        return node.packet()


def read(path,create,delivery,expected,bits,stop=False):
    with closing(Replica(path,4,create=create)) as node:
        counts=Counter()
        for msg in delivery:
            counts[node.deliver(msg,sha256(msg).digest())]+=1
        try:
            result=node.predict(expected,bits)
        except ValueError as e:
            if stop and str(e)=='stale or wrong frontier':
                return None,counts
            raise
        assert not stop
        return result,counts


def run(path):
    files=[path/('shard%d.db'%p) for p in range(4)]
    db=[path/('read%d.db'%p) for p in range(2)]
    cases=BASE/'wsp/cases.npz'
    assert sha256(cases.read_bytes()).hexdigest()=='118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9'
    f=np.load(cases,allow_pickle=False)
    bits=(f['X'].astype('i8')@(1<<np.arange(61))).tolist()
    y,u,s,*_=f['Z'].T.astype('i8').tolist()
    labels=D/'terminal.csv'
    assert sha256(labels.read_bytes()).hexdigest()=='364219cdeee9d109cc8004354c172f3907094480a5aaab6c07133a8a8fb544e8'
    terminal=[tuple(map(int,r)) for r in csv.reader(labels.open())]
    assert len(terminal)==2624 and all(s[e]==s[b] and u[e]==u[b] for e,b,r,n in terminal)
    assert [b for e,b,r,n in terminal]==[0]+[e+1 for e,b,r,n in terminal[:-1]]
    assert terminal[-1][0]+1==len(y)
    anchors={b:j for j,(e,b,r,n) in enumerate(terminal)}
    rights=[sorted({u[i] for i,a in enumerate(s) if a==p}) for p in range(4)]
    replicas=Counter()
    guesses=[]
    wire=0
    versions=[]
    lagged=[]
    msgs={}
    last=[]
    frontier=[]
    with ProcessPoolExecutor(max_workers=4,mp_context=get_context('spawn')) as writers, \
         ProcessPoolExecutor(max_workers=2,mp_context=get_context('spawn')) as readers:
        def update(op,changes):
            nonlocal msgs,wire,last,frontier
            queue={p:writers.submit(publish,files[p],p,op,body) for p,body in changes.items()}
            fresh={p:w.result() for p,w in queue.items()}
            last=[msgs[p] for p in changes if p in msgs]
            msgs.update(fresh)
            frontier=[sha256(msgs[p]).digest() for p in range(4)]
            wire += sum(map(len,fresh.values()))
            return list(fresh.values())

        def consume(create,new,q):
            # Receiver A sees a repeat and old revision. B sees reversed sources.
            orders=[new+new+last,new[::-1]]
            with current(files) as authoritative:
                assert tuple(frontier)==authoritative
                r=[readers.submit(read,db[i],create,d,authoritative,q) for i,d in enumerate(orders)]
                a,b=[f.result() for f in r]
            assert a[0]==b[0]
            replicas.update(a[1])
            replicas.update(b[1])
            versions.append(a[0][1])
            return a[0]

        new=update('init',dict(enumerate(rights)))
        for j in range(0,len(y),128):
            ids=range(j,min(j+128,len(y)))
            k,h,pred,t=consume(j==0,new,[bits[z] for z in ids])
            assert k==j
            guesses.extend(pred)
            obs=[[] for _ in range(4)]
            lab=[[] for _ in range(4)]
            for z in ids:
                obs[s[z]].append((u[z],0,z,bits[z],y[z],anchors.get(z)))
            for e,b,r,n in lagged:
                lab[s[b]].append((u[b],0,b,r,n))
            lagged=[row for row in terminal if row[0] in ids]
            new=update('batch',{p:(obs[p],lab[p]) for p in range(4) if obs[p] or lab[p]})
        k,h,_,t=consume(False,new,[])
        assert k==len(y) and sum(row[0] for row in t)==len(terminal)-len(lagged)
        lab=[[] for _ in range(4)]
        for e,b,r,n in lagged:
            lab[s[b]].append((u[b],0,b,r,n))
        new=update('batch',{p:([],lab[p]) for p in range(4) if lab[p]})
        _,installed,_,t=consume(False,new,[])
        assert h==installed
        expected=[(sum(1 for e,b,r,n in terminal if s[b]==p),sum(r for e,b,r,n in terminal if s[b]==p),
                   sum(n for e,b,r,n in terminal if s[b]==p)) for p in range(4)]
        assert t==expected
        # Stop the first read until all four revocations have actually arrived.
        kept=[i for i,a in enumerate(u) if a!=u[0]]
        q=[bits[i] for i in kept[:512]]
        before=consume(False,[],q)[2]
        new=update('retire',{p:u[0] for p in range(4)})
        assert len(new)==4
        for i in range(4):
            with current(files) as authoritative:
                answer,c=readers.submit(read,db[0],False,new[:i],authoritative,q,True).result()
            assert answer is None
            replicas.update(c)
        k,after,guess,t2=consume(False,new,q)
        assert k==len(kept)
        kept_terminal=[r for r in terminal if u[r[1]]!=u[0]]
        assert sum(v[0] for v in t2)==len(kept_terminal)
        assert sum(v[1] for v in t2)==sum(r[2] for r in kept_terminal)
        assert sum(v[2] for v in t2)==sum(r[3] for r in kept_terminal)
    # All worker processes are gone. Admit neither old data nor retired grants on restart.
    for i in range(2):
        with current(files) as authoritative:
            assert read(db[i],False,last,authoritative,q)[0]==(k,after,guess,t2)
    for p in range(4):
        with closing(Source(files[p],p)) as local:
            try:
                local.decide(u[0],0,'provider',True)
            except PermissionError:
                continue
            raise AssertionError('rights reopened')
    ref=fit(stats([(bits[i],y[i]) for i in kept[::-1]]))
    assert digest(ref)==after and guesses[:128]==[None]*128
    result=dict(observed=len(y),evaluated=len(y)-128,installed=installed,after_revoke=after,
                correct=sum(a==b for a,b in zip(guesses[128:],y[128:])),
                prequential_sha=sha256(bytes(guesses[128:])).hexdigest(),
                changed_in_512=sum(a!=b for a,b in zip(before,guess)),removed=len(y)-len(kept))
    for name in ['ai395','pocket4']:
        archive=json.loads((BASE/('observer/'+name+'.json')).read_text())
        for key,val in result.items():
            assert archive[key]==val,(key,val,archive[key])
    return dict(result,terminal_rows=len(terminal),terminal_retired=len(terminal)-len(kept_terminal),
                by_source_success_turns=t,after_by_source=t2,reader_delivery=dict(replicas),
                wrong_frontier_rejections=4,first_transmission_bytes=wire,
                snapshots_read_per_replica=len(versions),two_readers_equal=True,reverse_retrain=True,
                reopened_without_old_rights=True,predecessor_fixture_match=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp)),indent=2,sort_keys=True))
