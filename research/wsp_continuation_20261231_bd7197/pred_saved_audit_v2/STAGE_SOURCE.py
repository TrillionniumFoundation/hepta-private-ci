"""Create-only audit source staging. Standard-library metadata only."""
import sys,time
STARTED=time.monotonic()
sys.dont_write_bytecode=True
import ast,hashlib,json,os,resource,signal,stat
from pathlib import Path
ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/wsp-pred-v4-saved-audit-bd719729-v2')
EXPECTED_FREEZE='b31a190c7d66dccbdee4a0a78153f4455eb065250676e211164505f61e58bef2'
resource.setrlimit(resource.RLIMIT_CPU,(15,16))
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,)*2)
resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024**2,)*2)
DEADLINE=STARTED+20
def need(x,m):
    if not x:raise ValueError(m)
def alarm(*_):raise TimeoutError('STAGING_20_SECONDS')
signal.signal(signal.SIGALRM,alarm)
signal.setitimer(signal.ITIMER_REAL,max(.001,DEADLINE-time.monotonic()))
def wire(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def sync(d):
    fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def create(p,b):
    with p.open('xb') as f:
        os.fchmod(f.fileno(),0o600);f.write(b);f.flush();os.fsync(f.fileno())
    sync(p.parent)
try:
    raw=sys.stdin.buffer.read(1048577);need(len(raw)<=1048576,'ONE_MIB_STDIN')
    x=json.loads(raw)
    need(x['schema']=='hepta.pred-v4-saved-audit-source-staging.v2' and x['source_freeze_sha256']==EXPECTED_FREEZE,'PAYLOAD_IDENTITY')
    need(len(x['files'])==11,'ELEVEN_SOURCE_FILES')
    files={};parsed=0
    for d in x['files']:
        name=d['path'];need(type(name)is str and Path(name).name==name and name not in ('','.','..') and name not in files,'SAFE_UNIQUE_BASENAME')
        b=d['content'].encode();need(len(b)==d['bytes'] and sha(b)==d['sha256'],'SOURCE_EXACT_PAYLOAD')
        if name.endswith('.py'):ast.parse(b,filename=name);parsed+=1
        files[name]=b
    need(parsed==4 and sha(files['SOURCE_FREEZE.json'])==EXPECTED_FREEZE,'FOUR_AST_AND_FREEZE')
    f=json.loads(files['SOURCE_FREEZE.json'])
    expected={d['path']:{k:d[k] for k in ('bytes','sha256')} for d in f['files']}
    need(len(expected)==10 and set(files)==set(expected)|{'SOURCE_FREEZE.json'},'FROZEN_SOURCE_CLOSURE')
    for name,d in expected.items():need({'bytes':len(files[name]),'sha256':sha(files[name])}==d,'FROZEN_IDENTITY')
    need(sys.implementation.name=='cpython' and sys.version_info[:3]==(3,12,3),'QUALIFIED_METADATA_INTERPRETER')
    need(ROOT.is_absolute() and ROOT.resolve()==ROOT and not ROOT.exists(),'NEW_STAGING_NAMESPACE')
    ROOT.mkdir(mode=0o700);sync(ROOT.parent)
    source=ROOT/'source';source.mkdir(mode=0o700);sync(ROOT)
    for name,b in files.items():
        need(time.monotonic()<DEADLINE,'STAGING_ABSOLUTE_DEADLINE');create(source/name,b)
    receipts={}
    for name,b in files.items():
        p=source/name;need(p.is_file() and not p.is_symlink(),'REGULAR_STAGED_SOURCE')
        actual=p.read_bytes();need(actual==b,'EXACT_READBACK')
        receipts[name]={'bytes':len(actual),'sha256':sha(actual)}
    need(time.monotonic()<DEADLINE,'STAGING_PRE_RECEIPT')
    r={'schema':'hepta.pred-v4-saved-audit-source-staging-receipt.v2','status':'completed','source_root':str(source),
       'source_freeze_sha256':EXPECTED_FREEZE,'source_files':receipts,'python_sources_AST_parsed':parsed,
       'auditor_imports':0,'audit_executions':0,'original_case_file_reads':0,'target_calls':0,
       'elapsed_before_receipt_fsync_seconds':time.monotonic()-STARTED}
    b=wire(r);create(ROOT/'STAGING_RECEIPT.json',b);sync(ROOT)
    need(time.monotonic()<DEADLINE,'STAGING_POST_FSYNC')
    signal.setitimer(signal.ITIMER_REAL,0)
    print(wire({'completed':True,'receipt':{'path':str(ROOT/'STAGING_RECEIPT.json'),'bytes':len(b),'sha256':sha(b)},'target_calls':0}).decode(),end='',flush=True)
except BaseException:
    signal.setitimer(signal.ITIMER_REAL,0)
    raise
