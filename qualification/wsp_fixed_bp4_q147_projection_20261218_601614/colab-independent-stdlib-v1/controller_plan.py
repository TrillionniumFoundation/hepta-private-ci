from pathlib import Path
import gzip,hashlib,json,subprocess,time,datetime
root=Path('/tmp/wsp601614-q147-colab-router-v1');root.mkdir(mode=0o700,exist_ok=False)
packed=Path('/tmp/wsp601614-q147-colab-source-v1.py.gz').read_bytes()
assert hashlib.sha256(packed).hexdigest()=='194d4c4a733a51509ab8e2efe59716371d7e51bf841a09f1c1038f161797c4f2'
source=gzip.decompress(packed)
assert len(source)==251476 and hashlib.sha256(source).hexdigest()=='9ad3e38c002e0a66c59477e5702a2139e4b9dbfea89f05069faf2584b1964a0b'
source_path=root/'COLAB_SOURCE.private.py'
with source_path.open('xb') as f:f.write(source)
request='wsp601614-q147-stdlib-colab-9ad3e38c-v1'
argv=['/home/qian-qi/.local/bin/hepta-compute','plan','--provider','colab','--account','qiqian','--accelerator','cpu','--timeout','180','--json','--request-id',request,'--source',str(source_path)]
claim={'schema':'hepta.Q147.colab_plan_command.v1','request_id':request,'argv':argv,'source_sha256':hashlib.sha256(source).hexdigest(),'source_bytes':len(source),'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cloud_execution_requested':False}
(root/'PLAN_COMMAND.json').write_text(json.dumps(claim,sort_keys=True,indent=2)+'\n')
start=time.monotonic()
try:
 cp=subprocess.run(argv,capture_output=True,timeout=120)
 (root/'PLAN.stdout').write_bytes(cp.stdout);(root/'PLAN.stderr').write_bytes(cp.stderr)
 receipt={**claim,'exit_code':cp.returncode,'wall_seconds':time.monotonic()-start,'stdout_sha256':hashlib.sha256(cp.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(cp.stderr).hexdigest(),'stdout':cp.stdout.decode(),'stderr':cp.stderr.decode()}
except BaseException as e:receipt={**claim,'error':repr(e),'wall_seconds':time.monotonic()-start}
(root/'PLAN_RECEIPT.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps(receipt,sort_keys=True),flush=True)
