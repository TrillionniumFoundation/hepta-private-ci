"""Owner enrolls real software histories and creates separate training and sealed observations."""
from pathlib import Path
import hashlib,json,os,resource,subprocess,time

BASE=Path(__file__).resolve().parent
ROOT=BASE/'git-meta-operator'
GIT=['/usr/bin/git','--git-dir',str(BASE/'objects.git')]
REV='494689d10dde0883f9140b9ed6c42f1c97833fac'
SALT=b'hepta-real-meta-operator-v1'
ENV={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'}

def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def write(path,x):
    data=canonical(x)
    with path.open('xb') as fp:fp.write(data);fp.flush();os.fsync(fp.fileno())
    return digest(data)
def source(status,name):
    p=name.split(b'/')
    return len(p)>3 and p[0]==b'codex-rs' and p[2]==b'src' and b'test' not in name and name.endswith(b'.rs') and status in (b'A',b'M')

def inspect(parent,commit):
    t=time.monotonic_ns();ru=resource.getrusage(resource.RUSAGE_CHILDREN)
    proc=subprocess.Popen(GIT+['diff','--no-renames','--no-ext-diff','--name-status','-z',parent,commit],env=ENV,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    data,err=proc.communicate();after=resource.getrusage(resource.RUSAGE_CHILDREN)
    if err or proc.returncode:raise RuntimeError((commit,proc.returncode,err[:400]))
    fields=data.split(b'\0')[:-1];assert len(fields)%2==0
    changes=list(zip(fields[::2],fields[1::2]))
    eligible=[x for x in changes if source(*x)]
    run=dict(pid=proc.pid,raw=digest(data),wall_ns=time.monotonic_ns()-t,cpu_ns=round(1e9*((after.ru_utime-ru.ru_utime)+(after.ru_stime-ru.ru_stime))))
    if not eligible:return None,run
    _,anchor=min(eligible,key=lambda x:(hashlib.sha256(SALT+b'\0'+commit.encode()+b'\0'+x[1]).digest(),x[1]))
    crate=anchor.split(b'/')[1];rest=[(st,n) for st,n in changes if n!=anchor];names=[n for _,n in rest]
    predicates=[any(source(st,n) and n.split(b'/')[1]!=crate for st,n in rest),
       any(b'test' in n.lower() for n in names),any(n.split(b'/')[-1]==b'Cargo.toml' for n in names),any(n.endswith(b'.md') for n in names),
       any(n.endswith(b'.snap') for n in names),any(n.endswith((b'.json',b'.jsonl')) for n in names),any(n.endswith(b'.sh') for n in names),any(n.endswith(b'.py') for n in names),
       any(n.endswith((b'.ts',b'.tsx')) for n in names),any(st==b'D' for st,n in rest),any(st==b'A' for st,n in rest),any(n.endswith(b'/src/lib.rs') for n in names)]
    return dict(commit=commit,parent=parent,path=anchor.decode(),crate=crate.decode(),labels=[int(x) for x in predicates],source=run['raw']),run

def enroll(label,skip):
    history=subprocess.check_output(GIT+['rev-list','--first-parent','--parents','--skip='+str(skip),'--max-count=2000',REV],env=ENV).decode().splitlines()
    if len(history)!=2000:raise ValueError('historical window incomplete: '+str(len(history)))
    full=[];calls=[];clock=time.monotonic_ns()
    for ln in reversed(history):
        commit,parent,*_=ln.split();row,run=inspect(parent,commit);calls.append(run)
        if row is not None:full.append(row)
    n=len(full);train=2*n//5;valid=3*n//10;stop=train+valid
    if min(train,valid,n-stop)<1:raise ValueError('empty chronological split')
    prefix=range(4) if label=='development' else range(4,12)
    public=[r['crate'] for r in full];labels=[[r['labels'][j] for j in prefix] for r in (full if label=='development' else full[:stop])]
    (ROOT/'owner').mkdir(exist_ok=True);(ROOT/'public').mkdir(exist_ok=True)
    sec=write(ROOT/'owner'/(label+'.json'),full);pub=write(ROOT/'public'/(label+'.json'),dict(crates=public,labels=labels,n=n,train=train,fit=valid))
    calls_sha=write(ROOT/'owner'/(label+'-enroll-calls.json'),calls)
    return dict(enrolled=n,train=train,fit=valid,terminal=n-stop,source_private=sec,source_public=pub,cases=2000,actual_git=len(calls),
        distinct_pids=len({r['pid'] for r in calls}),git_cpu_ns=sum(r['cpu_ns'] for r in calls),git_wall_ns=sum(r['wall_ns'] for r in calls),wall_ns=time.monotonic_ns()-clock,receipts=calls_sha)

if __name__=='__main__':
    ROOT.mkdir(mode=0o700,exist_ok=True);summaries={}
    for label,skip in [('development',5000),('transfer',3000)]:summaries[label]=enroll(label,skip)
    write(ROOT/'ENROLLMENT.json',summaries);print(json.dumps(summaries),flush=True)
