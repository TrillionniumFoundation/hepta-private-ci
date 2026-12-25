"""Transport only: create and byte-read back the approved fifteen small files."""
import base64, hashlib, json, os, resource, signal, stat, sys, time, zlib
from pathlib import Path

ROOT=Path('/home/qian-qi/wsp0b80-filter177-stoploss-order-v1')

def need(ok, message):
    if not ok: raise ValueError(message)

def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def timeout(*_): raise TimeoutError('metadata stage wall')

start=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(3,4))
resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
signal.signal(signal.SIGALRM,timeout);signal.alarm(10)
need(os.geteuid()==1000 and len(sys.argv)==3,'owned stage identity')
encoded=sys.stdin.buffer.read((384<<10)+1)
need(len(encoded)<=384<<10,'transport cap')
compressed=base64.b64decode(encoded,validate=True)
need(len(compressed)<=256<<10 and hashlib.sha256(compressed).hexdigest()==sys.argv[1],
     'compressed identity')
decoder=zlib.decompressobj();raw=decoder.decompress(compressed,(2<<20)+1)
need(len(raw)<=2<<20 and decoder.eof and not decoder.unused_data and
     not decoder.unconsumed_tail and hashlib.sha256(raw).hexdigest()==sys.argv[2],
     'complete bounded payload')
rows=json.loads(raw)['files'];need(len(rows)==15,'exact file axis')
names=set();total=0;decoded=[]
for row in rows:
    name=row['name'];parts=Path(name).parts
    need(not Path(name).is_absolute() and '..' not in parts and len(parts) in (1,2)
         and (len(parts)==1 or parts[0]=='metadata') and name not in names,'relative namespace')
    names.add(name);body=base64.b64decode(row['data'],validate=True)
    need(len(body)==row['bytes']<=1<<20 and hashlib.sha256(body).hexdigest()==row['sha256'],
         'each full input identity')
    total+=len(body);need(total<=1<<20,'aggregate decoded cap');decoded.append((name,body,row))
os.umask(0o077);ROOT.mkdir(mode=0o700,exist_ok=False);sync(ROOT.parent)
(ROOT/'metadata').mkdir(mode=0o700);sync(ROOT)
receipt=[]
for name,body,row in decoded:
    path=ROOT/name;fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as out:
        need(out.write(body)==len(body),'complete write');out.flush();os.fsync(out.fileno())
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as inp:
        a=os.fstat(inp.fileno());readback=inp.read(row['bytes']);b=os.fstat(inp.fileno())
    need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid==1000 and
         (a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==
         (b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns) and readback==body,'full stable readback')
    receipt.append({k:row[k] for k in ('name','bytes','sha256')})
sync(ROOT/'metadata');sync(ROOT);sync(ROOT.parent)
print(json.dumps(dict(stage_complete=True,files=receipt,bytes=total,CPU=time.process_time(),
    wall=time.monotonic()-start,scientific_module_imports=0,model_DP_PMF_fit=0),sort_keys=True),flush=True)
need(time.process_time()<3 and time.monotonic()-start<10,'stage terminal budget')
