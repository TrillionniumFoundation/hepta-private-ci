"""A local three-file model. JSON over stdin/stdout, with one independent witness process per RPC."""
from contextlib import closing
from pathlib import Path
import json,os,sqlite3,subprocess,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import kroute_sources_sql as k
b=k.base

class Hold(Exception):
    pass

def need(ok):
    if not ok:
        raise Hold()

def crash(fault,name):
    if fault==name:
        os._exit(75)

def wire(x):
    return json.dumps(x,separators=(',',':'))

def physical():
    raw=(HERE/'kroute_packet.json').read_bytes()
    need(b.sha(raw)==k.fixtures()['source']['packet'])
    return b.parse(raw)

def connect(path,role):
    # Never silently create a replacement ledger on loss.
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=rw',uri=True,isolation_level=None,timeout=10)
    db.execute('PRAGMA synchronous=FULL')
    db.execute('PRAGMA temp_store=MEMORY')
    try:
        need(db.execute('SELECT name FROM participant').fetchall()==[(role,)])
    except Exception:
        db.close()
        raise
    return db

def initialize(path,role):
    # Offline provisioning only. Fails if the path already exists.
    need(role in ('data','fence','witness'))
    path.touch(mode=0o600,exist_ok=False)
    with closing(b.connect(path)) as db:
        db.execute('CREATE TABLE participant(name TEXT NOT NULL)')
        if role=='fence':
            db.execute('CREATE TABLE mark(id INTEGER PRIMARY KEY CHECK(id=1),image TEXT NOT NULL)')
            db.execute('INSERT INTO mark VALUES(1,?)',(wire([1,0,0]+['0']*4),))
        else:
            obj,old,patch,_=physical()
            b.setup(db,obj,old)
            db.execute('BEGIN IMMEDIATE')
            b.transition(db,0,patch)
            db.commit()
            db.executescript(k.INIT)
        db.execute('INSERT INTO participant VALUES(?)',(role,))

def valid(x):
    need(type(x) is list and len(x)==7)
    g,f,t,*codes=x
    need(all(type(v) is int for v in x[:3]) and g in (1,2) and 0<=f<=k.MAX and 0<=t<=k.MAX)
    for code in codes:
        need(type(code) is str and code.isascii() and code.isdigit() and len(code)<=19)
        u=int(code)
        need(str(u)==code and 0<=u<=k.TOP)
        if u:
            tag=(u-1)%k.STEP
            need(not tag or (tag-1)//2<=t)
    return x

def token(db):
    g=db.execute('SELECT n FROM generation').fetchone()[0]
    b.confirm(db,g)
    f,t=db.execute('SELECT seq,tick FROM ks_fence WHERE id=1').fetchone()
    cells=db.execute('SELECT k,p,code FROM ks_cell ORDER BY k,p').fetchall()
    need([r[:2] for r in cells]==[(2,0),(2,1),(3,0),(3,1)])
    return valid([g,f,t]+[str(x[2]) for x in cells])

def before(x,y):
    # A fence counter never decreases, including on terminal revocation.
    need(x[0]<=y[0] and x[1]<=y[1] and x[2]<=y[2])
    if x[1]==y[1]:
        need(x[2:]==y[2:])
    if x[0]==2:
        need(x==y)

def install(db,x,y):
    before(x,y)
    if x[0]!=y[0]:
        b.transition(db,1,physical()[2])
    db.execute('UPDATE ks_fence SET seq=?,tick=?',y[1:3])
    for i,c in enumerate(y[3:]):
        db.execute('UPDATE ks_cell SET code=? WHERE k=? AND p=?',(int(c),2+i//2,i%2))
    need(token(db)==y)

def service(path,request):
    # Only the provisioned, trusted transport may deliver a command.
    expected,action,fault=request
    with closing(connect(path,'witness')) as db:
        db.execute('BEGIN IMMEDIATE')
        x=token(db)
        if action is None:
            return ['seen',x]
        need(valid(expected)==x)
        if x[0]!=1:
            return ['revoked',x]
        if action[0]=='revoke':
            if valid(action[1])!=x:
                return ['stale',x]
            b.transition(db,1,physical()[2])
            status='revoked'
        else:
            need(action[0]=='event')
            sql=k.transaction(action[1])
            try:
                db.execute(sql[1])
            except sqlite3.IntegrityError as e:
                need('CHECK' in str(e).upper())
                return ['reject',x]
            db.execute(sql[2])
            status=db.execute(sql[3]).fetchone()[0]
            need(db.execute(sql[4]).rowcount==1 and db.execute(sql[5]).rowcount==1)
        y=token(db)
        before(x,y)
        crash(fault,'w.pre')
        db.commit()
        crash(fault,'w.post')
        return [status,y]

def child(role,paths,message):
    return subprocess.run([sys.executable,'-IB',str(HERE/'kroute_witness.py'),role,*map(str,paths)],
        input=wire(message),text=True,capture_output=True,timeout=25)

def remote(path,expected=None,action=None,fault=''):
    p=child('witness',[path],[expected,action,fault])
    if p.returncode==75 and fault in ('w.pre','w.post'):
        raise Hold()
    if p.returncode:
        raise RuntimeError(p.stderr[-500:])
    reply=json.loads(p.stdout)
    need(reply!=['hold'])
    status,y=reply
    return status,valid(y)

def client(paths,request):
    data,mark,witness=paths
    action,fault=request
    with closing(connect(data,'data')) as db,closing(connect(mark,'fence')) as f:
        db.execute('BEGIN IMMEDIATE')
        f.execute('BEGIN IMMEDIATE')
        a=token(db)
        m=valid(json.loads(f.execute('SELECT image FROM mark WHERE id=1').fetchone()[0]))
        need(fault!='offline')
        _,x=remote(witness)
        before(a,x)
        before(m,x)
        y=x
        status='read'
        if action[0]!='read':
            need(fault!='link.pre')
            status,y=remote(witness,x,action,fault)
            before(x,y)
            need(fault!='link.post')
        answer=None
        if a!=y:
            install(db,a,y)
        if action[0]=='read':
            if y[0]==2:
                status='revoked'
            else:
                rows=db.execute(k.read(y[1],action[1])).fetchall()
                need(len(rows)==1)
                answer=list(rows[0][-2:])
        crash(fault,'d.pre')
        db.commit()
        crash(fault,'d.post')
        need(f.execute('UPDATE mark SET image=? WHERE id=1',(wire(y),)).rowcount==1)
        crash(fault,'f.pre')
        f.commit()
        crash(fault,'f.post')
        need(fault!='link.final' and remote(witness)[1]==y)
        return [status,y,answer]

if __name__=='__main__':
    role=sys.argv[1]
    paths=list(map(Path,sys.argv[2:]))
    request=json.load(sys.stdin)
    try:
        if role=='witness' and len(paths)==1:
            out=service(paths[0],request)
        elif role=='client' and len(paths)==3:
            out=client(paths,request)
        else:
            raise ValueError('role')
    except (Hold,sqlite3.Error,b.Invalid,subprocess.TimeoutExpired):
        out=['hold']
    print(wire(out))
