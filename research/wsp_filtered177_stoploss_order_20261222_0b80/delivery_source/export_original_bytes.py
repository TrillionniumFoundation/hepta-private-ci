"""Bounded byte-only archive of original inputs and completed outputs; no science imports."""
import hashlib, io, json, os, resource, signal, stat, sys, time, zipfile
from pathlib import Path
ROOT=Path('/home/qian-qi/wsp0b80-filter177-stoploss-order-v1')
START=time.monotonic(); READ=0; RECORDS=[]; CACHE={}

def need(ok, reason):
    if not ok: raise ValueError(reason)

def alarm(*_): raise TimeoutError('byte archive wall')

def sha(b): return hashlib.sha256(b).hexdigest()

def read(path,pin):
    global READ
    path=str(path)
    if path in CACHE:
        body=CACHE[path];need(len(body)==pin['bytes'] and sha(body)==pin['sha256'],'cache identity');return body
    need(0<pin['bytes']<=1<<20 and READ+pin['bytes']<=12<<20,'read precharge')
    READ+=pin['bytes'];fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and
            a.st_uid==os.geteuid() and not a.st_mode&0o022 and a.st_size==pin['bytes'],'regular input')
        body=f.read(pin['bytes']);b=os.fstat(f.fileno())
    keys=('st_dev','st_ino','st_size','st_mode','st_nlink','st_uid','st_mtime_ns','st_ctime_ns')
    need(all(getattr(a,k)==getattr(b,k) for k in keys) and
         len(body)==pin['bytes'] and sha(body)==pin['sha256'],'full stable bytes')
    CACHE[path]=body;return body

def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

resource.setrlimit(resource.RLIMIT_CPU,(10,12));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20));signal.signal(signal.SIGALRM,alarm);signal.alarm(15)
praw=read(ROOT/'PROTOCOL_FROZEN.json',dict(bytes=5439,sha256='fb874405adab4e3c073bdcaa0ea20e8df9a114165488adb3aea728f702cfe659'))
p=json.loads(praw);fixed_raw=read(ROOT/'FIXED_INPUTS.json',p['fixed_inputs']);fixed=json.loads(fixed_raw)
manifest_pin=dict(bytes=26953,sha256='443d4fb74d423188e2bd8fef5d187ac4b9980c39b62038128eaf2cfa991b8651')
terminal_pin=dict(bytes=691,sha256='ddca85222e96a545c6322c7877c6ee82eee956a1449d97b97aeb140dbd3c8cc7')
outputs=json.loads(read(ROOT/'actual_once/OUTPUT_MANIFEST.json',manifest_pin))
need(len(outputs)==181 and all(x['complete'] is True for x in outputs),'exact complete output axis')
members=[('PROTOCOL_FROZEN.json',ROOT/'PROTOCOL_FROZEN.json',dict(bytes=len(praw),sha256=sha(praw))),
         ('FIXED_INPUTS.json',ROOT/'FIXED_INPUTS.json',p['fixed_inputs'])]
members += [('source/'+n,ROOT/n,pin) for n,pin in p['sources'].items()]
members += [('metadata/'+key+'.json',ref['path'],ref) for key,ref in fixed['metadata'].items()]
members += [('inputs/'+Path(x['ref']['path']).name,x['ref']['path'],x['ref']) for x in fixed['cases']]
members += [('actual_once/'+x['name'],ROOT/'actual_once'/x['name'],x) for x in outputs]
members += [('actual_once/OUTPUT_MANIFEST.json',ROOT/'actual_once/OUTPUT_MANIFEST.json',manifest_pin),
            ('actual_once/TERMINAL.json',ROOT/'actual_once/TERMINAL.json',terminal_pin)]
need(len(members)==376 and len({x[0] for x in members})==376,'unique complete archive axis')
buffer=io.BytesIO()
with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
    for name,path,pin in members:
        need(not Path(name).is_absolute() and '..' not in Path(name).parts,'archive path')
        body=read(path,pin);archive.writestr(name,body)
        RECORDS.append(dict(name=name,bytes=len(body),sha256=sha(body)))
    raw=(json.dumps(dict(files=RECORDS,source_bytes_read=READ,model_DP_PMF_fit=0),sort_keys=True)+'\n').encode()
    need(len(raw)<=1<<20,'member manifest cap');archive.writestr('MEMBER_MANIFEST.json',raw)
body=buffer.getvalue();need(len(body)<=16<<20 and READ==8474601,'exact transport extent')
os.umask(0o077);out=ROOT/'delivery_once';out.mkdir(mode=0o700,exist_ok=False);sync(ROOT)
path=out/'Hepta_Filtered_177_All_Threshold_StopLoss_20261222_0b80.private.zip'
fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
with os.fdopen(fd,'wb') as f: need(f.write(body)==len(body),'complete ZIP write');f.flush();os.fsync(f.fileno())
sync(out);sync(ROOT)
print(json.dumps(dict(path=str(path),bytes=len(body),sha256=sha(body),members=377,input_bytes=READ,
    CPU=time.process_time(),wall=time.monotonic()-START,model_DP_PMF_fit=0),sort_keys=True),flush=True)
need(time.process_time()<10 and time.monotonic()-START<15,'transport terminal resource')
