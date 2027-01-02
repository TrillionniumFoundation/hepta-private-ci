import base64,hashlib,json,os,shutil,subprocess,sys,time,traceback
from datetime import datetime,timezone
from pathlib import Path
source=Path('/home/qian-qi/hepta-cell-rsi-d053ce4c7cc7-q61-admission-r1-input.json')
raw=source.read_bytes()
assert len(raw)==41718 and hashlib.sha256(raw).hexdigest()=='a8af6dfa03e1073f4545628e6f9ffaeb9e056dd2169991dfa9c9b37cfa158111'
bundle=json.loads(raw)
root=Path('/home/qian-qi/hepta-cell-rsi-d053ce4c7cc7-q61-admission-r1')
root.mkdir(mode=0o700)
for name,item in bundle['files'].items():
 assert name==Path(name).name
 data=base64.b64decode(item['base64'],validate=True)
 assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256']
 path=root/name
 with path.open('xb') as stream: stream.write(data)
 path.chmod(0o600)
manifest={name:{'bytes':item['bytes'],'sha256':item['sha256']} for name,item in bundle['files'].items()}
(root/'INPUT_MANIFEST_R1.json').write_text(json.dumps({'input_package_sha256':hashlib.sha256(raw).hexdigest(),'files':manifest},indent=2,sort_keys=True)+'\n')
ledger=Path(bundle['original_native_ledger'])
expected=bundle['original_native_ledger_sha256']
record={'execution_id':bundle['execution_id'],'started_utc':datetime.now(timezone.utc).isoformat(),'new_hia_calls':0,'new_model_calls':0,'input_package_sha256':hashlib.sha256(raw).hexdigest(),'stages':[],'status':'running'}
start=time.perf_counter_ns()
def run(label,argv,timeout):
 t=time.perf_counter_ns()
 r=subprocess.run(argv,cwd=root,text=True,capture_output=True,timeout=timeout)
 (root/(label+'.stdout')).write_text(r.stdout)
 (root/(label+'.stderr')).write_text(r.stderr)
 record['stages'].append({'label':label,'argv':argv,'exit_code':r.returncode,'elapsed_ns':time.perf_counter_ns()-t})
 if r.returncode: raise RuntimeError(label+' exited '+str(r.returncode))
 return r.stdout
try:
 assert ledger.stat().st_size==948456 and hashlib.sha256(ledger.read_bytes()).hexdigest()==expected
 run('python_readback',[sys.executable,'verify_saved_native.py','--ledger',str(ledger),'--output','RESULT_READBACK_R1.json'],30)
 compiler=shutil.which('rustc')
 if compiler is None:
  candidate=Path('/home/qian-qi/.cargo/bin/rustc')
  if candidate.is_file(): compiler=str(candidate)
 if compiler is not None:
  version=run('rustc_version',[compiler,'--version','--verbose'],20)
  record['rustc_version']=version
  run('rustc_build',[compiler,'--edition=2024','-C','overflow-checks=yes','-O','verify_saved_native.rs','-o',str(root/'verify_saved_native')],45)
  rust_raw=run('rust_readback',[str(root/'verify_saved_native'),str(ledger)],30)
  rust_result=json.loads(rust_raw)
  assert rust_result['original_successful_replies_admitted']==4089
  assert rust_result['original_rejected_calls_not_admitted']==19
  (root/'RESULT_RUST_READBACK_R1.json').write_text(json.dumps(rust_result,indent=2,sort_keys=True)+'\n')
  binary=(root/'verify_saved_native').read_bytes()
  record['rust_binary']={'bytes':len(binary),'sha256':hashlib.sha256(binary).hexdigest()}
  record['rust_compiled_and_executed']=True
 else:
  record['rust_compiled_and_executed']=False
  record['rust_blocker']='No rustc found at PATH or explicit task host cargo location.'
 assert hashlib.sha256(ledger.read_bytes()).hexdigest()==expected
 for name,item in manifest.items():
  current=(root/name).read_bytes()
  assert len(current)==item['bytes'] and hashlib.sha256(current).hexdigest()==item['sha256']
 record['original_ledger_unchanged']=True
 record['input_sources_unchanged']=True
 record['status']='succeeded'
except Exception:
 record['status']='failed'
 record['traceback']=traceback.format_exc()
finally:
 record['elapsed_ns']=time.perf_counter_ns()-start
 record['ended_utc']=datetime.now(timezone.utc).isoformat()
 record['original_ledger_sha256']=expected
 (root/'EXECUTION_R1.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
 pins={}
 for p in sorted(root.iterdir()):
  if p.is_file():
   data=p.read_bytes()
   pins[p.name]={'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
 (root/'OUTPUT_MANIFEST_R1.json').write_text(json.dumps({'files':pins},indent=2,sort_keys=True)+'\n')
 print(json.dumps(record,indent=2,sort_keys=True))
if record['status']!='succeeded': sys.exit(1)
