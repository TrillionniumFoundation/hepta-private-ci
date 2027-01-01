#!/usr/bin/env python3
from pathlib import Path
import subprocess,json,hashlib,os,time,datetime,re
ROOT=Path('/home/qian-qi/work/chain-journal-diagnostic-ed6d')
EVIDENCE=Path('/home/qian-qi/work/chain-journal-diagnostic-ed6d-evidence/candidate_fix')
env=os.environ.copy()
env['RUSTUP_TOOLCHAIN']='1.95.0'
env['CARGO_TARGET_DIR']='/home/qian-qi/work/chain-journal-diagnostic-ed6d-target'
manifest=json.loads((EVIDENCE/'CANDIDATE_SOURCES.json').read_text())
for item in manifest['files']:
 if hashlib.sha256((ROOT/item['path']).read_bytes()).hexdigest()!=item['sha256']:
  raise RuntimeError('Candidate source changed: '+item['path'])
cargo='/home/qian-qi/.cargo/bin/cargo'
commands=[
('preflight-guarded',['bash','scripts/project-preflight.sh'],ROOT),
('targeted-alias-after',[cargo,'test','--locked','-p','trnm-checkpoint-store','--lib','tests::authority_drop_releases_namespace_with_retained_descriptor_alias','--','--exact'],ROOT/'trillionnium'),
('targeted-fork-after',[cargo,'test','--locked','-p','trnm-checkpoint-store','--test','fork_drop_owner'],ROOT/'trillionnium'),
('crate-after-01',[cargo,'test','--locked','-p','trnm-checkpoint-store'],ROOT/'trillionnium'),
('crate-after-02',[cargo,'test','--locked','-p','trnm-checkpoint-store'],ROOT/'trillionnium'),
('strict-clippy',[cargo,'clippy','--locked','-p','trnm-checkpoint-store','--all-targets','--all-features','--','-D','warnings'],ROOT/'trillionnium'),
('final-format',[cargo,'fmt','--check','-p','trnm-checkpoint-store'],ROOT/'trillionnium'),
('final-diff-check',['git','diff','--check'],ROOT)]
receipt={'base_source_commit':'b0e4002dcdc7274b67ccb2c98a410d47d1390f75','source_state':'uncommitted guarded candidate recorded in CANDIDATE_SOURCES.json','whole_crate_invocation_cap_here':2,'third_whole_crate_invocation_reserved_for':'chain_audit exact committed integration source','commands':[]}
for name,args,cwd in commands:
 begin=time.monotonic();started=datetime.datetime.now(datetime.timezone.utc).isoformat()
 p=subprocess.run(args,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120)
 raw=p.stdout;text=raw.decode(errors='replace');path=EVIDENCE/(name+'.log');path.write_bytes(raw)
 counts=[tuple(map(int,m)) for m in re.findall(r'test result: \w+\. (\d+) passed; (\d+) failed; (\d+) ignored;',text)]
 item={'name':name,'argv':args,'cwd':str(cwd),'start_utc':started,'elapsed_wall_seconds':time.monotonic()-begin,'exit_code':p.returncode,'log_bytes':len(raw),'log_sha256':hashlib.sha256(raw).hexdigest(),'rust_harness_counts':{'passed':sum(x[0] for x in counts),'failed':sum(x[1] for x in counts),'ignored':sum(x[2] for x in counts)},'standalone_fork_probe_pass_markers':text.count('fork_drop_owner: PASS')}
 receipt['commands'].append(item)
 (EVIDENCE/'GUARDED_VERIFICATION.json').write_text(json.dumps(receipt,indent=2)+'\n')
 print(json.dumps(item),flush=True)
 if p.returncode:
  print(text,flush=True)
  raise RuntimeError('Verification stopped at '+name)
receipt['status']='PASS_FOR_RECORDED_CANDIDATE'
receipt['whole_crate_invocations_completed']=2
(EVIDENCE/'GUARDED_VERIFICATION.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({'status':receipt['status'],'whole_crate_invocations_completed':2,'third_reserved':True}),flush=True)
