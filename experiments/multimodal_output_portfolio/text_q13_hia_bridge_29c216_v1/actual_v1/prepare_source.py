"""Create-only Q13 source preparation; no package imports or qualification."""
from pathlib import Path, PurePosixPath
import ast,base64,hashlib,io,json,os,re,resource,stat,sys,time,zipfile
ROOT=Path('/home/qian-qi/work/ndu-text-q13-hia-29c21622-v1')
ZIP_SHA='98e42c3c3c17caf2dda7c5a53f5fa04213ebd7529bef6d4bf8cc595e6e871cd2'
MF_SHA='b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(p,b):
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)
 if p.read_bytes()!=b:raise ValueError('full preparation readback')
def enc(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def main():
 resource.setrlimit(resource.RLIMIT_CPU,(45,60));resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
 resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 started=time.monotonic();job=os.environ.get('HEPTA_RUNTIME_JOB_ID','')
 assert re.fullmatch('[0-9a-f]+-[0-9a-f]+-[0-9a-f]+',job)
 wire=sys.stdin.buffer.read((1<<20)+1);assert len(wire)<=1<<20
 raw=base64.b64decode(wire,validate=True);assert pin(raw)=={'bytes':173048,'sha256':ZIP_SHA}
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  names=z.namelist();assert len(names)==98 and len(set(names))==98
  bodies={}
  for n in names:
   p=PurePosixPath(n);assert not p.is_absolute() and str(p)==n and all(x not in ('','.','..') for x in n.split('/')) and '\\' not in n
   info=z.getinfo(n);assert not info.is_dir() and not info.flag_bits&1 and info.file_size<=2<<20
   with z.open(n) as f:b=f.read((2<<20)+1);assert not f.read(1)
   assert len(b)==info.file_size;bodies[n]=b
 assert sum(map(len,bodies.values()))<=8<<20
 assert hashlib.sha256(bodies['SOURCE_MANIFEST.json']).hexdigest()==MF_SHA
 mf=json.loads(bodies['SOURCE_MANIFEST.json']);assert mf['member_count']==97
 assert set(bodies)=={x['path'] for x in mf['members']}|{'SOURCE_MANIFEST.json'}
 for row in mf['members']:assert pin(bodies[row['path']])=={k:row[k] for k in ('bytes','sha256')}
 assert ROOT.parent.is_dir() and ROOT.parent.stat().st_uid==os.geteuid()
 assert all(not p.is_symlink() for p in (ROOT,*ROOT.parents))
 ROOT.mkdir(mode=0o700);source=ROOT/'source_package';source.mkdir(mode=0o700)
 write(ROOT/'SOURCE_BUNDLE.original.zip',raw)
 checked=[];py=[]
 for name,b in sorted(bodies.items()):
  p=source/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True);write(p,b)
  assert p.is_file() and not p.is_symlink() and p.read_bytes()==b
  checked.append({'path':name,**pin(b)})
  if name.endswith('.py'):compile(ast.parse(b,filename=str(p)),str(p),'exec',dont_inherit=True);py.append(name)
 assert len(py)==9
 result={'schema':'ndu.q13.source-preparation.v1','passed':True,'normal_job':job,'source_manifest_sha256':MF_SHA,
  'source_archive':pin(raw),'source_members':checked,'AST_compile_only':py,'candidate_imports':0,
  'quantizer_Core_HIA_native_model_codec_target_calls':0,'wall_seconds':time.monotonic()-started}
 write(ROOT/'SOURCE_PREPARATION.json',enc(result))
 print(json.dumps({'passed':True,'normal_job':job,'source_members':len(checked),'AST_compile_only':len(py),
  'source_manifest_sha256':MF_SHA,'candidate_calls':0,'wall_seconds':result['wall_seconds']},sort_keys=True))
 return 0
raise SystemExit(main())
