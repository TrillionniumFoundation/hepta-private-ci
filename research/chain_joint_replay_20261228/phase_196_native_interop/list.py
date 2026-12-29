import sys
w=base/'step155/fixed154'

a=base/'step149-originals/restore'
s=w/'source'
review=base/'review-step11'
tmp=w/'tmp'
o=base/'isolated-ossl-02/trnm-pq-provider-3.5.9.11dTBdq5/install'
ossl=o/'bin/openssl'
h='025d702440db4b11d6a1b482bd50a43a8bc4cf018fc907b9d149f3aa64a2e58a'
assert pin(ossl.read_bytes())==h
os.environ.update(OPENSSL_DIR=str(o),OPENSSL_STATIC='1',TRNM_PQ_OPENSSL=str(ossl),TRNM_PQ_OPENSSL_SHA256=h,TRNM_PQ_OPENSSL_VERSION='3.5.9',OPENSSL_CONF='/dev/null',OPENSSL_MODULES=str(o/'lib/ossl-modules'))
print('provider',run(str(ossl),'version'),flush=True)
def room():
 free=shutil.disk_usage(base).free
 print('space',free,time.strftime('%FT%TZ',time.gmtime()),flush=True)
 assert free>22*2**30
room()
os.environ.update(PATH=str(Path.home()/'.cargo/bin')+':'+os.environ['PATH'],PYTHONDONTWRITEBYTECODE='1',RUSTUP_OFFLINE='1',CARGO_HOME=str(Path.home()/'.cargo'),CARGO_TARGET_DIR=str(w/'artifacts'),CARGO_NET_OFFLINE='true',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='file',GIT_OPTIONAL_LOCKS='0',CARGO_TERM_COLOR='never',CARGO_INCREMENTAL='0',CARGO_PROFILE_DEV_DEBUG='0',CARGO_PROFILE_TEST_DEBUG='0',CARGO_BUILD_JOBS='1',TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp))
def git(*args):return run('git',*args,cwd=s).strip()
def check():
 tree=git('write-tree','--missing-ok')
 present=missing=0
 for line in run('git','ls-files','-s','-z',cwd=s).split('\0')[:-1]:
  idx,name=line.split('\t',1)
  mode,h,slot=idx.split()
  p=s/name
  assert slot=='0'
  if not p.exists() and not p.is_symlink():
   assert name.startswith('evidence/'),name
   missing+=1;continue
  b=os.fsencode(os.readlink(p))if p.is_symlink()else p.read_bytes()
  assert ('120000' if p.is_symlink() else '100755' if p.stat().st_mode&0o111 else '100644')==mode,name
  assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==h,name
  present+=1
 print('tree',tree,present,missing,flush=True)
 assert (present,missing)==(5694,36222)
 return tree
commit='5e401b0dd3417c2e7327b1ddb0ee524d76de1b24';candidate='c4f720be7cbc23de6bd12b678e5031e045597cc2'
import tempfile,re
rec=(w/'verified.json').read_bytes()
assert pin(rec)=='fdab6e1cba12b328b0c6b23c1052047a191c1fbaa6ec96c3083ad2053dec1ccb'
inv=json.loads(rec)
assert inv['elf_count']==389 and inv['commit']==commit and inv['tree']==candidate and inv['provider']==h
assert check()==candidate
assert pin((w/'ledger.jsonl').read_bytes())==inv['ledger']
assert pin((s/'trillionnium/Cargo.lock').read_bytes())=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
vault=w/'verified_programs'
new=w/'conformance196'
new.mkdir(mode=0o700)
def exact(path,item):
 assert path.is_file() and os.access(path,os.X_OK) and not path.is_symlink() and path.stat().st_size==item['bytes']and pin(path.read_bytes())==item['sha256']
cli=w/'artifacts/debug/trnm-pon-node'
exact(cli,inv['cli'])
exact(vault/'trnm-pon-node',inv['cli'])

chosen=sorted([(k,x)for k,x in inv['harness'].items() if x['target'][1]=='test'and ('pq'in x['target'][2] or x['target'][2] in ['pcb1_release_interop','pcr1_custody_interop','ed25519_rfc8032'])])
print('selected',len(chosen),flush=True)
data={}
for k,item in chosen:
 crate,_,name=item['target']
 path=vault/k
 exact(path,item)
 assert name not in data
 entry=dict(exe=k,sha256=item['sha256'],crate=crate)
 for l,opts in [('all',[]),('ignored',['--ignored'])]:
  q=subprocess.run([str(path),'--list','--format','terse',*opts],cwd=s/'trillionnium/crates'/crate,capture_output=True,timeout=75)
  assert q.returncode==0 and not q.stderr
  b=q.stdout
  entry[l]=b.decode()
  print('roster',name,l,len(b.splitlines()),pin(b),flush=True)
 exact(path,item)
 data[name]=entry
raw=json.dumps(data,sort_keys=True).encode()
assert b'/home/'not in raw
with (new/'roster.json').open('xb')as f:f.write(raw)
print('complete',len(raw),pin(raw),len(data),flush=True)
