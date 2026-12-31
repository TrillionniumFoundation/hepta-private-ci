"""Sequential local experiment. The first draw for each frozen edition is retained."""
from pathlib import Path
import fcntl,os,sqlite3,sys,tempfile
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D)]
from execute import *
if not __debug__:raise RuntimeError('assertions required')

def inputs():
    return {k:sha((D/k).read_bytes()) for k in ('design.py','native.py','choose.hepta','execute.py','experiment.py')}
def log(p,prior,next_id,why):
    # One home per experiment, append-only local revision history, no live cell state.
    with sqlite3.connect(p/'versions.db',isolation_level=None) as con:
        con.execute('PRAGMA synchronous=FULL')
        con.execute('BEGIN IMMEDIATE')
        con.execute('CREATE TABLE IF NOT EXISTS versions(idx INTEGER PRIMARY KEY, parent TEXT, matrix TEXT, reason TEXT UNIQUE)')
        item=con.execute('SELECT matrix FROM versions ORDER BY idx DESC LIMIT 1').fetchone()
        if (item[0] if item else None)!=prior:raise ValueError('stale parent')
        con.execute('INSERT INTO versions(parent,matrix,reason) VALUES(?,?,?)',(prior,next_id,why))
        con.commit()
def current(p):
    with sqlite3.connect(p/'versions.db') as con:
        return con.execute('SELECT matrix FROM versions ORDER BY idx DESC LIMIT 1').fetchone()[0]
def cold(w,p,mode):
    x=measure(w,p,mode)
    assert current(p)==x[0]['matrix']
    return x
def choose(gate,t,baseline,trial,dev):
    same=list(baseline)
    for k in ([0] if t==1 else range(1,8)):
        m=dev['total' if not k else 'role'+str(k-1)]
        same[k]=gate.choose(m['old'],m['new'],0,0,0,baseline[k],trial[k])
    return tuple(same)
def read_seed(p,t,replay):
    which=p/('sample%d'%t)
    if replay is None:
        assert not which.exists()
        seed=os.urandom(32)
    else:
        seed=bytes.fromhex(replay['rounds'][t-1]['seed'])
    assert len(seed)==32
    new(which,seed)
    return which.read_bytes()
def run(w,p,binary,build,replay=None):
    assert not (p/'versions.db').exists()
    assert sha(source())=='69e06af9079693512cd8006ba473194a7ecd22a6bfeba04aeb2aaff6be2d36c2'
    gate=Gate(w,build)
    base=measure(w,p,INIT)[0]
    log(p,None,base['matrix'],'start')
    stack=[base]
    rounds=[]
    for t in range(1,5):
        assert inputs()==start
        mode=stack[-1]['mode']
        parent=cold(w,p,mode)
        wide=[None,(1,)+mode[1:],(mode[0],)+(1,)*7,(mode[0],)+(2,)*7,(mode[0],)+(0,)*7][t]
        trial=measure(w,p,wide)
        dev=develop(t)
        assert len(dev)==490
        x,px=consume(binary,parent,dev)
        y,py=consume(binary,trial,dev)
        d=paired(mode,wide,dev,x,y)
        decision=choose(gate,t,mode,wide,d)
        child=measure(w,p,decision)
        lock=dict(t=t,inputs=start,old=parent[0],trial=trial[0],new=child[0],
                  changes=delta(p,parent[0],child[0]),development=d,
                  development_checks=[px,py],gate=gate.info,precommitted=bounds(t))
        record(p/('freeze%d.json'%t),lock)
        print('freeze',t,mode,decision,sha(encoded(lock)),flush=True,file=sys.stderr)
        if replay is not None:
            assert encoded(lock)==encoded(replay['rounds'][t-1]['freeze'])
        seed=read_seed(p,t,replay)
        cases=draw(seed)
        assert len(cases)==N
        x,px=consume(binary,parent,cases)
        y,py=consume(binary,child,cases)
        a=paired(mode,decision,cases,x,y)
        z=a['total']
        rules=result(t,z)
        ok=gate.choose(z['old'],z['new'],rules['allowance'],z['loss'],rules['cap'],0,1)
        assert bool(ok)==rules['promote']
        info=dict(freeze=lock,seed=seed.hex(),cases=sha(encoded(cases)),checks=[px,py],metrics=a,rules=rules)
        record(p/('test%d.json'%t),info)
        if ok:
            assert child[0]['matrix']!=parent[0]['matrix']
            log(p,parent[0]['matrix'],child[0]['matrix'],'adopt '+sha(encoded(info)))
            stack.append(child[0])
        chosen=cold(w,p,stack[-1]['mode'])
        # Reopen the selected edition in a new native process. This is replay, not another test.
        check,stamp=consume(binary,chosen,cases[:32])
        assert check==(y if ok else x)[:32]
        rounds.append(dict(**info,active=chosen[0],reopened=stamp))
        print('sealed',t,z['new']-z['old'],z['loss'],ok,flush=True,file=sys.stderr)
    assert len(set(k['seed'] for k in rounds))==4
    rewind=[]
    while len(stack)>1:
        cur=stack.pop()
        prev=stack[-1]
        try:log(p,prev['matrix'],prev['matrix'],'obsolete')
        except ValueError:pass
        else:raise AssertionError('stale transition')
        before=delta(p,cur,prev)
        log(p,cur['matrix'],prev['matrix'],'undo '+cur['matrix'])
        back=cold(w,p,prev['mode'])
        assert back[0]==prev
        rewind.append(dict(before=cur['matrix'],restored=prev['matrix'],diff=before))
    assert current(p)==base['matrix']
    with sqlite3.connect(p/'versions.db') as con:
        history=con.execute('SELECT * FROM versions ORDER BY idx').fetchall()
    report=dict(schema='bounded.hia.utility.1',rounds=rounds,rewind=rewind,history=history)
    if replay is not None:assert encoded(report)==encoded(replay)
    record(p/'complete.json',report)
    return report
start=inputs()

def launch(work,p,binary,reference=None):
    with (p/'lease').open('xb') as lease,tempfile.TemporaryDirectory(dir=p) as tmp:
        fcntl.flock(lease.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        return run(work,p,binary,Path(tmp),reference)

if __name__=='__main__':
    w=Path(sys.argv[1]).resolve()
    p=Path(sys.argv[2]).resolve()
    p.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=B.ROOT) as d:
        tree=Path(d)
        init(tree,w/'rust31')
        (tree/'src/main.rs').write_bytes(source())
        B.cargo(tree,'build','--locked','--quiet')
        ref=json.loads((D/'RESULTS.json').read_bytes())
        res=launch(w,p,tree/'target/debug/neuron-consumer',ref)
        print(json.dumps(res,sort_keys=True,indent=1))
