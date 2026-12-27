from pathlib import Path
import datetime,hashlib,json,subprocess,time
root=Path('/tmp/wsp601614-q147-colab-router-v1');p=json.loads((root/'PLAN_RECEIPT.json').read_bytes());j=json.loads(p['stdout'])['result']
request='wsp601614-q147-stdlib-colab-9ad3e38c-v1'
assert p['exit_code']==0 and j['state']=='PLANNED' and j['provider']=='colab' and j['account']=='qiqian' and j['request_id']==request and j['effects']=={}
assert j['intent']['source_sha256']=='9ad3e38c002e0a66c59477e5702a2139e4b9dbfea89f05069faf2584b1964a0b' and j['intent']['timeout']==180 and j['intent']['accelerator']=='cpu'
assert hashlib.sha256(Path(j['source']).read_bytes()).hexdigest()==j['intent']['source_sha256']
argv=['/home/qian-qi/.local/bin/hepta-compute','execute','--request-id',request]
claim={'schema':'hepta.Q147.colab_execute_command.v1','request_id':request,'argv':argv,'plan_digest':j['digest'],'source_sha256':j['intent']['source_sha256'],'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'verification_attempt_limit':1,'new_optimization_or_candidate':False}
with (root/'EXECUTE_COMMAND.json').open('x') as f:json.dump(claim,f,sort_keys=True,indent=2)
start=time.monotonic()
try:
 cp=subprocess.run(argv,capture_output=True,timeout=420)
 (root/'EXECUTE.stdout').write_bytes(cp.stdout);(root/'EXECUTE.stderr').write_bytes(cp.stderr)
 receipt={**claim,'exit_code':cp.returncode,'wall_seconds':time.monotonic()-start,'stdout_sha256':hashlib.sha256(cp.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(cp.stderr).hexdigest(),'stdout':cp.stdout.decode(),'stderr':cp.stderr.decode()}
except BaseException as e:receipt={**claim,'error':repr(e),'wall_seconds':time.monotonic()-start,'execution_outcome':'unknown; inspect original request only'}
with (root/'EXECUTE_RECEIPT.json').open('x') as f:json.dump(receipt,f,sort_keys=True,indent=2)
print(json.dumps(receipt,sort_keys=True),flush=True)
