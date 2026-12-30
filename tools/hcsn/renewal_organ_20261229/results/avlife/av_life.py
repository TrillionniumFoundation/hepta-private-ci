"""Transient private PNG callbacks, fully synthetic. Durable dispositions only."""
from pathlib import Path
from contextlib import closing,contextmanager
import os,fcntl,base64,io,json,sqlite3,stat,subprocess,sys,hashlib
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_draft_check as draft
HEAD=ROOT/'target/release/examples/av_life'
EXPLICIT={'arm':'--synthetic-opt-in','show':'--commit-reference','read':'--consume-transient',
          'revoke':'--end-preview-scope'}
def need(v):
    if not v:raise ValueError('unavailable')
def tag(*parts):
    h=hashlib.sha256(b'private-demo/AV-LIFE/1')
    for part in parts:
        b=part if isinstance(part,bytes)else str(part).encode('ascii')
        h.update(len(b).to_bytes(8,'big'));h.update(b)
    return h.digest()
def pin(path,dir_=False):
    s=path.lstat()
    need(s.st_uid==os.getuid() and s.st_mode&0o077==0 and
         (stat.S_ISDIR(s.st_mode)if dir_ else stat.S_ISREG(s.st_mode)and s.st_nlink==1))
    return tag(s.st_dev,s.st_ino)
def container(path,prefix):
    need(path.is_absolute()and path.resolve()==path and path.parent==ROOT and path.name.startswith(prefix))
    return pin(path,True)
def origin(home,source):
    return tag('pinned',container(home,'av-view-'),container(source,'av-local-draft-'),
               pin(source/'owner'),pin(home/'reader'),pin(home/'state.sqlite'))
def connect(home):
    pin(home/'state.sqlite')
    c=sqlite3.connect((home/'state.sqlite').as_uri()+'?mode=rw',uri=True,timeout=4,isolation_level=None)
    c.execute('PRAGMA synchronous=FULL');c.execute('PRAGMA temp_store=MEMORY')
    return c
def setup(home,source):
    container(home,'av-view-');container(source,'av-local-draft-')
    need(not list(home.iterdir()))
    for leaf in ('reader','state.sqlite'):
        with (home/leaf).open('xb'):pass
    with closing(connect(home))as c:
        c.execute('PRAGMA journal_mode=DELETE')
        c.executescript("""
          BEGIN IMMEDIATE;
          CREATE TABLE fixture(scope BLOB PRIMARY KEY);
          CREATE TABLE life(g INTEGER PRIMARY KEY, phase TEXT, plan BLOB, image_hash BLOB,
                            commits INTEGER, damage INTEGER, seal BLOB);
          CREATE TABLE receipt(g INTEGER PRIMARY KEY, ref BLOB);
        """)
        slot=origin(home,source)
        c.execute('INSERT INTO fixture VALUES (?)',(slot,))
        # A lost terminal row must never look like a fresh generation.
        for g in range(1,33):
            record(c,tag('authority',slot,g),g,'none',bytes(32),bytes(32),0)
        c.execute('COMMIT')
def request_scope(c,home,source,g):
    need(type(g)==int and 1<=g<=32)
    slot=origin(home,source)
    need(c.execute('SELECT scope FROM fixture').fetchall()==[(slot,)])
    return tag('authority',slot,g)
def read_state(c,key,g):
    z=c.execute('SELECT phase,plan,image_hash,commits,damage,seal FROM life WHERE g=?',(g,)).fetchone()
    r=c.execute('SELECT ref FROM receipt WHERE g=?',(g,)).fetchone()
    need(z is not None)
    phase,plan,im,commits,damage,seal=z
    need(phase in ('none','armed','ready','closing','closed') and commits in (0,1)and damage in (0,1))
    need(all(type(b)==bytes and len(b)==32 for b in (plan,im,seal)))
    need(seal==tag('state',key,phase,plan,im,commits,damage))
    if phase=='none':need(not r and plan==im==bytes(32)and commits==damage==0)
    if phase in ('armed','ready'):need(commits==int(phase=='ready')and damage==0)
    valid=(r==(tag('proof',key,plan,im),)if phase=='ready'else r is None)
    return phase,plan,im,commits,damage,valid
def record(c,key,g,phase,plan,im,commits,damage=0):
    seal=tag('state',key,phase,plan,im,commits,damage)
    c.execute('INSERT OR REPLACE INTO life VALUES(?,?,?,?,?,?,?)',(g,phase,plan,im,commits,damage,seal))
def pause(which,here):
    if which==here:
        print(json.dumps({'pause':here}),flush=True)
        need(sys.stdin.buffer.readline(4)==b'ok\n')
@contextmanager
def guard(f):
    with f.open('rb')as fd:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
