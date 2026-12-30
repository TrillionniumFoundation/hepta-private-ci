"""Alternative crash-only profile. Persisted monotone two-phase ballots, local voters."""
from experiment import *

def rpc(path,keys,round_id,proposal=None):
    # Caller assigns a unique strictly positive ballot to a single proposer.
    # No voter identity or data source is accepted from untrusted input.
    assert round_id>0 and len(keys)==len(set(keys))
    db=sqlite3.connect(path,timeout=30,isolation_level=None)
    try:
        db.execute('pragma synchronous=full')
        db.execute('begin immediate')
        db.execute('create table if not exists log(k text primary key,p integer,r integer,v text)')
        db.executemany('insert or ignore into log values(?,0,0,"")',((k,) for k in keys))
        out={}
        for k in keys:
            p,r,v=db.execute('select p,r,v from log where k=?',(k,)).fetchone()
            assert p>=r
            if round_id<p:continue
            if proposal is None:
                db.execute('update log set p=? where k=?',(round_id,k))
                out[k]=(r,v)
            elif proposal[k] and (r!=round_id or v==proposal[k]):
                db.execute('update log set p=?,r=?,v=? where k=?',(round_id,round_id,proposal[k],k))
                out[k]=(round_id,proposal[k])
        db.commit()
        return out
    finally:db.close()

def choose(replies,preferred):
    assert set(replies)<=set(MEMBERS) and len(replies)>=Q
    result={}
    for k,v in preferred.items():
        votes=[x[k] for x in replies.values() if k in x]
        if len(votes)<Q:raise ValueError('not enough promises')
        highest=max(r for r,_ in votes)
        values={y for r,y in votes if r==highest}
        if len(values)!=1:raise ValueError('inconsistent ballot')
        result[k]=next(iter(values)) if highest else v
    return result

def replay(tmp,pool):
    a=dict(data(tmp))
    b={k:hash_tuple('B',v) for k,v in a.items()}
    keys=list(a)
    for experiment in range(4):
        def send(members,round_id,proposal=None):
            pending={i:pool.submit(rpc,tmp/f'{experiment}voter{i}',keys,round_id,proposal) for i in members}
            return {i:x.result() for i,x in pending.items()}
        def assert_received(results,r,v):
            for ack in results.values():
                assert ack=={k:(r,row) for k,row in v.items()}
        # All prepare at 1, two votes at 1. At 2 any majority has to
        # observe at least one of those two. A legitimate 2+2 split
        # with different accepted values is therefore impossible for q=3.
        first=choose(send(MEMBERS,1),a)
        assert first==a
        assert_received(send((0,1),1,first),1,a)
        live=tuple(i for i in MEMBERS if i!=experiment)
        second=choose(send(live,2),b)
        assert second==a
        assert_received(send(live,2,second),2,a)
        # Delayed, older accepts and another proposer after process restart.
        late=send(MEMBERS,1,first)
        assert sum(bool(v) for v in late.values())<=1
        third=choose(send(MEMBERS,3),b)
        assert third==a
        assert_received(send(MEMBERS,3,third),3,a)
        # Conflicting value under an already accepted ballot is rejected.
        assert not any(send(MEMBERS,3,b).values())
    # New instance. One isolated acceptance does not force a choice.
    def local(members,r,v=None):
        return {i:rpc(tmp/('minority'+str(i)),keys,r,v) for i in members}
    first=choose(local(MEMBERS,1),a)
    assert_received(local((0,),1,first),1,a)
    live=(1,2,3)
    new=choose(local(live,2),b)
    assert new==b
    assert_received(local(live,2,new),2,b)
    assert choose(local(MEMBERS,3),a)==b
    return dict(keys=len(keys),loss_patterns=4,recovered=4*len(keys),minority_superseded=len(keys))

def schedules():
    # Two complete proposers each select three voters for prepare and accept.
    # Enumerate all legal relative voter orderings of each stage as atomic calls.
    # Program order within each proposer is fixed. Memoize state transitions.
    from functools import lru_cache
    quora=list(combinations(MEMBERS,Q))
    paths=0
    for u,v,w,z in product(quora,repeat=4):
        orders=(u+v,w+z)
        @lru_cache(None)
        def explore(db,index,history,values,wins):
            children=0
            for i,r in enumerate((1,2)):
                step=index[i]
                if step>=6:continue
                node=orders[i][step]
                p,old,value=db[node]
                idx=list(index);past=list(history);chosen=list(values);tab=list(db);hit=list(wins)
                if r<p:
                    # send remaining accepts despite rejection to exercise partial writes.
                    if step<3:idx[i]=6
                    else:idx[i]+=1
                else:
                    if step<3:
                        tab[node]=(r,old,value)
                        past[i]=max(past[i],(old,value))
                        if step==2:chosen[i]=past[i][1] or r
                    else:
                        tab[node]=(r,r,chosen[i])
                        hit[i]+=1
                    idx[i]+=1
                children+=explore(tuple(tab),tuple(idx),tuple(past),tuple(chosen),tuple(hit))
            assert wins!=(3,3) or values[0]==values[1]
            return children or 1
        paths+=explore(((0,0,0),)*4,(0,0),((0,0),)*2,(0,0),(0,0))
    return dict(configurations=len(quora)**4,schedules=paths)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    with tempfile.TemporaryDirectory() as temp, ProcessPoolExecutor(4,mp_context=multiprocessing.get_context('spawn')) as pool:
        print(json.dumps(dict(sim=replay(Path(temp),pool),proof=schedules()),sort_keys=True,indent=2))
