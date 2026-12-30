"""Application-owned offline consumer of a previously approved Rust draft.
Three private tables, one transaction for publication. No device operations.
Review and reject decisions have no staged or visible bodies in this database.
"""
from pathlib import Path
import sys,json,sqlite3,time,struct,hashlib,subprocess,selectors
from contextlib import closing
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_draft_check as draft
import av_media_check as owner
def need(x):
    if not x:raise ValueError('transaction')
def connect(db):
    need(not db.is_symlink() and db.parent.resolve().parent==ROOT and db.parent.name.startswith('av-visibility-'))
    c=sqlite3.connect(db,timeout=8,isolation_level=None)
    c.execute('PRAGMA synchronous=FULL')
    return c
def bootstrap(db):
    need(not db.exists())
    with closing(connect(db))as c:
        c.execute('PRAGMA journal_mode=DELETE')
        c.executescript('''
           CREATE TABLE receipts(g INTEGER PRIMARY KEY, phase TEXT, digest BLOB, n INTEGER, commits INTEGER);
           CREATE TABLE pending(g INTEGER, i INTEGER, category INTEGER, quantity INTEGER, movie BLOB,
                                PRIMARY KEY(g,i));
           CREATE TABLE visible(g INTEGER, i INTEGER, category INTEGER, quantity INTEGER, movie BLOB,
                                PRIMARY KEY(g,i));
        ''')
def identity(lease,entries):
    need(lease.active)
    h=hashlib.sha256(b'HCSN-offline-private-projection-v1')
    h.update(struct.pack('>II',lease.g,len(entries)))
    for key,val in sorted(lease.expected.items()):
        h.update(key.encode());h.update(val)
    prev=-1
    for i,c,n,movie in entries:
        need(type(i)==int and prev<i<120 and lease.rows[i]==(c,n))
        need(type(movie)==bytes and 3000<len(movie)<500000 and movie[4:8]==b'ftyp')
        h.update(struct.pack('>HBBI',i,c,n,len(movie)));h.update(movie)
        prev=i
    return h.digest()
def prepare(db,lease,rows):
    # Caller is the trusted in-process judge. No caller-supplied row input is
    # accepted by the replayer. Staged bytes are readable only by this fixture.
    d=identity(lease,rows)
    with closing(connect(db))as c:
        c.execute('BEGIN IMMEDIATE')
        c.execute('INSERT INTO receipts VALUES (?,?,?,?,0)',(lease.g,'prepared',d,len(rows)))
        c.executemany('INSERT INTO pending VALUES (?,?,?,?,?)',[(lease.g,*r)for r in rows])
        c.execute('COMMIT')
def snapshots(db,g):
    with closing(connect(db))as c:
        c.execute('BEGIN')
        phase,n,commits=c.execute('SELECT phase,n,commits FROM receipts WHERE g=?',(g,)).fetchone()
        p=c.execute('SELECT COUNT(*) FROM pending WHERE g=?',(g,)).fetchone()[0]
        v=c.execute('SELECT COUNT(*) FROM visible WHERE g=?',(g,)).fetchone()[0]
        c.execute('COMMIT')
    return [phase,n,commits,p,v]
def barrier(name):
    print(json.dumps({'barrier':name}),flush=True);time.sleep(90)
    raise RuntimeError('expected supervisor termination')
