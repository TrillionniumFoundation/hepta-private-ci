"""One bounded, no-model tokenizer qualification. Source review precedes invocation."""
import hashlib,importlib.abc,importlib.machinery,importlib.metadata,json,os,pathlib,resource,sys,time,traceback

def sha(b):return hashlib.sha256(b).hexdigest()
def encoded(o):return (json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
def need(ok,why):
 if not ok:raise ValueError(why)
def put(p,b):
 need(len(b)<=4*1024**2,'artifact cap')
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def canon(s):return s.lower().replace('_','-').replace('.','-')

class NoTargetFrameworks(importlib.abc.MetaPathFinder):
 def find_spec(self,fullname,path=None,target=None):
  root=fullname.split('.')[0]
  if root in ('torch','tensorflow','jax','flax','accelerate'):
   if any(name.split('.')[0]==root for name in sys.modules):
    raise ImportError('target/training framework already loaded: '+fullname)
   if '.' in fullname:
    raise ImportError('target/training framework nested name forbidden: '+fullname)
   # Availability probes must observe absence normally. A real filesystem
   # framework is rejected before any loader can execute it in this fixed venv.
   if importlib.machinery.PathFinder.find_spec(fullname,path) is not None:
    raise ImportError('target/training framework present but forbidden: '+fullname)
  return None

def main():
 resource.setrlimit(resource.RLIMIT_CPU,(45,46))
 resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
 resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
 resource.setrlimit(resource.RLIMIT_CORE,(0,0))
 start=time.monotonic();cpu=time.process_time()
 need(len(sys.argv)==3,'arguments')
 specpath=pathlib.Path(sys.argv[1]);specraw=specpath.read_bytes()
 need(sha(specraw)==sys.argv[2],'spec pin')
 spec=json.loads(specraw);stage=specpath.parent
 out=pathlib.Path(spec['root'])/'outputs';out.mkdir(exist_ok=False)
 for rel,pin in spec['stage_inputs'].items():
  p=stage/rel;need(not p.is_symlink() and p.is_file(),'stage regular input')
  raw=p.read_bytes();need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'stage source/input identity')
 need(pathlib.Path(sys.prefix).resolve()==(pathlib.Path(spec['root'])/'venv').resolve(),'isolated venv')
 installed={canon(d.metadata['Name']):d.version for d in importlib.metadata.distributions()}
 expected={p['name']:p['version'] for p in spec['packages']}
 need(installed==expected,'exact installed tokenizer-only closure')
 os.environ.update({'USE_TORCH':'0','USE_TF':'0','USE_FLAX':'0','HF_HUB_OFFLINE':'1',
  'TRANSFORMERS_OFFLINE':'1','HF_HUB_DISABLE_XET':'1','HF_HUB_DISABLE_TELEMETRY':'1',
  'TOKENIZERS_PARALLELISM':'false','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'})
 need(not any(n.split('.')[0] in ('torch','tensorflow','jax','flax','accelerate') for n in sys.modules),'no framework preloaded')
 sys.meta_path.insert(0,NoTargetFrameworks())
 sys.path.insert(0,str(stage/'source'))
 from benchmark_contract import validate_data,TOKENIZER_CALLS
 from tokenizer_contract import run_tokenizer_contract
 data_raw=(stage/'inputs/BENCHMARK_NEW32.json').read_bytes()
 exposure_raw=(stage/'inputs/EXPOSURE_UNION160.json').read_bytes()
 data=json.loads(data_raw);exposure=json.loads(exposure_raw)
 rows=validate_data(data,exposure)
 counter={'started':0,'returned':0};view=None;error=None;loaded=0
 try:
  from transformers import AutoTokenizer
  need(time.monotonic()-start<55,'qualification setup deadline')
  tok=AutoTokenizer.from_pretrained(str(pathlib.Path(spec['root'])/'model'),local_files_only=True,trust_remote_code=False)
  loaded=1;tok.padding_side='left'
  if tok.pad_token is None:tok.pad_token=tok.eos_token
  view=run_tokenizer_contract(tok,rows,counter)
  need(time.monotonic()-start<55,'completed tokenization deadline')
 except BaseException as e:
  error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
 modules=[];hashed=0
 for path in sorted({str(pathlib.Path(m.__file__).resolve()) for m in list(sys.modules.values())
                     if getattr(m,'__file__',None) and pathlib.Path(m.__file__).is_file()}):
  p=pathlib.Path(path);need(len(modules)<8192,'module count')
  need(p.stat().st_size+hashed<=256*1024**2,'module hash bytes cap')
  b=p.read_bytes();hashed+=len(b);modules.append({'path':path,'bytes':len(b),'sha256':sha(b)})
 need(not any(n.split('.')[0] in ('torch','tensorflow','jax','flax','accelerate') for n in sys.modules),'no target framework loaded')
 success=error is None and loaded==1 and counter=={'started':TOKENIZER_CALLS,'returned':TOKENIZER_CALLS}
 sourcepins={name:spec['stage_inputs']['source/'+name]['sha256'] for name in ('scoring.py','benchmark_contract.py','tokenizer_contract.py')}
 result={'schema':'new32-tokenizer-only-admission-v1','completed':success,
  'data_sha256':sha(data_raw),'exposure_sha256':sha(exposure_raw),'source_sha256':sourcepins,
  'spec_sha256':sha(specraw),'python':sys.version,'installed_versions':installed,
  'tokenizer_loads':loaded,'view':view,'failure':error,'calls':counter,
  'target_calls':0,'editor_calls':0,'training_calls':0,'model_weights_downloaded_or_loaded':False,
  'full_hidden_or_logit_calls':0,'auto_row_drop_or_prompt_change_or_alias_change':False,
  'wall_seconds_before_evidence_write':time.monotonic()-start,'cpu_seconds_before_evidence_write':time.process_time()-cpu,
  'peak_RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
  'runtime_module_files':len(modules),'runtime_module_bytes_hashed':hashed,
  'CPU_admission_not_claimed_same_entire_producer_as_GPU':True,
  'GPU_worker_must_repeat_this_exact_view_before_first_target_forward':True}
 raw=encoded(result);need(len(raw)<=262144,'tokenizer admission output256KiB')
 put(out/'TOKENIZER_ADMISSION.json',raw)
 put(out/'TOKENIZER_MODULES.private.json',encoded({'files':modules,'hashed_bytes':hashed,'scope':'actual loaded module files after tokenizer-only probe'}))
 need(time.monotonic()-start<60,'through-fsync wall acceptance')
 print(json.dumps({'completed':success,'bytes':len(raw),'sha256':sha(raw),'calls':counter,
  'wall_through_fsync':time.monotonic()-start,'CPU_through_fsync':time.process_time()-cpu,'target_calls':0}),flush=True)
 return 0 if success else 2

if __name__=='__main__':raise SystemExit(main())