def close_scope(home,source,g,stop):
    # Freeze new callbacks. No waiting for a reader inside SQLite.
    with closing(connect(home))as c:
        c.execute('BEGIN IMMEDIATE')
        key=request_scope(c,home,source,g)
        phase,plan,im,n,bad,ok=read_state(c,key,g)
        if phase=='closed':
            need(ok);c.execute('ROLLBACK');return 'closed_already'
        if phase!='closing' or not ok:
            c.execute('DELETE FROM receipt WHERE g=?',(g,))
            record(c,key,g,'closing',bytes(32),bytes(32),n,int(bad or not ok))
        pause(stop,'pre_freeze');c.execute('COMMIT')
    pause(stop,'post_freeze')
    try:
        with guard(home/'reader'),closing(connect(home))as c:
            c.execute('BEGIN IMMEDIATE')
            need(request_scope(c,home,source,g)==key)
            phase,plan,im,n,bad,ok=read_state(c,key,g)
            need(phase in ('closing','closed')and ok)
            if phase=='closed':return 'closed_already'
            record(c,key,g,'closed',bytes(32),bytes(32),n,bad)
            pause(stop,'pre_close');c.execute('COMMIT');pause(stop,'post_close')
            return 'closed'
    except BlockingIOError:return 'draining'
def head(g,bits,request):
    need(len(bits)==7 and all(type(x)is bool for x in bits))
    req=bytes([g,sum(1<<j for j,v in enumerate(bits)if v)])+request
    proc=subprocess.run([HEAD,'--numeric-synthetic-only'],input=req,capture_output=True,timeout=8)
    need(proc.returncode==0 and not proc.stderr)
    # A numerical score is not an authorization.
    need(json.loads(proc.stdout)['numeric_gate'] is True and all(bits))
def preview(home,source,g,op,q,stop):
    rows=draft.validate(q['rows']);index=q['i']
    need(type(index)==int and 0<=index<120)
    pixels=base64.b64decode(q['png'],validate=True)
    need(50<len(pixels)<500000 and pixels[:8]==b'\x89PNG\r\n\x1a\n')
    im=tag('png',pixels)
    with guard(home/'reader'):
        before=draft.image(source)
        ack=draft.ok(source,rows,g,'verify',state='Draft')
        with guard(source/'owner'),closing(connect(home))as c:
            need(draft.image(source)==before)
            original=(source/f'g{g}.pair').read_bytes()[44:44+243]
            need(original==bytes([215,120,2])+bytes(v for pair in rows for v in pair))
            valid=ack['verified_rows']==120 and ack['verified_fields']==240 and ack['approval'] is True
            need(valid)
            c.execute('BEGIN IMMEDIATE')
            key=request_scope(c,home,source,g)
            material=tag('owner',*(tag(k,v)for k,v in sorted(before.items())))
            plan=tag('request',key,material,index,original)
            phase,claim,want,n,bad,proof=read_state(c,key,g)
            if op=='arm':
                if phase=='armed' and plan==claim and want==im and proof:return 'armed_already'
                need(phase=='none')
                record(c,key,g,'armed',plan,im,0)
                pause(stop,'pre_arm');c.execute('COMMIT');pause(stop,'post_arm')
                return 'armed'
            if op=='show':
                need(proof and phase in ('armed','ready')and plan==claim and want==im)
                if phase=='ready':return 'stable'
                c.execute('INSERT INTO receipt VALUES (?,?)',(g,tag('proof',key,plan,im)))
                record(c,key,g,'ready',plan,im,1)
                pause(stop,'pre_commit');c.execute('COMMIT');pause(stop,'post_commit')
                return 'new'
            need(op=='read')
            head(g,[phase=='ready',proof,claim==plan,want==im,n==1,bad==0,valid],plan)
            c.execute('COMMIT')
            pause(stop,'admitted')
            from PIL import Image
            # A cancellation during the numerical readout must still win.
            c.execute('BEGIN IMMEDIATE')
            need(request_scope(c,home,source,g)==key)
            need(read_state(c,key,g)==('ready',plan,im,1,0,True))
            with Image.open(io.BytesIO(pixels))as pic:
                need(pic.format=='PNG'and 0<pic.width<=2048 and 0<pic.height<=2048)
                pic.load()
                need(len(pic.getbands())in (1,3,4)and pic.getbbox()is not None)
                # Open under the same transaction as the last check. Both
                # file locks now protect the callback through image teardown.
                c.execute('COMMIT')
                pause(stop,'reading')
            need(draft.image(source)==before)
            return 'read'
def dispatch(home,source,g,op,flag,q,stop):
    container(home,'av-view-');container(source,'av-local-draft-')
    need(op in EXPLICIT and flag==EXPLICIT[op] and 1<=g<=32)
    if op=='revoke':
        need(q=={})
        return close_scope(home,source,g,stop)
    return preview(home,source,g,op,q,stop)
if __name__=='__main__':
    os.umask(0o077)
    try:
        _,home,source,g,op,flag,stop=sys.argv
        q=json.loads(sys.stdin.buffer.readline(750000))
        ans=dispatch(Path(home),Path(source),int(g),op,flag,q,stop)
    except BlockingIOError:ans='busy'
    except (ValueError,RuntimeError,sqlite3.Error,TypeError,KeyError,OSError,subprocess.SubprocessError):
        ans='refused'
    print(json.dumps({'result':ans}),flush=True)
