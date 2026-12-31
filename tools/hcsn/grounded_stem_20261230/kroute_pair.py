"""Four offline, synthetic requests. One JSON envelope per process. No service or device interface."""
from contextlib import closing
from pathlib import Path
import json,os,re,secrets,sqlite3,sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import kroute_witness as w
k,b,need,wire=w.k,w.b,w.need,w.wire
VERSION='kpair1'
EVENTS=k.fixtures()['events'][:2]
STATES=[[1,0,0,'0','0','0','0']]+[[1,*e['after'][:6]] for e in EVENTS]
STATES.extend([STATES[2],[2,*STATES[2][1:]]])
OPS=[None,*[['event',e['input']] for e in EVENTS],['read',13],['revoke',STATES[3]]]
STATUS=[None,'advance','advance','read','revoked']
VOTES=[None,[0,0],[1,0],[0,0],None]
WRITES=[0,1,2,2,3]

def nonce(x):
    need(type(x) is str and re.fullmatch('[0-9a-f]{32}',x))
    return x

def newtag():
    return secrets.token_hex(16)

def ref(sid,i,previous,tag):
    return [sid,i,previous,tag,STATUS[i],STATES[i],VOTES[i]]

def fence(sid,i,prior):
    return wire([sid,i,prior,STATES[i]])

def initialize(role,sid):
    nonce(sid)
    root=Path(tempfile.mkdtemp(prefix='kroute-pair-')).resolve()
    w.initialize(root/'store',role)
    if role=='data':
        w.initialize(root/'mark','fence')
        with closing(w.connect(root/'mark','fence')) as f:
            f.execute('UPDATE mark SET image=? WHERE id=1',(fence(sid,0,''),))
    with closing(w.connect(root/'store',role)) as db:
        db.executescript("""
          CREATE TABLE kp_meta(id INTEGER PRIMARY KEY CHECK(id=1), sid TEXT NOT NULL,
            cursor INTEGER NOT NULL, pending TEXT NOT NULL, writes INTEGER NOT NULL);
          CREATE TABLE kp_log(i INTEGER PRIMARY KEY,body TEXT NOT NULL);
          CREATE TRIGGER kp_tick AFTER UPDATE ON ks_fence WHEN OLD.seq<>NEW.seq
            BEGIN UPDATE kp_meta SET writes=writes+1; END;
          CREATE TRIGGER kp_rev AFTER UPDATE ON generation WHEN OLD.n<>NEW.n
            BEGIN UPDATE kp_meta SET writes=writes+1; END;
        """)
        db.execute("INSERT INTO kp_meta VALUES(1,?,0,'',0)",(sid,))
    return dict(root=str(root),sid=sid,role=role)

def validate(root,role):
    need(root.is_absolute() and root.resolve()==root and root.parent==Path(tempfile.gettempdir()).resolve()
         and root.name.startswith('kroute-pair-') and root.stat().st_uid==os.getuid()
         and root.stat().st_mode&0o777==0o700)
    for n in (['store','mark'] if role=='data' else ['store']):
        path=root/n
        need(path.is_file() and path.resolve()==path and path.stat().st_nlink==1)

def begin(db,root,role):
    if role=='data':
        db.execute('ATTACH DATABASE ? AS aux',((root/'mark').as_uri()+'?mode=rw',))
        db.execute('PRAGMA aux.synchronous=FULL')
        need(db.execute('PRAGMA aux.journal_mode').fetchone()==('delete',))
        need(db.execute('SELECT name FROM aux.participant').fetchall()==[('fence',)])
    need(db.execute('PRAGMA main.journal_mode').fetchone()==('delete',))
    db.execute('BEGIN IMMEDIATE')

def audit(db,role):
    rows=db.execute('SELECT sid,cursor,pending,writes FROM kp_meta').fetchall()
    need(len(rows)==1)
    sid,n,p,m=rows[0]
    nonce(sid)
    need(type(n) is int and 0<=n<=4 and m==WRITES[n] and w.token(db)==STATES[n])
    if p!='':
        need(role=='data' and n<4)
        nonce(p)
    logs=db.execute('SELECT i,body FROM kp_log ORDER BY i').fetchall()
    need(len(logs)==n)
    tags=['']
    for j,(index,body) in enumerate(logs,1):
        row=json.loads(body)
        need(type(row) is list and len(row)==7)
        t=nonce(row[3])
        need(index==j and t not in tags and body==wire(ref(sid,j,tags[-1],t)))
        tags.append(t)
    if role=='data':
        need(db.execute('SELECT image FROM aux.mark WHERE id=1').fetchall()==[(fence(sid,n,tags[-1]),)])
    return sid,n,p,tags,m

