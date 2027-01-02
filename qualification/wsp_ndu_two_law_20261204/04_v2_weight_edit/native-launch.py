import sys,os,json,hashlib,base64,zlib,subprocess,time,gzip,resource
from pathlib import Path
os.umask(0o077)
root=Path('/home/qian-qi/work/decentralized-audit-764c-ndu-retention-20261204-v1/two-law-native')
root.mkdir(exist_ok=False)
sha=lambda x:hashlib.sha256(x).hexdigest()
candidate=zlib.decompress(base64.b64decode(sys.stdin.read(),validate=True))
assert len(candidate)==641476 and sha(candidate)=='ea8b040ff293ed1894f569ceb7f272c3771c2506782d19ece91e35f7027516fd'
(root/'CANDIDATE.json').write_bytes(candidate)
pins={
'original':('/home/qian-qi/work/wsp-fit53-b49-20261204-v1/native/reader-stage/inputs/BASELINE_MODEL.json','d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c'),
'world0':('/home/qian-qi/work/wsp-fit53-b49-20261204-v1/native/reader-stage/inputs/world_0000_PUBLIC.json','1b51c51f450a0c4acea6c8b20750aa0a9dbf89762d505b797952dc96c160caab'),
'world1':('/home/qian-qi/work/wsp-fit53-b49-20261204-v1/native/reader-stage/inputs/world_0032_PUBLIC.json','16cf08ada19c85c54116326ec6492119b8e9704a67852dd6c14e31ee04c1ef2d'),
'reader':('/home/qian-qi/work/decentralized-audit-764c-ndu-retention-20261204-v1/native-v2/target/release/fit53-b49-native-reader','449a86b3614b6222f75219370a46efe484af1134a1ec22516a10ca333eb1e751')}
data={}
for name,(path,digest) in pins.items():
 raw=Path(path).read_bytes();assert sha(raw)==digest,name;data[name]=raw
request={'original_json':data['original'].decode(),'expected_original_sha256':pins['original'][1],'candidate_json':candidate.decode(),'expected_candidate_sha256':sha(candidate),'worlds':[{'public_json':data[name].decode(),'expected_public_sha256':pins[name][1]} for name in ('world0','world1')]}
raw=json.dumps(request,separators=(',',':'),sort_keys=True).encode()
(root/'REQUEST.json').write_bytes(raw)
t0=time.perf_counter()
run=subprocess.run([pins['reader'][0]],input=raw,capture_output=True,timeout=45)
elapsed=time.perf_counter()-t0
(root/'response.json.gz').write_bytes(gzip.compress(run.stdout,mtime=0))
(root/'stderr').write_bytes(run.stderr)
record={'schema':'hepta.ndu-two-law-native-execution.v1','exit_code':run.returncode,'wall_seconds':elapsed,'request_sha256':sha(raw),'candidate_sha256':sha(candidate),'response_sha256':sha(run.stdout),'response_bytes':len(run.stdout),'response_gzip_sha256':sha((root/'response.json.gz').read_bytes()),'source_pins':pins,'model_calls':1,'native_process_invocations':1,'binary_sha256':pins['reader'][1],'training_steps':0,'production_adoption':False}
assert run.returncode==0
r=json.loads(run.stdout)
assert r['candidate_sha256']==sha(candidate)
record['world_states']=[len(x['rows']) for x in r['worlds']]
record['native_reported_wall_seconds']=r['wall_seconds']
record['linear_quality_accepted']=r['cohort_quality']['accepted']
record['input_unchanged']=all(Path(path).read_bytes()==data[name] for name,(path,digest) in pins.items())
assert record['input_unchanged']
(root/'EXECUTION.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
print(json.dumps(record,sort_keys=True))
