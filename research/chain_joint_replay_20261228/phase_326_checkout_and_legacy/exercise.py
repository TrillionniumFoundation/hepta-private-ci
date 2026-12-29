os.umask(0o077)
w=base/'step323-checkout';src=w/'split';out=w/'exercise'
out.mkdir(mode=0o700)
import sqlite3,tempfile,runpy,sys
sys.dont_write_bytecode=True
os.environ.update(GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1',GIT_ALLOW_PROTOCOL='file',GIT_TERMINAL_PROMPT='0',PYTHONDONTWRITEBYTECODE='1')
index=(src/'verified.json').read_bytes()
assert pin(index)=='09dbdd0c229bfbcf885dd689fae35bf38e6663c0e4c337f468ae22f7a79365c7'
def evidence():
 for f,(g,n,h)in json.loads(index).items():
  b=(src/f).read_bytes()
  assert pin(b)==h and len(b)==n and hashlib.sha1(b'blob '+str(n).encode()+bytes(1)+b).hexdigest()==g
evidence()
result=dict(files=68,git=run('git','--version',cwd=w).strip(),python=sys.version.split()[0],sqlite=sqlite3.sqlite_version,tests={},oracles={})
def go(root,p,label):
 v=subprocess.run(['python3','-B',str(root/p),'-v'],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=100)
 b=v.stdout.decode().replace(str(w),'<ROOT>').replace(str(Path.home()),'<HOME>')
 with(out/(label+'.log')).open('x')as f:f.write(b)
 result['tests'][label]=dict(exit=v.returncode,ok=b.count(' ... ok'),sha=pin(b.encode()),bytes=len(b.encode()))
 print(label,v.returncode,b.count(' ... ok'),b[-88:],flush=True)
path='scripts/test_hepta_cognitive_migration_checkout.py'
oracle=json.loads(next((src/'latest/research').rglob('PROVENANCE.json')).read_bytes())['observed_oracles']
for key in ['current','historical']:
 for level in ['original','updated']:
  root=out/(key+'-'+level)
  shutil.copytree(src/key,root)
  if level=='updated':shutil.copyfile(src/'latest'/path,root/path)
  go(root,path,root.name)
  m=runpy.run_path(str(root/path))
  with tempfile.TemporaryDirectory(dir=out)as tmp:
   t=Path(tmp)
   shutil.copytree(root/m['MIGRATIONS'],t/m['MIGRATIONS'])
   paths=sorted((t/m['MIGRATIONS']).glob('*.sql'))
   lf=m['schema_oracle'](t)
   for f in paths:
    b=f.read_bytes()
    assert b'\r'not in b
    f.write_bytes(b.replace(b'\n',b'\r\n'))
   crlf=m['schema_oracle'](t)
  info=dict(migration_count=len(paths),required_object_count=len(m['OBJECTS']),expected_lf=m['EXPECTED'],observed_lf=lf,observed_unpinned_crlf=crlf)
  assert all(oracle[key][k]==v for k,v in info.items())
  assert result['oracles'].setdefault(key,info)==info
  print(key,len(paths),len(m['OBJECTS']),lf,crlf,flush=True)
go(src/'latest','scripts/test_hepta_lane_d_truth_boundary.py','lane')
evidence()
b=json.dumps(result,sort_keys=True).encode()
with(out/'summary.json').open('xb')as f:f.write(b)
print('complete',pin(b),len(b),flush=True)