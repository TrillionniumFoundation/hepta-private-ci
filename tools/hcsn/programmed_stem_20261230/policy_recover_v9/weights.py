"""Offline control host. The only durable authority in this test is the isolated caller's generation catalog."""
import os,sys,sqlite3,json,struct,subprocess,tempfile,threading,contextlib
from pathlib import Path
from dataclasses import dataclass
from build_local import D,sha
HEAD=D.parent/'policy_head_v9'
def lock():
    manifest=(HEAD/'MANIFEST.json').read_bytes()
    assert sha(manifest)=='8cb825fca67fc09e52e06e4167c988c390acc91f607d4230bc4293b227d36f8f'
    for name,h in json.loads(manifest).items():assert sha((HEAD/name).read_bytes())==h
lock()
sys.path.insert(0,str(HEAD))
from runtime import Bank,Native,WORDS16
from replay import raw,records
from proof import physical
sys.path.pop(0)
@dataclass(frozen=True)
class Edition:
    generation:int
    raw:bytes
    model:bytes
    words:bytes
    def allowed(self):
        assert len(self.raw)==8192 and len(self.model)==6200 and len(self.words)==256
        return [str(self.generation),sha(self.raw),sha(self.model)]
def compile_head(kernel,bank):
    words=kernel.read(bank)
    physical(bank,words,True)
    params=[]
    for bit in range(7):params.extend((4096 if (j>>bit)&1 else -4096) for j in range(128))
    params.extend([-6*4096]*128)
    bias=[0]*16
    for code in words:
        for i in range(16):
            w=128 if code>>i&1 else -128
            params.append(w)
            bias[i]+=w
    params.extend(bias)
    art=struct.pack('<8s4H2I',b'HMCELL3\0',1,7,128,16,4096,len(params))+struct.pack('<%dh'%len(params),*params)
    return Edition(bank.serial,bank.raw,art,struct.pack('<128H',*words))
def delta(a,b):
    return tuple(x^y for x,y in zip(struct.unpack('<128H',a),struct.unpack('<128H',b),strict=True))
def seed(kernel):
    return compile_head(kernel,Bank(0,1,raw(records()['initial'])))
def target(kernel,name):
    return struct.pack('<128H',*kernel.read(Bank(0,1,raw(records()['reports'][name]['bank']))))
def transition(kernel,expected,aim):
    parent=Bank(0,expected.generation,expected.raw)
    receipt=kernel.apply(parent,parent,WORDS16,delta(expected.words,aim),2048)
    after=compile_head(kernel,receipt.current)
    assert after.words==aim
    return after
def connect(p):
    db=sqlite3.connect(p,timeout=30,isolation_level=None)
    db.execute('PRAGMA synchronous=FULL')
    return db
def create(db,first):
    con=connect(db)
    try:
        con.execute('BEGIN IMMEDIATE')
        con.execute('CREATE TABLE generations (g INTEGER PRIMARY KEY, raw BLOB NOT NULL, model BLOB NOT NULL, words BLOB NOT NULL)')
        con.execute('INSERT INTO generations VALUES(?,?,?,?)',(first.generation,first.raw,first.model,first.words))
        con.commit()
    finally:con.close()
def current(db):
    con=connect(db)
    try:return Edition(*con.execute('SELECT * FROM generations ORDER BY g DESC LIMIT 1').fetchone())
    finally:con.close()
def checked_snapshot(db,kernel,minimum=1):
    # Pin one immutable tuple. HIA must validate all float bits and recompile even after a cold open.
    edition=current(db)
    if not minimum<=edition.generation<(1<<32):raise ValueError('registry below the trusted generation floor')
    if compile_head(kernel,Bank(0,edition.generation,edition.raw))!=edition:raise ValueError('stored model does not match the HIA head')
    return edition
def commit(db,expected,candidate,stop=''):
    con=connect(db)
    try:
        con.execute('BEGIN IMMEDIATE')
        prior=Edition(*con.execute('SELECT * FROM generations ORDER BY g DESC LIMIT 1').fetchone())
        if prior!=expected or prior.generation+1!=candidate.generation:
            con.rollback()
            return False
        con.execute('INSERT INTO generations VALUES(?,?,?,?)',(candidate.generation,candidate.raw,candidate.model,candidate.words))
        if stop=='before':print('before',flush=True);sys.stdin.buffer.read(1)
        con.commit()
        if stop=='after':print('after',flush=True);sys.stdin.buffer.read(1)
        return True
    finally:con.close()
def spawn(binary,cwd,edition,mode='fresh',count=1,fault='none',intent='-',floor=(0,'-'),payload=None):
    # Immutable record bytes, never a mutable pointer to "latest".
    args=[str(binary),mode,*edition.allowed(),str(count),fault,intent,str(floor[0]),floor[1]]
    return args,dict(cwd=cwd),edition.raw+edition.model if payload is None else payload
def worker(*args,reject=None,**options):
    cmd,kw,payload=spawn(*args,**options)
    z=subprocess.run(cmd,**kw,input=payload,capture_output=True,timeout=30)
    if reject is not None:
        if z.returncode==0 or reject.encode() not in z.stderr:raise AssertionError((reject,z.returncode,z.stderr[:500]))
        return True
    if z.returncode:raise RuntimeError(z.stderr[:600])
    v=json.loads(z.stdout)
    e=args[2]
    assert v['weights']==sha(e.model) and v['table']==sha(e.words)
    return v
def interrupted(binary,cwd,e,mode,count,at,stop=True):
    cmd,kw,data=spawn(binary,cwd,e,mode,count,at)
    p=subprocess.Popen(cmd,**kw,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    p.stdin.write(data)
    p.stdin.flush()
    import select
    if not select.select([p.stdout],[],[],20)[0]:
        p.kill();p.wait()
        raise TimeoutError(at)
    line=p.stdout.readline()
    if not line:
        p.wait()
        raise RuntimeError(p.stderr.read()[:600])
    assert json.loads(line)=={'stop':at}
    if stop:
        p.kill()
        assert p.wait(timeout=10)==-9
        return True
    return p
def publish_input(cwd,old,new,stop):
    return [sys.executable,'-B',str(D/'weights.py'),str(cwd),stop],b''.join(struct.pack('<I',e.generation)+e.raw+e.model+e.words for e in (old,new))
if __name__=='__main__':
    db=Path(sys.argv[1]).resolve()
    assert D in db.parents and db.name=='catalog.sqlite'
    def take():
        r=sys.stdin.buffer
        return Edition(struct.unpack('<I',r.read(4))[0],r.read(8192),r.read(6200),r.read(256))
    ok=commit(db,take(),take(),sys.argv[2])
    print('updated' if ok else 'stale')
