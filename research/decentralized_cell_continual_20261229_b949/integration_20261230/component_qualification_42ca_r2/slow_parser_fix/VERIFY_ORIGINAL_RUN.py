from pathlib import Path
import hashlib,json,sys
r=Path('/home/agent/hepta-component-slow-parser-b949'); o=r/'offline-run-1'; raw=o/'original_raw'
c=json.loads((o/'RESULT.json').read_text()); assert c['returncode']==0 and c['observed_top_level_tests']==12
for x in c['source_after']: assert hashlib.sha256((r/'source'/x['path']).read_bytes()).hexdigest()==x['sha256']
def ids(): return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in raw.iterdir()}
assert ids()==c['original_members_before']
sys.path.insert(0,str(r/'source/scripts'))
import hepta_cell_components_ubuntu_qualification as q
def read(n): return json.loads((raw/n).read_text())
s,t=read('SOURCE.json'),read('SUMMARY.json')
assert s['source']=={'commit':'3a173352f87f8c5bde268c4adddf4d8c456e1ac0','dirty':False,'parents':['42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c'],'tree':'8b2fc8c44d1fe161b3472f8475dee3c183733fb6'}
assert s['run_id']=='52898434824' and s['run_attempt']=='1'
assert t['status']=='failed_or_incomplete' and t['admissions']['postprocess']=={}
assert t['after_head_identity']==s['source'] and t['locks_before']==t['locks_after']==s['locks']
assert not t['derivative_identity']['changed_files'] and not t['derivative_identity']['untracked_files'] and not (raw/'POSTPROCESS.patch').read_bytes()
cli,after=read('CLI_BINARY.json'),read('CLI_AFTER_ADOPTION.json')
assert cli['status']=='admitted' and cli['source']==s['source'] and cli['cargo_lock']==s['locks']['codex-rs/Cargo.lock']
assert after=={'unchanged':True,'binary':cli['binary']}
assert cli['binary']['bytes']==563576608 and cli['binary']['sha256']=='5227a3ea2903418f6ca91560ff7cb58ff42c811c05a99a37b5ad831a70961f6f'
a={}
for stage in q.plan(Path(s['binary'])):
 n,cmd,m=stage; x=read(n+'.json'); assert x['run_id']=='52898434824' and x['run_attempt']=='1' and q.full.passed(x,stage,s['source'])
 b=(raw/x['log_file']).read_bytes(); assert len(b)==x['log_bytes'] and hashlib.sha256(b).hexdigest()==x['log_sha256']
 if m:
  e=q.CLIENT_TESTS if n.startswith('01') else q.ADOPTION_TESTS; binary='codex-app-server-client' if n.startswith('01') else 'codex-hepta-agentd::native_q24_encoder'
  cases=q.named_cases(raw,x,binary,e); assert cases['passed'] and x['observed_passed_tests']==len(e); a[n]=cases
 else: a[n]={'original_build_admitted':True,'test_count':0}
assert ids()==c['original_members_before']
p={'schema':'hepta.original-component-run-posthoc-validation.v1','validator_source':'3efcbf26fd63118cb5c17da077fc4d1a941bbb32','original_evidence_commit':'3092ee073b4cf15bfeff5141843f5c4efdf26e4c','original_source':s['source'],'original_run_id':52898434824,'original_job_id':163767088104,'original_github_conclusion':'failure','posthoc_component_admissions':a,'actual_rust_tests_admitted':7,'original_cli_identity':cli,'original_after_cli':after,'original_result_rewritten':False,'new_rust_executions':0,'new_cli_builds':0,'postprocess_executed':False,'original_files_unchanged':True}
f=o/'POSTHOC_VALIDATION.json'; f.write_text(json.dumps(p,indent=2)+'\n'); b=f.read_bytes()
print(json.dumps({'posthoc':p,'path':f.name,'content':b.decode(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}))
