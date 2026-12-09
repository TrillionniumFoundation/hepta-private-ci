import collections
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import time

ROOT=Path(__file__).resolve().parent
REPO=ROOT.parent/'objects.git'
REVISION='494689d10dde0883f9140b9ed6c42f1c97833fac'
SALT=b'hepta-preregistered-paid-credit-v1'
GIT=['/usr/bin/git','--git-dir',str(REPO)]
ENV={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'}

def write(path, value):
    data=(json.dumps(value,sort_keys=True,separators=(',',':'))+'\n').encode()
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return hashlib.sha256(data).hexdigest()

def observe(row):
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    started=time.monotonic_ns()
    process=subprocess.Popen(GIT+['diff','--no-ext-diff','--no-renames','--name-status','-z',row['parent'],row['commit'],'--','codex-rs'],env=ENV,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    raw,err=process.communicate()
    if process.returncode or err:raise RuntimeError((process.returncode,err[:300]))
    elapsed=time.monotonic_ns()-started
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    fields=raw.split(b'\0')[:-1]
    if len(fields)%2:raise ValueError('diff records')
    matching=[]
    for status, name in zip(fields[::2],fields[1::2]):
        parts=name.split(b'/')
        if status in (b'A',b'M') and len(parts)>3 and parts[0]==b'codex-rs' and parts[2]==b'src' and name.endswith(b'.rs') and b'test' not in name:
            matching.append((name,parts[1]))
    if any(c.startswith(b'hepta-') for _,c in matching):matching=[]
    return matching,dict(sha256=hashlib.sha256(raw).hexdigest(),pid=process.pid,wall_ns=elapsed,cpu_ns=round(1e9*((after.ru_utime-before.ru_utime)+(after.ru_stime-before.ru_stime))))

def target(row):
    names,run=observe(row)
    if row['path'].encode() not in {n for n,c in names}:raise ValueError('missing anchor')
    return int(any(c.decode()!=row['crate'] for n,c in names)),run

def main():
    refs=subprocess.check_output(GIT+['rev-list','--first-parent','--parents','--skip=1000','--max-count=2000',REVISION],env=ENV).decode().splitlines()
    if len(refs)!=2000:raise ValueError('requested 2000 first-parent commits unavailable: '+str(len(refs)))
    owner=[];stats=collections.Counter();ex=set();begin=time.monotonic_ns()
    for line in reversed(refs):
        ids=line.split()
        if len(ids)<2:raise ValueError('missing first parent')
        commit,first=ids[:2];row={'commit':commit,'parent':first}
        names,timing=observe(row)
        for k in ('wall_ns','cpu_ns'):stats[k]+=timing[k]
        ex.add(timing['pid'])
        if not names:continue
        name,crate=min(names,key=lambda pair:(hashlib.sha256(SALT+b'\0'+commit.encode()+b'\0'+pair[0]).digest(),pair[0]))
        owner.append({**row,'path':name.decode(),'crate':crate.decode(),'y':int(any(c!=crate for _,c in names)),'source_sha':timing['sha256']})
    n=len(owner);tr=n//2;valid=n//5;stop=tr+valid+(n-tr-valid)//8*8
    if tr<1 or valid<1 or stop-tr-valid<8:raise ValueError('insufficient enrollment '+str(n))
    (ROOT/'owner').mkdir();(ROOT/'public').mkdir()
    h=write(ROOT/'owner'/'ALL.json',owner)
    pub=[{'index':i,'crate':r['crate']} for i,r in enumerate(owner)]
    write(ROOT/'public'/'ROWS.json',pub);write(ROOT/'public'/'TRAIN-CAL.json',[r['y'] for r in owner[:tr+valid]])
    summary=dict(n=n,train=tr,calibration=valid,confirmation=stop-tr-valid,excluded_tail=n-stop,owner_sha=h,ancestry_count=len(refs),distinct_git_pids=len(ex),time_ns=time.monotonic_ns()-begin,inspection_cost=dict(stats),sealed_confirmation_counts_undisclosed=True)
    write(ROOT/'ENROLLMENT.json',summary);print(json.dumps(summary),flush=True)

if __name__=='__main__':main()
