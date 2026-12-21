import pathlib,json,hashlib,subprocess,os,sys,time,resource
root=pathlib.Path(sys.argv[1]);label=sys.argv[2];args=json.loads(sys.argv[3])
out=root/'evidence'/label;out.mkdir(parents=True,exist_ok=False)
manifest_bytes=(root/'SOURCE_MANIFEST.json').read_bytes();manifest=json.loads(manifest_bytes)
(out/'SOURCE_MANIFEST.json').write_bytes(manifest_bytes)
def pins():
 return {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in manifest['files']}
before=pins()
assert all(before[n]==v['sha256'] for n,v in manifest['files'].items()),'source changed before execution'
env=os.environ.copy();env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
env['CARGO_BUILD_JOBS']='2';env['CARGO_TARGET_DIR']=str(root/'target')
env['HEPTA_TEMPORAL_FIXTURE_ROOT']=str(out/'retained')
env['HEPTA_TEMPORAL_COLD_ROOT']=str(root/'evidence/durable_round2/retained')
input_manifest=(root/'evidence/durable_round2/RETAINED_MANIFEST.json').read_bytes()
input_pins=json.loads(input_manifest)['files']
def retained_pins():
 return {name:hashlib.sha256((pathlib.Path(env['HEPTA_TEMPORAL_COLD_ROOT'])/name).read_bytes()).hexdigest() for name in input_pins}
retained_before=retained_pins()
assert all(retained_before[n]==p['sha256'] for n,p in input_pins.items())
(out/'INPUT_RETAINED_MANIFEST.json').write_bytes(input_manifest)
env['HEPTA_RAW_PROFILE_FIXTURE_ROOT']='/home/qian-qi/hepta-seven-cell-4f93-a4a-baseline/legacy_bytes_v1'
cmd=['/home/qian-qi/.cargo/bin/just','test']+args
a=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic()
run=subprocess.run(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
wall=time.monotonic()-start;b=resource.getrusage(resource.RUSAGE_CHILDREN)
(out/'TEST_STDOUT.txt').write_bytes(run.stdout);(out/'TEST_STDERR.txt').write_bytes(run.stderr)
after=pins();drift=[n for n in before if before[n]!=after[n]]
fixture=pathlib.Path(env['HEPTA_RAW_PROFILE_FIXTURE_ROOT'])
legacy={str(p.relative_to(fixture)):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(fixture.rglob('*')) if p.is_file()}
result={'schema':'hepta.a4b.scoped-test.v1','label':label,'command':cmd,'cwd':str(root),'exit_code':run.returncode,'wall_seconds':wall,'child_user_seconds':b.ru_utime-a.ru_utime,'child_system_seconds':b.ru_stime-a.ru_stime,'child_max_rss_kib':b.ru_maxrss,'source_manifest_sha256':hashlib.sha256(manifest_bytes).hexdigest(),'source_changes':drift,'legacy_fixture_files':legacy,'tests_rerun_after_fmt':False}
retained={str(p.relative_to(out/'retained')):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted((out/'retained').rglob('*')) if p.is_file()}
(out/'RETAINED_MANIFEST.json').write_text(json.dumps({'schema':'hepta.temporal.controlled-bytes.v1','files':retained},indent=2)+'\n')
result['retained_files']=len(retained)
result['retained_manifest_sha256']=hashlib.sha256((out/'RETAINED_MANIFEST.json').read_bytes()).hexdigest()
retained_after=retained_pins()
retained_drift=[n for n in retained_before if retained_before[n]!=retained_after[n]]
result['retained_input_files']=len(input_pins)
result['retained_input_manifest_sha256']=hashlib.sha256(input_manifest).hexdigest()
result['retained_input_changes']=retained_drift
(out/'TEST_RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result));print(run.stdout.decode(errors='replace'));print(run.stderr.decode(errors='replace'),file=sys.stderr)
sys.exit(run.returncode or bool(drift) or bool(retained_drift))
