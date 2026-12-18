"""One-use register for local simulation. Every vote here is a trusted process return."""
from pathlib import Path
from itertools import combinations, product
from collections import namedtuple
Frozen=namedtuple("Frozen","epoch member rows")
from concurrent.futures import ProcessPoolExecutor
import hashlib, sqlite3, tempfile, base64, lzma, json, multiprocessing
D=Path(__file__).resolve().parent
Q=3
MEMBERS=tuple(range(4))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def hash_tuple(*args):
    return sha(json.dumps(args,separators=(',',':')).encode())

def data(tmp):
    ref=json.loads((D.parent/'use/final_results/main_db.json').read_bytes())
    z=base64.b64decode(ref['data'],validate=True)
    assert sha(z)==ref['compressed_sha256']
    raw=lzma.decompress(z)
    assert sha(raw)==ref['sha256'] and len(raw)==ref['size']
    path=tmp/'uses'
    path.write_bytes(raw)
    db=sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)
    assert db.execute('pragma integrity_check').fetchone()==('ok',)
    rows=[]
    for key,claim,body,revision in db.execute('select purpose,claim,body,revision from consumed order by purpose'):
        assert json.loads(body)['purpose']==key and json.loads(body)['revision']==revision
        assert sha(body.encode())==claim
        rows.append((key,hash_tuple('assess-v1',key,claim,revision,'sink-A')))
    db.close()
    assert len(rows)==len(dict(rows))==1280
    return rows

def vote(path,epoch,member,rows,freeze=False,initial=None):
    # Separate persistent database per voter. The harness owns the path mapping.
    db=sqlite3.connect(path,timeout=30,isolation_level=None)
    db.execute('pragma synchronous=full')
    db.execute('begin immediate')
    try:
        if initial is not None:
            db.execute('create table role(epoch integer,member integer,frozen integer)')
            db.execute('insert into role values(?,?,0)',(epoch,member))
            db.execute('create table votes(k text primary key,v text not null)')
            db.executemany('insert into votes values(?,?)',initial)
        e,i,sealed=db.execute('select * from role').fetchone()
        assert (e,i)==(epoch,member)
        if freeze:
            assert not rows
            db.execute('update role set frozen=1')
            result=dict(db.execute('select k,v from votes'))
        elif sealed:result={}
        else:
            result={}
            for k,v in rows:
                if not v:raise ValueError('reserved value')
                db.execute('insert or ignore into votes values(?,?)',(k,v))
                if db.execute('select v from votes where k=?',(k,)).fetchone()==(v,):
                    result[k]=v
        db.commit()
        return Frozen(epoch,member,result) if freeze else (epoch,member,result)
    finally:
        db.close()

def decide(ballots,epoch,rows):
    if any(isinstance(record,Frozen) for record in ballots):raise ValueError('expected ordinary ballots')
    seen={}
    for e,i,m in ballots:
        if e!=epoch or i not in MEMBERS or i in seen:
            raise ValueError('unrecognized committee response')
        seen[i]=m
    return [(k,v) for k,v in rows if v and sum(m.get(k)==v for m in seen.values())>=Q]

def inherit(ballots,epoch):
    if any(not isinstance(record,Frozen) for record in ballots):raise ValueError('expected frozen state')
    voters={i for e,i,_ in ballots if i in MEMBERS and epoch==e}
    if len(voters)<Q or len(voters)!=len(ballots):raise ValueError('need distinct frozen members')
    # Union, not intersection. Even a single prior vote causes quarantine.
    return [(k,'') for k in sorted(set().union(*(m.keys() for _,_,m in ballots)))]

def deliver(path,rows,setup=False):
    db=sqlite3.connect(path,timeout=30,isolation_level=None)
    db.execute('pragma synchronous=full')
    db.execute('begin immediate')
    if setup:db.execute('create table observations(k text primary key,v text not null)')
    try:
        db.executemany('insert or ignore into observations values(?,?)',rows)
        n=db.total_changes
        for k,v in rows:
            if db.execute('select v from observations where k=?',(k,)).fetchone()!=(v,):
                raise ValueError('different disposition')
        db.commit()
        return n
    finally:db.close()

def enumerate_proof():
    count=0
    for n in range(1,9):
        for f in range(n):
            for q in range(1,n+1):
                U=list(map(set,combinations(range(n),q)))
                m=min(len(a&b) for a,b in product(U,repeat=2))
                assert m==max(0,2*q-n)
                assert (m>f)==(2*q>n+f)
                count+=len(U)**2
            assert any(2*q>n+f and q<=n-f for q in range(1,n+1))==(n>=3*f+1)
    # A,B,empty for each honest node. One can issue both.
    profiles={}
    for q in (2,3):
        cases=[sum(t.count(k)+1>=q for k in 'AB') for t in product('AB-',repeat=3)]
        profiles[q]=dict(double=cases.count(2),single=cases.count(1),neither=cases.count(0))
    assert profiles[2]['double']>0==profiles[3]['double']
    # A quorum is already or eventually possible using old votes. One faulty
    # member can omit its own vote in the handoff. Check actual traces of sets.
    minimum=4
    for voters in combinations(MEMBERS,Q):
        for frozen in combinations(MEMBERS,Q):
            for bad in MEMBERS:
                overlap=(set(voters)&set(frozen))-{bad}
                minimum=min(minimum,len(overlap))
    assert minimum==1
    return dict(pairs=count,profiles=profiles,min_honest_overlap=minimum)

