import builtins,datetime,hashlib,json,os,sys,time,traceback
from pathlib import Path
root=Path(__file__).resolve().parent
builtins.Z3_LIB_DIRS=[str(root/'venv/lib/python3.12/site-packages/z3/lib')]
import z3
from hepta import hia_safe_core as sc
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
dep=json.loads((root/'DEPENDENCY_MANIFEST_V2.json').read_text())
assert digest(__file__)==dep['runner_sha256']
assert digest(root/'PROOF_PROTOCOL_V2.json')==dep['protocol_sha256']
assert digest(root/'INPUT_MANIFEST.json')==dep['input_manifest_sha256']
manifest=json.loads((root/'INPUT_MANIFEST.json').read_text())
for r in manifest['files']:assert digest(root/r['path'])==r['sha256']
for r in manifest['source_files']:assert digest(root/'source/hepta'/r['path'])==r['sha256']
for r in dep['z3_python_files']:assert digest(root/r['path'])==r['sha256']
function=z3.z3core.Z3_get_version.__defaults__[0].f
libraries=[item for item in function._objects.values() if hasattr(item,'_name')]
assert len(libraries)==1
lib=Path(libraries[0]._name).resolve(strict=True)
assert str(lib)==dep['loaded_library']['path'] and digest(lib)==dep['loaded_library']['sha256']
assert sc._checker_source_identity()==dep['validator_source_identity']
program=json.loads((root/'core.json').read_bytes())
started=time.perf_counter_ns()
execution={'schema':'hepta.research.direct-proof-execution.v1','argv':sys.argv,'executable':sys.executable,
 'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
 'explicit_environment':{k:os.environ.get(k) for k in ('PYTHONPATH','PYTHONDONTWRITEBYTECODE','Z3_LIBRARY_PATH')},
 'dependency_manifest_sha256':digest(root/'DEPENDENCY_MANIFEST_V2.json'),
 'timeout_ms':15000,'tool_receipt':False}
with (root/'PROOF_EXECUTION_START_V2.json').open('x') as f:json.dump(execution,f,indent=2);f.write('\n')
code=0
try:
 result=sc.validate_safe_core_artifact(program,(root/'program.o').read_bytes(),(root/'program.so').read_bytes(),
                                     foreign_buffer_exports=(),timeout_ms=15000,query_directory=root/'queries_v2')
 if result.get('status')!='smt_validated' or not result.get('complete'):code=1
except Exception as exc:
 code=1
 result={'status':'exception','exception_type':type(exc).__name__,'message':str(exc),
         'validation':getattr(exc,'validation',None),'counterexample':getattr(exc,'counterexample',None)}
 traceback.print_exc()
execution['finished_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
execution['elapsed_ns']=time.perf_counter_ns()-started
execution['process_returncode']=code
report={'execution':execution,'validation':result}
with (root/'DIRECT_PROOF_RESULT_V2.json').open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps(report,indent=2),flush=True)
raise SystemExit(code)
