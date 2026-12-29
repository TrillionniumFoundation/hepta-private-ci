"""Read-only verification of an isolated Q61 genesis patch; optional temporary apply & cargo suite."""
from pathlib import Path
import argparse,sys,hashlib,json,subprocess,shutil,os,tempfile
HERE=Path(__file__).resolve().parent
def need(ok,label):
    if not ok:raise ValueError(label)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def treehash(base):
 count=0
 def tree(p):
  nonlocal count
  elements=[]
  for f in p.iterdir():
   if f.is_symlink():b=os.readlink(f).encode(); mode='120000'
   elif f.is_dir():
    elements.append((f.name.encode()+b'/',b'40000 '+f.name.encode()+b'\0'+tree(f)))
    continue
   else:
    need(f.is_file(),f.name)
    b=f.read_bytes()
    mode='100755' if f.stat().st_mode&0o111 else '100644'
   count+=1
   h=hashlib.sha1(b'blob %d\0'%len(b)+b).digest()
   elements.append((f.name.encode(),mode.encode()+b' '+f.name.encode()+b'\0'+h))
  data=b''.join(q for _,q in sorted(elements))
  return hashlib.sha1(b'tree %d\0'%len(data)+data).digest()
 return tree(base).hex(),count
srcid=('1019973e2a70002f959f5b36ee25a21479a66a21',10469)

def verify(base,apply,build):
    for row in (HERE/'SHA256SUMS').read_text().splitlines():
        h,n=row.split('  ')
        need(Path(n).name==n and sha(HERE/n)==h,n)
    table=json.loads((HERE/'FILES.json').read_bytes())
    report=json.loads((HERE/'TESTS.json').read_bytes())
    need(report['source_git_tree']==srcid[0] and report['passed']==355,'baseline')
    need(treehash(base)==srcid,'clean codex-rs tree required')
    for name,row in table.items():
        p=base/'hepta-neuron/src'/name
        need(p.name==name and not p.is_symlink(),'Rust source')
        need(sha(p)==row['before'] if row['before'] else not p.exists(),name)
    if not apply and not build:return
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        copy=d/'codex-rs'
        shutil.copytree(base,copy,symlinks=True)
        args=['git','apply','--whitespace=error',str(HERE/'genesis.patch')]
        subprocess.run(args[:2]+['--check']+args[2:],cwd=d,check=True)
        subprocess.run(args,cwd=d,check=True)
        for name,row in table.items():
            need(sha(copy/'hepta-neuron/src'/name)==row['after'],'edited bytes '+name)
        need(treehash(copy)==(report['tested_tree'],10471),'tested tree')
        if build:
            env={**os.environ,'CARGO_NET_OFFLINE':'true','CARGO_TARGET_DIR':str(d/'target'),
                 'CARGO_INCREMENTAL':'0','CARGO_PROFILE_DEV_DEBUG':'0','CARGO_BUILD_JOBS':'3',
                 'CARGO_PROFILE_DEV_OPT_LEVEL':'0','TMPDIR':str(d)}
            subprocess.run(['cargo','test','--offline','--locked','-p','codex-hepta-neuron',
                           '--lib','--','--test-threads=1'],cwd=copy,env=env,check=True)
        need(treehash(base)==srcid,'original tree after test')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path,help='clean exported codex-rs directory at ececf3c5')
    parser.add_argument('--apply-copy',action='store_true')
    parser.add_argument('--build-copy',action='store_true')
    a=parser.parse_args()
    verify(a.source.resolve(),a.apply_copy,a.build_copy)
    print('verified')
