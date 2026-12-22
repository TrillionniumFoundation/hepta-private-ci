import sys,os,json,pathlib,hashlib,ast,tarfile,difflib,time
x=json.load(sys.stdin)
out=pathlib.Path('/private/tmp/hepta-online-identical-feature-batch-d01ae8c518bc-v2/execution-preparation-v1')
out.mkdir(parents=True,exist_ok=False)
root=out/'bundle';root.mkdir()
start_cpu=time.process_time();start_wall=time.monotonic()
if os.statvfs(root).f_bavail*os.statvfs(root).f_frsize<128*1024*1024:raise RuntimeError('preparation free disk')
def digest(b):return hashlib.sha256(b).hexdigest()
def put(rel,b):
 p=pathlib.Path(rel)
 if p.is_absolute() or '..' in p.parts:raise ValueError('relative path')
 f=root/p;f.parent.mkdir(parents=True,exist_ok=True)
 with f.open('xb') as h:h.write(b);h.flush();os.fsync(h.fileno())
def raw_source(row):
 p=pathlib.Path(row['source'])
 if not str(p).startswith('/private/tmp/hepta-online-schur-qualification-results-d01ae8c518bc-v1/online-schur-qualification-v1/'):
  raise ValueError('unexpected source root')
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb') as f:
  a=os.fstat(f.fileno());b=f.read(4194305);z=os.fstat(f.fileno())
 if a.st_nlink!=1 or a.st_size>4194304 or (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)!=(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns):raise ValueError('source regular extent/identity')
 if len(b)!=row['bytes'] or digest(b)!=row['sha256']:raise ValueError('source SHA')
 return b
copied=[]
for row in x['input_files']:
 b=raw_source(row);put(row['bundle_path'],b)
 copied.append({'path':row['bundle_path'],'bytes':len(b),'sha256':digest(b),'source':row['source']})
if len(copied)!=62:raise ValueError('input roster')
parsed=[]
for rel,text in x['source_files'].items():
 b=text.encode()
 if rel.endswith('.py'):
  tree=ast.parse(text,filename=rel);parsed.append({'path':rel,'ast_nodes':sum(1 for _ in ast.walk(tree))})
 put(rel,b)
for stem,old,new in (
 ('launcher','reference/original_run_once_v1.py','source-v2/run_once_identical_v2.py'),
 ('metadata','reference/original_probe_runtime_v1.py','source-v2/probe_runtime_v2.py')):
 diff=''.join(difflib.unified_diff(x['source_files'][old].splitlines(True),x['source_files'][new].splitlines(True),fromfile=old,tofile=new))
 put('preparation/'+stem+'_v1_to_v2.patch',diff.encode())
put('preparation/build_preparation_v1.py',x['preparer_source'].encode())
result={'status':'BYTE_COPY_AND_AST_ONLY','input_files':copied,'inputs':62,'input_bytes':sum(r['bytes'] for r in copied),'ast_parsed':parsed,
        'kernel_imports':0,'solver_calls':0,'model_calls':0,'feature_construction_products':0,
        'cpu_seconds_before_archive':time.process_time()-start_cpu,'wall_seconds_before_archive':time.monotonic()-start_wall}
put('preparation/SOURCE_COPY_RESULT.json',(json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
files=[]
for p in sorted(root.rglob('*')):
 if p.is_symlink():raise ValueError('source symlink')
 if p.is_file():
  b=p.read_bytes();files.append({'path':str(p.relative_to(root)),'bytes':len(b),'sha256':digest(b)})
put('PREPARATION_FILES.json',(json.dumps({'schema':'hepta.identical-feature.preparation-files.v2','files':files,'self_excluded':True,'science_started':False},sort_keys=True,indent=2)+'\n').encode())
archive=out/'IDENTICAL_FEATURE_V2_PREPARATION.tar.gz'
def filt(info):
 if not (info.isfile() or info.isdir()):raise ValueError('tar type')
 info.uid=info.gid=0;info.uname=info.gname='';info.mtime=0;info.mode=0o700 if info.isdir() else 0o600
 return info
with tarfile.open(archive,'w:gz',compresslevel=6) as t:t.add(root,arcname='execution-bundle-v1',filter=filt)
b=archive.read_bytes()
receipt={'root':str(root),'preparation_members':len(files)+1,'preparation_manifest_sha256':digest((root/'PREPARATION_FILES.json').read_bytes()),'archive':str(archive),'archive_bytes':len(b),'archive_sha256':digest(b),'kernel_imports':0,'scientific_execution_started':False}
(out/'PREPARATION_RECEIPT.json').open('xb').write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(receipt))
