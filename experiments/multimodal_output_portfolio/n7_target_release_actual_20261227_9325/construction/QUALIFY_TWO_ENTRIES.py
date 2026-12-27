"""Actual operator/control entry imports and CLI help; never enters gate or T."""
from pathlib import Path
import sys,json,subprocess,os,time,hashlib,ast
ROOT=Path('/home/qian-qi/work/ndu-n7-target-operator-93254713-v1');SOURCE=ROOT/'source'
spec=json.load(sys.stdin);sha=spec['source_manifest_sha256'];out=ROOT/'zero_entry_qualification_v1'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def raw(p,cap):
 p=Path(p);a=p.stat();b=p.read_bytes();c=p.stat()
 if not p.is_file() or a.st_nlink!=1 or len(b)>cap or a.st_size!=len(b) or any(x.is_symlink() for x in (p,*p.parents)):
  raise ValueError('Bounded stable single-link source')
 if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(c.st_dev,c.st_ino,c.st_size,c.st_mtime_ns,c.st_ctime_ns):
  raise ValueError('Stable whole source read')
 return b
def state():
 b=raw(SOURCE/'SOURCE_MANIFEST.json',1<<20)
 if pin(b)['sha256']!=sha:raise ValueError('Exact formal source manifest')
 m=json.loads(b)
 for n,p in m['files'].items():
  b=raw(SOURCE/n,1<<20)
  if pin(b)!=p:raise ValueError('Whole exact member')
  if n.endswith('.py'):ast.parse(b.decode())
 return m
def save(name,value):
 b=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
 p=out/name
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 if raw(p,1<<20)!=b:raise ValueError('Whole created file')
 return {'path':str(p),**pin(b)}
out.mkdir(mode=0o700,exist_ok=False);began=time.monotonic();before=state()
prohibited=[ROOT/'first_gate_v1',ROOT/'first_assembly_v1',
 Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3/first_target_install_r3')]
if any(p.exists() for p in prohibited):raise ValueError('This qualification must precede release')
returns=[]
for name in ('target_operator.py','prepare_original_n7_stage.py'):
 args=['/usr/bin/python3.14','-I','-B',str(SOURCE/name),'--help']
 p=subprocess.run(args,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=False)
 value={'args':args,'exit_code':p.returncode,'stdout_hex':p.stdout.hex(),'stderr_hex':p.stderr.hex(),
  'stdout_bytes':len(p.stdout),'stderr_bytes':len(p.stderr),'no_numerical_main_entered':True}
 save(name+'.RETURN.json',value);returns.append(value)
 if p.returncode!=0 or p.stderr or len(p.stdout)>16384:raise ValueError('Actual entry help must succeed without entering main work')
if state()!=before or any(p.exists() for p in prohibited):raise ValueError('Whole source and unentered data stages unchanged')
result={'schema':'ndu.n7.operator.two-entry-zero-qualification.v1','passed':True,
 'source_manifest_sha256':sha,'actual_entries':returns,'private_target_reads':0,
 'science_calls':0,'new_model_encoder_codec_native_score_calls':0,'source_before_after_equal':True,
 'no_gate_assembly_or_original_T_output_created':True,'elapsed_seconds':time.monotonic()-began}
rp=save('RESULT.json',result)
print(json.dumps({'passed':True,'result':rp,'private_target_reads':0,'science_calls':0},sort_keys=True,separators=(',',':')))
