import hashlib,json,os,pathlib,resource,subprocess,sys,time
root=pathlib.Path(sys.argv[1])
m=json.loads((root/'SOURCE_MANIFEST.json').read_text())
for name,entry in m['files'].items():
 raw=(root/name).read_bytes()
 assert len(raw)==entry['bytes'] and hashlib.sha256(raw).hexdigest()==entry['sha256'],name
env=dict(os.environ)
env['PATH']='/home/qian-qi/.cargo/bin:'+env.get('PATH','')
started=time.monotonic()
p=subprocess.run(['/home/qian-qi/.cargo/bin/just','test'],cwd=root,env=env,capture_output=True,text=True)
wall=time.monotonic()-started
usage=resource.getrusage(resource.RUSAGE_CHILDREN)
(root/'TEST_STDOUT.txt').write_text(p.stdout)
(root/'TEST_STDERR.txt').write_text(p.stderr)
changed=[name for name,entry in m['files'].items() if hashlib.sha256((root/name).read_bytes()).hexdigest()!=entry['sha256']]
report={'exit_code':p.returncode,'wall_seconds':wall,'child_user_seconds':usage.ru_utime,'child_system_seconds':usage.ru_stime,'child_peak_rss_kib':usage.ru_maxrss,'source_changes':changed,'source_manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest(),'cargo_lock_sha256':hashlib.sha256((root/'Cargo.lock').read_bytes()).hexdigest()}
(root/'TEST_RESULT.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
print(p.stdout)
print(p.stderr)
sys.exit(p.returncode or bool(changed))
