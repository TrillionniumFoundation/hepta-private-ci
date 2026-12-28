from pathlib import Path
import hashlib,importlib,json,os,resource,signal,stat,subprocess,sys,time
START=time.monotonic()
ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-text-output-law-29c21622-v1r1')
OUT=ROOT/'root_observation_and_prepare_v1r1'
SOURCE=ROOT/'source'
MF='0610c433831d16eb128b581d38ae58d8b969263bfae036583caecc84393f4c0f'
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def descriptor(path):
 p=Path(path).resolve(strict=True)
 with p.open('rb')as f:
  a=os.fstat(f.fileno());assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=64<<20
  b=f.read(64<<20);assert f.read(1)==b''
  z=os.fstat(f.fileno())
 assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns) and len(b)==a.st_size
 return {'path':str(p),'bytes':len(b),'sha256':digest(b)}
def save(name,value,raw=False):
 p=OUT/name;b=value if raw else canonical(value)
 with p.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert p.read_bytes()==b
 fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
 return {'path':str(p),'bytes':len(b),'sha256':digest(b)}
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
resource.setrlimit(resource.RLIMIT_CPU,(100,110));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(170);os.umask(0o077)
assert ROOT.resolve()==ROOT and SOURCE.resolve()==SOURCE and not any(p.is_symlink()for p in (ROOT,SOURCE,*ROOT.parents))
OUT.mkdir(mode=0o700,exist_ok=False)
result={'schema':'ndu.text-law.current-observation-and-metadata.v1','passed':False,'candidate_calls':0,'target_body_reads':0}
try:
 install=ROOT/'SOURCE_INSTALL_RECEIPT.json'
 ip=descriptor(install);assert ip['bytes']==189682 and ip['sha256']=='f2dd5e3bfbab34a5a129081045ecb5163a9b728e201f97635eac14d7b22f0136'
 ir=json.loads(install.read_bytes())
 assert ir['passed'] and ir['files_count']==608 and ir['AST_count']==294
 assert ir['source_manifest_sha256']==MF and ir['scientific_import_or_execution']==0
 assert ir['destination']==str(SOURCE) and len(ir['files'])==608 and len(ir['AST'])==294
 assert all(row['passed'] and not row['warnings'] for row in ir['AST'])
 mf=(SOURCE/'SOURCE_MANIFEST.json').read_bytes();assert digest(mf)==MF
 expected=dict(json.loads(mf)['files']);expected['SOURCE_MANIFEST.json']={'bytes':len(mf),'sha256':MF}
 assert ir['files']==expected
 import numpy as np
 core=importlib.import_module('numpy._core._multiarray_umath')
 env={'schema':'ndu.encoder-GC.current-environment.v1','python_version':sys.version,'implementation':sys.implementation.name,'python_executable':descriptor(sys.executable),'numpy_version':np.__version__,'modules':{'numpy':descriptor(np.__file__),'numpy_core':descriptor(core.__file__)}}
 ep=save('CURRENT_ENVIRONMENT.json',env)
 mem={}
 for line in Path('/proc/meminfo').read_text().splitlines():
  key,raw=line.split(':',1)
  if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree'):mem[key]=int(raw.split()[0])*1024
 fs=os.statvfs(ROOT);free=fs.f_bavail*fs.f_frsize
 resources={'schema':'ndu.text-law.actual-resources.v1','free_disk_bytes':free,'required_free_disk_bytes':64<<30,'memory_bytes':mem,'affinity':sorted(os.sched_getaffinity(0)),'sampled_unix_ns':time.time_ns(),'source_install_result':ip,'complete_installer_result_checked':True,'source_installer_all_members_and_AST_admitted':True,'source_manifest_sha256':MF,'candidate_or_target_calls':0}
 rp=save('RESOURCES.json',resources)
 assert free>=64<<30 and mem['MemAvailable']>=16<<30
 parent={'path':'/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-gc-same-point-29c21622-v1r1/ROOT_BINDING.currentV5.json','bytes':6304,'sha256':'e2a202e2876770b67ebc4c5474d4d2adbd48a1665c02bb716114072a74684615'}
 assert descriptor(parent['path'])==parent
 spec={'schema':'ndu.text-law.metadata-input.v1','source_root':str(SOURCE),'source_manifest_sha256':MF,'parent_point_binding':parent,'current_environment':ep,'execution':{'host':'desktop','python':sys.executable,'cwd':str(ROOT)},'science_output':str(ROOT/'first_actual_v1r1')}
 sp=save('METADATA_INPUT.json',spec)
 argv=[sys.executable,'-I','-B','-u',str(SOURCE/'executor/make_request.py'),'--mode','prepare','--spec',sp['path'],'--spec-sha',sp['sha256'],'--output',str(OUT/'prepared_metadata')]
 save('PREPARE_REQUEST.json',{'argv':argv,'timeout_seconds':120,'source_manifest_sha256':MF})
 proc=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=min(120,165-(time.monotonic()-START)),check=False)
 so=save('PREPARE_STDOUT.original',proc.stdout,True);se=save('PREPARE_STDERR.original',proc.stderr,True)
 save('PREPARE_PROCESS.json',{'returncode':proc.returncode,'stdout':so,'stderr':se})
 assert proc.returncode==0
 meta=json.loads((OUT/'prepared_metadata/RESULT.json').read_bytes());assert meta['passed'] and meta['mode']=='prepare' and meta['target_body_or_candidate_calls']==0
 result.update(passed=True,environment=ep,resources=rp,metadata_spec=sp,prepared_result=descriptor(OUT/'prepared_metadata/RESULT.json'),input_identity=meta['input_identity'],root_review_template=descriptor(OUT/'prepared_metadata/ROOT_REVIEW.template.json'),draft_binding=descriptor(OUT/'prepared_metadata/DRAFT_BINDING.json'))
except BaseException as exc:
 import traceback
 result['error']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
result['wall_seconds']=time.monotonic()-START
pin=save('RESULT.json',result)
print(json.dumps({'passed':result['passed'],'result':pin,'candidate_calls':0,'target_body_reads':0}),flush=True)
os._exit(0 if result['passed'] else 1)