def envelope():
    raw=sys.stdin.buffer.read(2049)
    need(0<len(raw)<=2048)
    if raw.endswith(b'\n'):
        raw=raw[:-1]
    x=json.loads(raw.decode('ascii'))
    need(type(x) is list and wire(x).encode('ascii')==raw)
    return x

def request(sid,i,p,previous):
    return [VERSION,sid,'ask',i,p,previous,OPS[i],STATES[i-1]]

def response(sid,i,p,previous,tag):
    return [VERSION,sid,'done',i,p,previous,tag,STATUS[i],STATES[i],VOTES[i]]

def apply(db,i):
    if i<=2:
        sql=k.transaction(OPS[i][1])
        for j in (1,2,3,4,5):
            r=db.execute(sql[j])
            if j==3:
                need(r.fetchall()==[(STATUS[i],)])
            elif j>3:
                need(r.rowcount==1)
    if i==4:
        b.transition(db,1,w.physical()[2])

def record(db,role,sid,i,previous,tag):
    x=w.token(db)
    need(x==STATES[i])
    vote=db.execute(k.read(x[1],10 if i<3 else 13)).fetchall()
    need(not vote if i==4 else len(vote)==1 and list(vote[0][-2:])==VOTES[i])
    db.execute('INSERT INTO kp_log VALUES(?,?)',(i,wire(ref(sid,i,previous,tag))))
    db.execute("UPDATE kp_meta SET cursor=?,pending=''",(i,))
    if role=='data':
        db.execute('UPDATE aux.mark SET image=? WHERE id=1',(fence(sid,i,tag),))
    audit(db,role)

def once(root,cmd,args):
    role='witness' if cmd in ('commit','show-witness') else 'data'
    validate(root,role)
    with closing(w.connect(root/'store',role)) as db:
        begin(db,root,role)
        sid,n,p,tags,m=audit(db,role)
        fault=''
        if cmd.startswith('show-'):
            need(not args)
            return dict(role=role,sid=sid,cursor=n,writes=m,pending=bool(p),tag=tags[-1],generation=STATES[n][0])
        if cmd=='ask':
            need(args==[str(n+1)] and n<4)
            fresh=newtag()
            db.execute('UPDATE kp_meta SET pending=?',(fresh,))
            out=request(sid,n+1,fresh,tags[-1])
        elif cmd=='commit':
            need(args in ([],['pre'],['post']))
            fault=args[0] if args else ''
            x=envelope()
            need(len(x)==8)
            i,challenge=x[3],nonce(x[4])
            need(type(i) is int and 1<=i<=4 and i in (n,n+1))
            previous=tags[i-1]
            need(wire(x)==wire(request(sid,i,challenge,previous)))
            if i==n:
                # Already committed. Only the transport challenge changes.
                tag=tags[i]
            else:
                apply(db,i)
                tag=newtag()
                record(db,role,sid,i,previous,tag)
            out=response(sid,i,challenge,previous,tag)
        else:
            need(cmd=='take' and len(args) in (2,3) and args[0]==str(n+1) and n<4 and nonce(args[1])==p)
            if len(args)==3:
                fault=args[2]
                need(fault in ('pre','post'))
            x=envelope()
            need(len(x)==10)
            i,tag=n+1,nonce(x[6])
            need(wire(x)==wire(response(sid,i,p,tags[-1],tag)))
            if STATES[n]!=STATES[i]:
                w.install(db,STATES[n],STATES[i])
            record(db,role,sid,i,tags[-1],tag)
            out=['accepted',sid,i,tag,STATUS[i],VOTES[i]]
        w.crash(fault,'pre')
        db.commit()
        w.crash(fault,'post')
        return out

def main(argv):
    if argv==['new-client']:
        return initialize('data',newtag())
    if len(argv)==2 and argv[0]=='new-witness':
        return initialize('witness',argv[1])
    need(len(argv)>=2 and argv[0] in ('ask','commit','take','show-client','show-witness'))
    return once(Path(argv[1]),argv[0],argv[2:])

if __name__=='__main__':
    try:
        result=main(sys.argv[1:])
    except (w.Hold,b.Invalid,ValueError,sqlite3.Error,OSError):
        result=['hold']
    print(wire(result))
