from pathlib import Path
import hashlib,json,os,subprocess as sp,re,shutil
D=Path(__file__).resolve().parent
R=D.parents[1];W=R/'step101/release';S=W/'source'
T='trillionnium/crates/trnm-pon-node';N=S/T/'src'
import sys,time,zipfile
SELECTOR='store::growth::tests::confirmation::growth_receiver_observes_confirmation_across_retarget_and_reopen'
BASE='8115db44df8d1cec656fb28747a6bb71441ca83b'
PARENT='eb96facb236a5fb3fdd6858ac4656746789ffbfd'
STAGED='462ddedf6eb777970deb30fafd17c36f751a774f'
PATH='trillionnium/crates/trnm-pon-node/src/store/growth/tests/confirmation.rs'
QUAL='config/pon/joint-consensus-qualification-v1.json'
def need(ok,name):
    if not ok:raise ValueError(name)
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(name,b):
    if (D/name).exists():need((D/name).read_bytes()==b,'fixed '+name)
    else:
        with (D/name).open('xb')as f:f.write(b)
def save(name,v):put(name,(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode())
def git(t,b):
 return hashlib.sha1(f"{t} {len(b)}\0".encode()+b).digest()
def tree(d):
 def entry(k):
  v=d[k]
  mode,h=('40000',tree(v)) if isinstance(v,dict) else v
  return mode.encode()+b" "+k+b"\0"+h
 return git('tree',b''.join(entry(k) for k in sorted(d,key=lambda s:s+b'/' if isinstance(d[s],dict) else s)))
def index(root):
 data=sp.check_output(['git','--no-optional-locks','ls-files','--stage','-z'],cwd=root)
 out={}
 for row in data.rstrip(b'\0').split(b'\0'):
  index,name=row.split(b'\t',1); mode,oid,stage=index.split();d=out;pieces=name.split(b'/')
  if stage!=b'0':raise ValueError(name)
  for k in pieces[:-1]:d=d.setdefault(k,{})
  d[pieces[-1]]=(mode.decode(),bytes.fromhex(oid.decode()))
 return out

def sources():
    pf=sp.check_output(['bash','scripts/project-preflight.sh','--dev'],cwd=S)
    need(sha(pf)=='f51ceac1fc2202accfb96597ce1ecf1f1760dabd384bb89da4fbcdb4d41ae750','26 packages')
    ix=index(S)
    need(tree(ix).hex()==STAGED,'staged tree')
    d=ix
    for piece in (T+'/src/store/funding').split('/'):d=d[piece.encode()]
    mode,new=d[b'tests.rs']
    need(new.hex()=='9b6fcea92a1a339ff3c6c28c7672999b819cc664','funding test only')
    d[b'tests.rs']=(mode,bytes.fromhex('b5893ab2524e0d8701c01693be8ce26fe4b0c71d'))
    need(tree(ix).hex()==PARENT,'funding predecessor')
    d[b'tests.rs']=(mode,new)
    def locate(name):
        item=ix
        for p in name.split('/'):item=item[p.encode()]
        body=(S/name).read_bytes();need(git('blob',body)==item[1],name)
        return dict(blob=item[1].hex(),bytes=len(body),sha256=sha(body))
    registry=json.loads((S/QUAL).read_bytes());put('qualification.json',(S/QUAL).read_bytes())
    native={k:locate(k)for k in registry['source_sha256']}
    need(len(native)==23 and {k:v['sha256']for k,v in native.items()}==registry['source_sha256'],'current source')
    clock=locate(PATH)
    need(clock['sha256']=='8a802916b474475f3d3bd168e4da87548898bcad0de8bed0a6ad57c61d97c45a','case source')
    text=(S/PATH).read_text();i=text.index('fn '+SELECTOR.rsplit('::',1)[-1]);j=text.index('fn growth_reward_history_row',i)
    put('selector.rs',text[i:j].encode())
    exe,=[p for p in(W/'artifacts/debug/deps').glob('trnm_pon_node-*')if p.stat().st_mode&0o111]
    need(digest(exe)=='a02498cc006a96eb38095ae3636b1bad3b2f3004b7722859f3accb66eed07fac','native file')
    record,=[r for r in map(json.loads,(W/'execution.jsonl').read_text().splitlines())if r['label']=='normal']
    need(record['exit']==0 and record['sha256']==digest(W/'normal.log')=='cdfa941434078eda75ae54dd0767f5f8418611604c037c6618744118727b5076','cargo receipt')
    need('Running unittests src/lib.rs ('+str(exe)+')'in(W/'normal.log').read_text(),'program linkage')
    selected=sp.check_output([exe,'--list','--exact',SELECTOR],cwd=S/T).decode()
    need(SELECTOR+': test'in selected,'executable selector')
    save('source.json',dict(base=BASE,parent=PARENT,staged=STAGED,preflight=sha(pf),program=digest(exe),cargo_test_log=record['sha256'],
        selector=SELECTOR,source=PATH,case=clock,line=text[:i].count('\n')+1,excerpt=digest(D/'selector.rs'),
        registry=locate(QUAL),registered=native,collector=digest(Path(__file__))))
    return exe
def stamp():
    a=time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    w=time.clock_gettime_ns(time.CLOCK_REALTIME)
    b=time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    return [a,w,b]
def one(exe,tag):
    tmp=D/(tag+'.tmp');tmp.mkdir(mode=0o700)
    cmd=['--exact',SELECTOR,'--nocapture','--test-threads=1']
    p=D/(tag+'.log')
    obs=[]
    with p.open('xb')as f:
        obs.append(stamp())
        x=sp.Popen([exe,*cmd],cwd=S/T,env=dict(os.environ,TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp)),stdout=f,stderr=sp.STDOUT)
        while x.poll() is None:
            obs.append(stamp())
            time.sleep(0.01)
        obs.append(stamp())
    save(tag+'.json',dict(tag=tag,pid=x.pid,parent=os.getpid(),clock_names=['CLOCK_MONOTONIC','CLOCK_REALTIME','CLOCK_MONOTONIC'],
        program=digest(exe),args=cmd,exit=x.returncode,sha256=digest(p),bytes=p.stat().st_size,trace=obs))
    print(tag,x.returncode,len(obs),p.stat().st_size,digest(p),flush=True)
    need(x.returncode==0 and p.read_bytes().count(b'PON_LOCAL_RECEIVER_CLOCK ')==1 and b'test result: ok. 1 passed;' in p.read_bytes(),tag)
    need(b'/home/' not in p.read_bytes(),'projected output')
    return x.pid
if __name__=='__main__':
    os.environ.update(GIT_OPTIONAL_LOCKS='0',PYTHONDONTWRITEBYTECODE='1',GIT_ALLOW_PROTOCOL='file',GIT_NO_LAZY_FETCH='1')
    os.nice(10)
    exe=sources();print('23/23 current registered files, staged',STAGED,flush=True)
    a=one(exe,'first');b=one(exe,'second')
    need(a!=b and exe==sources(),'separate processes')
    for tag,items in [('reference',['source.json','qualification.json','selector.rs']),('first',['first.json','first.log']),('second',['second.json','second.log'])]:
        with zipfile.ZipFile(D/(tag+'.zip'),'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9)as z:
            for file in items:z.write(D/file,file)
        print(tag,(D/(tag+'.zip')).stat().st_size,digest(D/(tag+'.zip')),flush=True)
