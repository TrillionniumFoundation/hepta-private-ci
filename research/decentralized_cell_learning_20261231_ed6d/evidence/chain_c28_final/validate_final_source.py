from pathlib import Path
import subprocess,os,time,json,hashlib,datetime,re
root=Path('/home/qian-qi/work/chain-checkpoint-c28-final-ed6d')
ev=root.parent/'chain-checkpoint-c28-final-ed6d-evidence'
source=json.loads((ev/'source-commit.json').read_text()); head=source['sha']
env=os.environ.copy()
env['CARGO_TARGET_DIR']='/home/qian-qi/work/chain-checkpoint-c28-final-ed6d-target'
env['PYTHONDONTWRITEBYTECODE']='1'
def git(*args):return subprocess.check_output(['git',*args],cwd=root)
assert git('rev-parse','HEAD').decode().strip()==head
assert not git('status','--porcelain')
assert not (ev/'source-validation.json').exists(), 'Do not duplicate the exact-source verification'
rows=[]
commands=[
('source-dev-preflight',['bash','scripts/project-preflight.sh','--dev'],root),
('source-cargo-version',['/home/qian-qi/.cargo/bin/cargo','--version'],root/'trillionnium'),
('source-rustc-version',['/home/qian-qi/.cargo/bin/rustc','--version'],root/'trillionnium'),
('source-crate-tests',['/home/qian-qi/.cargo/bin/cargo','test','--locked','-p','trnm-checkpoint-store'],root/'trillionnium'),
('source-fmt',['/home/qian-qi/.cargo/bin/cargo','fmt','--check','-p','trnm-checkpoint-store'],root/'trillionnium'),
('source-clippy',['/home/qian-qi/.cargo/bin/cargo','clippy','--locked','-p','trnm-checkpoint-store','--all-targets','--all-features','--','-D','warnings'],root/'trillionnium'),
('source-cargo-metadata',['/home/qian-qi/.cargo/bin/cargo','metadata','--locked','--format-version','1','--no-deps'],root/'trillionnium'),
('source-v28-negative-controls',['/usr/bin/python3','-B','-m','unittest','test_pq_current_source_successor_v28','-v'],root/'scripts/ci'),
('source-boundary-negative-controls',['/usr/bin/python3','-B','scripts/ci/test_project_boundary.py'],root),
('source-diff-check',['git','diff','--check',source['parents'][0],head],root)]
for name,argv,cwd in commands:
 assert git('rev-parse','HEAD').decode().strip()==head
 assert not git('status','--porcelain')
 started=datetime.datetime.now(datetime.timezone.utc).isoformat();t=time.monotonic()
 print(json.dumps({'started':name,'tested_source_commit':head,'started_utc':started}),flush=True)
 logfile=ev/(name+'.log')
 with logfile.open('wb') as out:p=subprocess.run(argv,cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT)
 raw=logfile.read_bytes();text=raw.decode(errors='replace')
 counts=[tuple(map(int,m)) for m in re.findall(r'test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;',text)]
 row={'name':name,'argv':argv,'cwd':str(cwd),'returncode':p.returncode,
      'duration_seconds':time.monotonic()-t,'started_utc':started,
      'tested_source_commit':head,'tested_source_tree':source['tree'],
      'log_sha256':hashlib.sha256(raw).hexdigest(),'log_path':str(logfile),
      'log_bytes':len(raw),'log_format':'combined stdout/stderr in actual pipe order',
      'rust_harness_counts':{'passed':sum(m[0] for m in counts),'failed':sum(m[1] for m in counts),'ignored':sum(m[2] for m in counts)},
      'standalone_fork_pass_markers':text.count('fork_drop_owner: PASS'),
      'python_unittest_counts':re.findall(r'Ran (\d+) tests?',text)}
 rows.append(row);(ev/'source-validation.json').write_text(json.dumps(rows,indent=2,sort_keys=True)+'\n')
 print(json.dumps({**row,'tail':text[-1800:] if name!='source-cargo-metadata' else 'Full locked Cargo graph JSON retained.'}),flush=True)
 if p.returncode:raise SystemExit(p.returncode)
assert not git('status','--porcelain')
print(json.dumps({'complete':True,'source_commit':head,'clean_tracked_inputs':True,'whole_crate_invocations':1}),flush=True)
