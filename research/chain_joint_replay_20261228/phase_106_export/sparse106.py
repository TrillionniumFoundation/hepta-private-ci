from pathlib import Path
import hashlib,json,os,stat,sys,subprocess,re
base=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'r4'
prev=base/'step83/exchange'
out=base/'step97/exchange'
src=out/'src878'
commit='878b8f9bbdd03b642ff9745283126232fa83210e'
tree='e8c27b7b1dc739044b3caece4ee346994e826513'
os.umask(0o077)
os.environ.update(GIT_ALLOW_PROTOCOL='file',GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_NO_REPLACE_OBJECTS='1',GIT_TERMINAL_PROMPT='0',CARGO_NET_OFFLINE='true')
def ok(v,msg):
 if not v: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def write(path,b):
 ok(path.resolve().parent==out,'scope')
 with path.open('xb') as f: f.write(b)
 print(path.name,len(b),sha(b))

import shutil
folder=base/'step106/export'
temp=folder/'src'
def git(*args):
 p=subprocess.run(['git',*args],cwd=temp,capture_output=True)
 ok(p.returncode==0,'own source')
 return p.stdout.strip()
before=shutil.disk_usage(base).free
checks=json.loads((folder/'pf-before.json').read_text())
ok(checks['result']=='PASS' and git('rev-parse','HEAD').decode()==commit and git('rev-parse','HEAD^{tree}').decode()==tree and not git('status','--porcelain=v1'),'private checkout')
ok(temp.resolve()==temp and not (folder/'native').exists() and temp!=src and git('rev-parse','--absolute-git-dir').decode()==str(temp/'.git'),'new isolated checkout')
ok(json.loads((folder/'test-build.stdout').read_bytes().splitlines()[-1])==dict(reason='build-finished',success=True),'completed build')
git('sparse-checkout','set','--no-cone','/*','!/evidence/')
changed=git('ls-files','-t','-z').split(b'\0')
omitted=[s[2:] for s in changed if s.startswith(b'S ')]
ok(omitted and all(p.startswith(b'evidence/') for p in omitted) and git('write-tree').decode()==tree and not git('status','--porcelain=v1'),'only archive files sparse')
after=shutil.disk_usage(base).free
print('sparse-copy',before,after,len(omitted),round(after/2**30,4))
evidence=dict(before=before,after=after,omitted=len(omitted),tree=tree,omitted_list_sha256=sha(b'\0'.join(omitted)),target_started=False,original_untouched=True)
(folder/'sparse.json').open('xb').write((json.dumps(evidence,sort_keys=True,indent=2)+'\n').encode())
print('initial',sha((folder/'test-build.stdout').read_bytes()),sha((folder/'test-build.stderr').read_bytes()))