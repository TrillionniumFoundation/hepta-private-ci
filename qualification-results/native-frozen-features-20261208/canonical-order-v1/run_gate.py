from pathlib import Path
import zlib,base64,json,hashlib,subprocess,os,time,sys,re
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v2')
prior=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-registered-learning-core-20261208-v6')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-canonical-decision-gate-20261208-v1')
package=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-recovery/canonical-decision-6cb367e-source.json.zlib').read_bytes()
assert hashlib.sha256(package).hexdigest()=='206549b806efe0ada6460265f106d5fd594b6330b5000ea1e2acf46d34a7bfc4'
raw=zlib.decompress(package)
assert hashlib.sha256(raw).hexdigest()=='16b04bc5fca86e561d4b9a3f9b5c5b4d436c8f924ad02b7ad8e0dbcbef61cbbb'
config=json.loads(raw)
assert config['source']=='6cb367e72dec0074609503cd25917f3b8539ee5f'
original=(prior/'SOURCE-AFTER.json').read_bytes()
assert hashlib.sha256(original).hexdigest()==config['base_manifest_sha256']
old=json.loads(original);assert len(old)==10812 and not os.path.lexists(out)
for name,digest in old.items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
prepared=[]
for item in config['files']:
 path=root/item['path'];assert old[item['path']]==item['previous_sha256']
 data=base64.b64decode(item['data_base64'],validate=True)
 assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256']
 prepared.append((path,data));old[item['path']]=item['sha256']
assert len(prepared)==3
out.mkdir(mode=0o700);(out/'SYNC-COMPLETE.json').write_bytes(raw)
for path,data in prepared:path.write_bytes(data)
def snapshot():return {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in sorted(old)}
before=snapshot();assert before==old
(out/'SOURCE-BEFORE.json').write_text(json.dumps(before,sort_keys=True,indent=2)+'\n')
required='fixed_program_plan_binds_complete_feature_basis_request_and_private_implementation'
argv=['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','--lib','-E','test('+required+')','--test-threads','1','--retries','0','--success-output','immediate']
env=os.environ.copy();env.update(PATH='/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR='/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target',CARGO_TERM_COLOR='never',NO_COLOR='1')
intent={'schema':'hepta.native-canonical-decision-regression.v1','source_commit':config['source'],'base_source':config['base_source'],'source_files':len(before),'source_sync_sha256':hashlib.sha256(raw).hexdigest(),'argv':argv,'original_second_normal_failure_preserved':True,'actual_native_ledger_append_and_normalized_record':True,'only_canonical_stored_order_accepted':True,'original_signatures_support_ids_selected_action_and_propensity_checks_unchanged':True,'production_limits_unchanged':True,'automatic_retries':0,'actual_forwards':0,'actual_fits':0,'independent_science_n':0,'adoption':'NO_ADOPTION','postfix_started':False}
(out/'INTENT.json').write_text(json.dumps(intent,sort_keys=True,indent=2)+'\n')
print(json.dumps({'phase':'SOURCE_FROZEN_TARGETED_APPEND_REGRESSION','source_commit':config['source'],'source_files':len(before)}),flush=True)
began=time.perf_counter_ns()
with (out/'TEST.stdout').open('xb') as stdout,(out/'TEST.stderr').open('xb') as stderr:
 result=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=stdout,stderr=stderr)
elapsed=time.perf_counter_ns()-began
after=snapshot();(out/'SOURCE-AFTER.json').write_text(json.dumps(after,sort_keys=True,indent=2)+'\n')
log=(out/'TEST.stderr').read_text(errors='replace')+(out/'TEST.stdout').read_text(errors='replace')
summaries=re.findall(r'Summary[^\n]*',log)
count=re.findall(r'Summary[^\n]*?([0-9]+) tests run',log)
count=int(count[-1]) if count else None
seen=any('PASS' in line and line.rstrip().endswith(required) for line in log.splitlines())
passed=result.returncode==0 and before==after and count==1 and seen
report={'intent':intent,'returncode':result.returncode,'wall_ns':elapsed,'source_unchanged':before==after,'executed_tests':count,'required_test_passed':seen,'summary':summaries,'tests_after_fix_or_fmt':0,'result':'PASS' if passed else 'FAILED_OR_MISSING_COVERAGE','logs':{name:{'bytes':(out/name).stat().st_size,'sha256':hashlib.sha256((out/name).read_bytes()).hexdigest()} for name in ['TEST.stdout','TEST.stderr']}}
(out/'RESULT.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
print(json.dumps(report),flush=True);sys.exit(0 if passed else 1)
