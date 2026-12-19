import os,json,hashlib,subprocess,shutil,time,gzip
from pathlib import Path
os.umask(0o077)
root=Path('/home/qian-qi/work/decentralized-audit-764c-ndu-retention-20261204-v1')
stage=root/'native-v2';stage.mkdir(exist_ok=False)
source=Path('/home/qian-qi/work/wsp-fit53-b49-20261204-v1/native/reader-stage/reader')
reader=stage/'reader';reader.mkdir()
sha=lambda x:hashlib.sha256(x).hexdigest()
files=['Cargo.toml','Cargo.lock']+[str(p.relative_to(source)) for p in (source/'src').rglob('*') if p.is_file()]
sources={}
for name in files:
 raw=(source/name).read_bytes();out=reader/name;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(raw)
 sources[name]={'sha256':sha(raw),'bytes':len(raw)}
identity=json.loads((reader/'src/SOURCE_IDENTITY.json').read_text())
for name,pin in identity['actual_core_files'].items():
 assert sources['src/core/'+name]==pin,name
assert sources['src/main.rs']['sha256']==identity['reader_main_sha256']
(root/'NATIVE_BUILD_SOURCE.json').write_text(json.dumps(sources,indent=2,sort_keys=True)+'\n')
steps=[]
env=os.environ.copy();env['CARGO_BUILD_JOBS']='1';env['CARGO_TARGET_DIR']=str(stage/'target')
for label,args in [('rustc',['/home/qian-qi/.cargo/bin/rustc','+1.95.0','--version','--verbose']),('build',['/home/qian-qi/.cargo/bin/cargo','+1.95.0','build','--release','--locked','--offline','--jobs','1'])]:
 t=time.perf_counter();r=subprocess.run(args,cwd=reader,env=env,capture_output=True,timeout=180)
 (stage/(label+'.stdout')).write_bytes(r.stdout);(stage/(label+'.stderr')).write_bytes(r.stderr)
 steps.append({'stage':label,'args':args,'exit_code':r.returncode,'wall_seconds':time.perf_counter()-t,'stdout_sha256':sha(r.stdout),'stderr_sha256':sha(r.stderr)})
 assert r.returncode==0,(label,r.stderr.decode()[-2000:])
candidate=(root/'CANDIDATE.json').read_bytes()
assert sha(candidate)=='78de5a8e2d3ff38a5e75b53039804c54deeb788c3a095824061dae317d867695'
pins={'original':('BASELINE_MODEL.json','d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c'),'world0':('world_0000_PUBLIC.json','1b51c51f450a0c4acea6c8b20750aa0a9dbf89762d505b797952dc96c160caab'),'world1':('world_0032_PUBLIC.json','16cf08ada19c85c54116326ec6492119b8e9704a67852dd6c14e31ee04c1ef2d')}
data={}
for name,(file,digest) in pins.items():
 raw=(source.parent/'inputs'/file).read_bytes();assert sha(raw)==digest;data[name]=raw
request={'original_json':data['original'].decode(),'expected_original_sha256':pins['original'][1],'candidate_json':candidate.decode(),'expected_candidate_sha256':sha(candidate),'worlds':[{'public_json':data[name].decode(),'expected_public_sha256':pins[name][1]} for name in ('world0','world1')]}
raw=json.dumps(request,separators=(',',':'),sort_keys=True).encode();(stage/'REQUEST.json').write_bytes(raw)
binary=stage/'target/release/fit53-b49-native-reader'
t=time.perf_counter();run=subprocess.run([str(binary)],input=raw,capture_output=True,timeout=45);elapsed=time.perf_counter()-t
(stage/'response.json.gz').write_bytes(gzip.compress(run.stdout,mtime=0));(stage/'stderr').write_bytes(run.stderr)
record={'schema':'hepta.ndu-retention-native-execution.v2','exit_code':run.returncode,'wall_seconds':elapsed,'request_sha256':sha(raw),'candidate_sha256':sha(candidate),'response_sha256':sha(run.stdout),'response_bytes':len(run.stdout),'response_gzip_sha256':sha((stage/'response.json.gz').read_bytes()),'binary_sha256':sha(binary.read_bytes()),'build_steps':steps,'native_process_invocations':1,'training_steps':0,'production_adoption':False,'prior_failed_attempt':'v1 missing historical compiled executable; no model executed'}
assert run.returncode==0,run.stderr.decode()
r=json.loads(run.stdout);assert r['candidate_sha256']==sha(candidate) and r['source_identity']==identity
record['world_states']=[len(x['rows']) for x in r['worlds']]
record['native_reported_wall_seconds']=r['wall_seconds'];record['linear_quality_accepted']=r['cohort_quality']['accepted']
record['input_unchanged']=all((source.parent/'inputs'/file).read_bytes()==data[name] for name,(file,digest) in pins.items())
assert record['input_unchanged']
record['source_unchanged']=all(sha((source/name).read_bytes())==pin['sha256'] for name,pin in sources.items())
assert record['source_unchanged']
(stage/'EXECUTION.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
print(json.dumps(record,sort_keys=True))

