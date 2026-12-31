import os,subprocess,hashlib,json,re,shutil,tempfile,time,pathlib
from pathlib import Path
env=dict(os.environ,GIT_TERMINAL_PROMPT="0",GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,LC_ALL='C')
url="https://github.com/TrillionniumFoundation/hepta-private-ci.git"
def git(*args,stdin=None,timeout=130):
 p=subprocess.run(['git','-c','credential.helper=','-c','gc.auto=0','-c','fetch.writeCommitGraph=false',*args],input=stdin,env=env,cwd=root,capture_output=True,timeout=timeout)
 if p.returncode:
  print("git error",args[0],p.returncode,p.stderr.decode(errors='replace')[-480:],flush=True)
  raise RuntimeError
 return p.stdout
def summary():
 print(git('count-objects','-v').decode(),flush=True)
def disk():return shutil.disk_usage(root).free//1000000000
def digest(raw):return hashlib.sha256(raw).hexdigest()
def present():
 return set(git('cat-file','--batch-all-objects','--batch-check=%(objectname)').decode().splitlines())
def ensure(items,batch=500):
 want=set(items)
 missing=sorted(want-present())
 assert all(re.fullmatch('[0-9a-f]{40}',t) for t in want)
 print('request',len(missing),'of',len(want),flush=True)
 for i in range(0,len(missing),batch):
  assert disk()>15
  chunk=missing[i:i+batch]
  try:
   git('-c','fetch.negotiationAlgorithm=noop','fetch','--quiet','--filter=tree:0','--no-write-fetch-head','--no-tags','--no-recurse-submodules','origin','--stdin',stdin=('\n'.join(chunk)+'\n').encode(),timeout=150)
  except RuntimeError:
   left=sorted(set(chunk)-present())
   print('remaining',len(left),flush=True)
   if left and batch<=1:raise
   if left:ensure(left,max(1,min(batch//4,len(left)//2)))
  print(i+len(chunk),flush=True)
 absent=want-present()
 assert not absent,('still absent',len(absent))
 summary()
import sys,base64
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from index import index,consume
from graph import sweep
from reach import inspect_forest

def reload():
    # Keep only the HCSN-name indicator and commit ID, in original Git ref order.
    raw=base64.b64decode((here/'COMMITS.b64').read_bytes().strip(),validate=True)
    assert len(raw)==6449*21 and digest(raw)=='4070c03ee82aa86669e4d5bcc9c370051e91ebecc1d8f97ba09007219b0abe51'
    versions=[(raw[i],raw[i+1:i+21].hex()) for i in range(0,len(raw),21)]
    assert set(k for k,c in versions)=={0,1}
    commits=sorted({v for k,v in versions})
    need=sorted(set(commits)-present())
    for j in range(0,len(need),300):
        git('-c','fetch.negotiationAlgorithm=noop','fetch','--quiet','--filter=tree:0','--depth=1',
            '--no-write-fetch-head','--no-tags','--no-recurse-submodules','origin','--stdin',
            stdin=('\n'.join(need[j:j+300])+'\n').encode(),timeout=300)
    assert set(commits)<=present()
    tr={k:b.split(b'\n')[0][5:].decode() for k,b in consume(git,commits,'commit')}
    return [(('hcsn-' if f else 'other-')+str(i),c,tr[c]) for i,(f,c) in enumerate(versions)]

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    root=Path(sys.argv[1]).resolve()
    root.mkdir(parents=True,exist_ok=True)
    if not any(root.iterdir()):
        git('init','--bare','--quiet')
        git('remote','add','origin',url)
        git('config','remote.origin.promisor','true')
        git('config','remote.origin.partialclonefilter','tree:0')
    assert git('remote','get-url','origin').decode().strip()==url
    assert git('rev-parse','--is-bare-repository').strip()==b'true'
    heads=reload()
    roots=sorted(set(t for _,_,t in heads))
    ensure(roots)
    assert index(git,root,heads)==json.loads((here/'ROOT.json').read_bytes())
    sweep(git,root,roots,ensure)
    lines=(here.parent/'history_audit/CHILDREN.tsv').read_text().splitlines()
    old={z[3] for z in (line.split('\t') for line in lines) if z[1]=='tree'}
    assert len(old)==725
    output=inspect_forest(git,root,heads,old,ensure)
    assert output==json.loads((here/'FOREST.json').read_bytes())
    print('verified',output['files'])