def exercise(tmp,pool):
    rows=data(tmp)
    a,b=rows[:640],rows[640:]
    other=[(k,hash_tuple('changed-deployment-or-sink',v)) for k,v in rows]
    def call(e,i,r=(),**kw):
        return pool.submit(vote,tmp/('w%d-%d'%(e,i)),e,i,r,**kw)
    def results(jobs):return [j.result() for j in jobs]
    def panel(e,r,subset=MEMBERS,**kw):
        return results([call(e,i,r,**kw) for i in subset])
    # 640 ordinary decisions, one voter off line. All workers reopen on each operation.
    first=panel(0,a,(0,1,2),initial=[])
    call(0,3,initial=[]).result()
    assert decide(first,0,a)==a
    for invalid in [first[:2]+first[:1],[(1,*first[0][1:])]+first[1:]]:
        try:decide(invalid,0,a)
        except ValueError:pass
        else:raise AssertionError()
    assert decide(panel(0,other[:640]),0,other[:640])==[]
    assert decide(panel(0,a),0,a)==a
    # Even if the last witness lies and a second witness has never seen the record.
    assert not decide(first[:2]+[(0,i,dict(other[:640])) for i in (2,3)],0,other[:640])
    # Deliberately split one extra namespace for the liveness control.
    tie=[('control','A')]
    rival=[('control','B')]
    panel(0,tie,(0,1))
    panel(0,rival,(2,3))
    assert not decide(panel(0,tie),0,tie) and not decide(panel(0,rival),0,rival)
    # Two old ballots before freezing. The last delayed vote can complete a
    # quorum after migration. Never reopen the key in the new committee.
    partial=panel(0,b[:1],(0,1))
    frozen=panel(0,(),(0,1,2),freeze=True)
    assert all(not z for _,_,z in panel(0,b,(0,1,2)))
    try:inherit(first,0)
    except ValueError:pass
    else:raise AssertionError('ordinary votes cannot migrate')
    try:decide(frozen,0,a)
    except ValueError:pass
    else:raise AssertionError('snapshots cannot vote')
    carried=inherit(frozen,0)
    assert len(carried)==642
    assert not decide(panel(1,other,initial=carried,subset=(0,1)),1,other)
    # The two nodes above have voted on untouched keys. Initialize the other
    # nodes, then check the split before a new epoch with identical frozen input.
    panel(1,(),(2,3),initial=carried)
    assert not decide(panel(1,b),1,b)
    assert not decide(panel(1,other),1,other)
    assert not decide(panel(1,a),1,a)
    delayed=call(0,3,b[:1]).result()
    assert decide(partial+[delayed],0,b[:1])==b[:1]
    # Separate run from the old snapshot, with a single proposal per fresh key.
    ready=panel(2,rows,initial=carried)
    assert decide(ready,2,rows)==b[1:]
    assert not decide(panel(2,other),2,other)
    # A separate uncoordinated committee, the negative control.
    assert decide(panel(3,other,initial=[]),3,other)==other
    # Idempotent model observation. No token transfer or external side effect.
    decisions=decide(first,0,a)+decide(partial+[delayed],0,b[:1])+decide(ready,2,rows)
    assert decisions==rows
    path=tmp/'observations'
    assert deliver(path,(),setup=True)==0
    inserted=results([pool.submit(deliver,path,decisions) for _ in MEMBERS])
    assert sorted(inserted)==[0,0,0,1280]
    assert deliver(path,decisions)==0
    try:deliver(path,other)
    except ValueError:pass
    else:raise AssertionError()
    assert deliver(tmp/'uncoordinated',decisions,setup=True)==1280
    return dict(entries=len(rows),ordinary=len(a),frozen_keys=len(carried),late=1,
        resumed=len(b)-1,split_fresh_unresolved=len(b)-1,concurrent_effects=sorted(inserted),
        disjoint_conflicts=len(other),separate_sink_duplicates=len(rows),digest=hash_tuple(rows))

if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    with tempfile.TemporaryDirectory() as temp, ProcessPoolExecutor(4,mp_context=multiprocessing.get_context('spawn')) as pool:
        print(json.dumps(dict(sim=exercise(Path(temp),pool),proof=enumerate_proof()),sort_keys=True,indent=2))