def apply(db,path,rows,g,mode):
    # Verify with a new Rust process and re-acquire the original owner lock on
    # every invocation. Never interpret a local receipt alone as live permission.
    lease=owner.Approved(path,rows,g,owner.ALLOW)
    try:
        with lease.hold(),closing(connect(db))as c:
            c.execute('BEGIN IMMEDIATE')
            rec=c.execute('SELECT phase,digest,n,commits FROM receipts WHERE g=?',(g,)).fetchone()
            need(rec is not None)
            phase,d,n,commits=rec
            if phase=='revoked':
                c.execute('ROLLBACK')
                return {'result':'retired'}
            need(phase in ('prepared','shown')and commits==int(phase=='shown'))
            buf=[]
            for table in ('pending','visible'):
                buf.append(c.execute('SELECT i,category,quantity,movie FROM '+table+' WHERE g=? ORDER BY i',(g,)).fetchall())
            need(len(buf[commits])==n and not buf[1-commits] and identity(lease,buf[commits])==d)
            if mode in ('retire','stop_retire'):
                c.execute('DELETE FROM visible WHERE g=?',(g,))
                c.execute('DELETE FROM pending WHERE g=?',(g,))
                c.execute("UPDATE receipts SET phase='revoked' WHERE g=?",(g,))
                c.execute('COMMIT')
                if mode=='stop_retire':barrier(mode)
                return {'result':'retired'}
            need(mode in ('resume','stop_before','stop_after'))
            if phase=='shown':
                c.execute('ROLLBACK')
                return {'result':'unchanged','count':n}
            c.execute('INSERT INTO visible SELECT * FROM pending WHERE g=?',(g,))
            c.execute('DELETE FROM pending WHERE g=?',(g,))
            c.execute("UPDATE receipts SET phase='shown',commits=1 WHERE g=?",(g,))
            if mode=='stop_before':barrier(mode)
            c.execute('COMMIT')
            if mode=='stop_after':barrier(mode)
            return {'result':'new','count':n}
    finally:lease.drop()
def invoke(db,path,rows,g,mode):
    # No row appears in argv, console output or the aggregate report.
    p=subprocess.Popen([sys.executable,'-B','-I',str(Path(__file__).resolve()),str(db),str(path),str(g),mode],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        p.stdin.write(json.dumps(rows,separators=(',',':')).encode());p.stdin.close();p.stdin=None
        with selectors.DefaultSelector()as sel:
            sel.register(p.stdout,selectors.EVENT_READ);need(sel.select(60))
            raw=p.stdout.readline()
        need(bool(raw))
        msg=json.loads(raw)
        if mode.startswith('stop_'):
            need(msg=={'barrier':mode})
            draft.denied(path,rows,g,'withdraw',draft.WITHDRAW,'writer_busy')
            p.kill()
            p.communicate(timeout=6)
            need(p.returncode==-9)
            return 'killed'
        _,err=p.communicate(timeout=6)
        need(p.returncode==0 and not err)
        return msg['result']
    finally:
        if p.poll()is None:p.kill();p.communicate(timeout=6)
def exercise(db,lease,rows,entries):
    path=lease.path;g=lease.g;n=len(entries)
    with lease.hold():prepare(db,lease,entries)
    run=lambda m:invoke(db,path,rows,g,m)
    before=['prepared',n,0,n,0];after=['shown',n,1,0,n];gone=['revoked',n,1,0,0]
    need(snapshots(db,g)==before)
    need(invoke(db,path,draft.changed(rows),g,'resume')=='refused')
    need(run('stop_before')=='killed' and snapshots(db,g)==before)
    need(run('stop_after')=='killed' and snapshots(db,g)==after)
    need(run('resume')=='unchanged' and snapshots(db,g)==after)
    need(run('resume')=='unchanged' and snapshots(db,g)==after)
    need(run('stop_retire')=='killed' and snapshots(db,g)==gone)
    need(run('resume')=='retired' and snapshots(db,g)==gone)
    return dict(prepared=n,visible_after_precommit_kill=0,visible_after_postcommit_kill=n,
       visible_after_retry=n,commits=1,replays_unchanged=2,killed=3,visible_after_retire=0,
       bad_binding_blocked=True,denied_after_retire=True)
if __name__=='__main__':
    try:
        db,path,g,mode=sys.argv[1:]
        rows=draft.validate(json.loads(sys.stdin.buffer.read(4096)))
        msg=apply(Path(db),Path(path),rows,int(g),mode)
    except (ValueError,RuntimeError,sqlite3.Error,OSError):
        msg={'result':'refused'}
    print(json.dumps(msg))
