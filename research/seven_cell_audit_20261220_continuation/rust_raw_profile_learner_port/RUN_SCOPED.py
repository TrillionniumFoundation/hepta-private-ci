import hashlib,json,os,pathlib,resource,shutil,subprocess,sys,time
root=pathlib.Path(sys.argv[1]);label=sys.argv[2];mode=sys.argv[3]
filters={
 'export':['cell_head_training::tests::compatibility::export_original_raw_files','--','--ignored','--exact','--nocapture','--test-threads=1'],
 'legacy':['cell_head_training::tests::compatibility::cold_read_original_raw_files','--','--ignored','--exact','--nocapture','--test-threads=1'],
 'gates':['cell_head_training::tests::','--','--nocapture','--test-threads=1']}
assert mode in filters
manifest=json.loads((root/'SOURCE_MANIFEST.json').read_text())
for name,pin in manifest['files'].items():
 raw=(root/name).read_bytes()
 assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'],name
out=root/'evidence'/label;out.mkdir(parents=True,exist_ok=False)
shutil.copyfile(root/'SOURCE_MANIFEST.json',out/'SOURCE_MANIFEST.json')
env=dict(os.environ);env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
env['HEPTA_RAW_PROFILE_FIXTURE_ROOT']='/home/qian-qi/hepta-seven-cell-4f93-a4a-baseline/legacy_bytes_v1'
command=['/home/qian-qi/.cargo/bin/just','test']+filters[mode]
started=time.monotonic()
p=subprocess.run(command,cwd=root,env=env,capture_output=True,text=True)
wall=time.monotonic()-started;usage=resource.getrusage(resource.RUSAGE_CHILDREN)
(out/'TEST_STDOUT.txt').write_text(p.stdout);(out/'TEST_STDERR.txt').write_text(p.stderr)
drift=[n for n,v in manifest['files'].items() if hashlib.sha256((root/n).read_bytes()).hexdigest()!=v['sha256']]
fixture=pathlib.Path(env['HEPTA_RAW_PROFILE_FIXTURE_ROOT'])
pins={q.relative_to(fixture).as_posix():{'bytes':q.stat().st_size,'sha256':hashlib.sha256(q.read_bytes()).hexdigest()} for q in sorted(fixture.rglob('*')) if q.is_file()} if fixture.exists() else {}
record={'mode':mode,'command':command,'exit_code':p.returncode,'wall_seconds':wall,
 'child_user_seconds':usage.ru_utime,'child_system_seconds':usage.ru_stime,'child_peak_rss_kib':usage.ru_maxrss,
 'source_manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest(),
 'source_changes':drift,'legacy_fixture_files':pins}
(out/'TEST_RESULT.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record));print(p.stdout);print(p.stderr)
sys.exit(p.returncode or bool(drift))
