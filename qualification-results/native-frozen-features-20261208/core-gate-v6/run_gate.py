from pathlib import Path
import zlib,base64,json,hashlib,subprocess,os,time,sys,re
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v2')
prior=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-registered-learning-core-20261208-v5')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-registered-learning-core-20261208-v6')
package=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-recovery/registered-core-v6-source.json.zlib').read_bytes()
assert hashlib.sha256(package).hexdigest()=='8ba688bd8bcd894709bb8cfed8aa69db48c1aeb44ecb1d03a03c1146546fc5e4'
raw=zlib.decompress(package)
assert hashlib.sha256(raw).hexdigest()=='7abad648ac742e93e4ddf653752f3abf53edb8fb0d64f69e61c54f2a3afacfda'
config=json.loads(raw)
assert config['source_commit']=='fe353a55cf4aa99c64654444a5f34042e1c1f996'
original=(prior/'SOURCE-AFTER.json').read_bytes()
assert hashlib.sha256(original).hexdigest()=='756baa6af770fd9b2fa290a85ed2856b42cc5f9fb4218f05ecc9bcb05338ad2d'
old=json.loads(original);assert not out.exists()
for n,d in old.items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==d,n
prepared=[]
for x in config['files']:
 p=root/x['name']
 if x['pre'] is None:assert not os.path.lexists(p),x['name']
 else:assert x['name'] in old and hashlib.sha256(p.read_bytes()).hexdigest()==x['pre'],x['name']
 b=base64.b64decode(x['data_base64']);assert len(b)==x['size'] and hashlib.sha256(b).hexdigest()==x['post']
 prepared.append((p,b));old[x['name']]=x['post']
out.mkdir(mode=0o700);(out/'SYNC-COMPLETE.json').write_bytes(raw)
for p,b in prepared:
 p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
names=sorted(old)
def snapshot():return {n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in names}
before=snapshot();assert before==old
(out/'SOURCE-BEFORE.json').write_text(json.dumps(before,sort_keys=True,indent=2)+'\n')
env=os.environ.copy();env.update(PATH='/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR='/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target',CARGO_TERM_COLOR='never',NO_COLOR='1')
argv=['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','-p','codex-hepta-intelligence-eval','--test-threads','2','--retries','0','--success-output','immediate']
intent={'schema':'hepta.native-registered-learning-core-gate.v6','source_commit':config['source_commit'],'source_sync_sha256':hashlib.sha256(raw).hexdigest(),'source_files':len(names),'argv':argv,'production_clock_or_deadline_changes':False,'automatic_retries':0,'new_independent_scientific_cohorts':0,'unit_fixture_work_remains_in_original_test_logs':True,'adoption':'NO_ADOPTION','postfix':'not started; opt-in normal and Tool integration remain in this test phase','previous_aggregate_shadow_timeout_preserved':True,'shadow_cases':'all original three complete cases, now independent 60-second test harnesses','normal_original_parse_failure_preserved':True,'previous_core_compile_failure':{'source':'f63fbb340b28a8c61337f27373fb20cf125f5821','errors':'four E0308 in Tool fixture IO wrappers','executed_tests':0,'original_retained':True}}
(out/'INTENT.json').write_text(json.dumps(intent,sort_keys=True,indent=2)+'\n');print(json.dumps({'phase':'SOURCE_FROZEN','source_commit':config['source_commit'],'files':len(names),'argv':argv}),flush=True)
began=time.perf_counter_ns()
with (out/'TEST.stdout').open('xb') as so,(out/'TEST.stderr').open('xb') as se:
 p=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=so,stderr=se)
elapsed=time.perf_counter_ns()-began
after=snapshot();(out/'SOURCE-AFTER.json').write_text(json.dumps(after,sort_keys=True,indent=2)+'\n')
log=(out/'TEST.stderr').read_text(errors='replace')+(out/'TEST.stdout').read_text(errors='replace')
summaries=re.findall(r'Summary[^\n]*',log)
counts=re.findall(r'Summary[^\n]*?([0-9]+) tests run',log)
count=int(counts[-1]) if counts else None
required=['original_training_decimal_commands_decode_without_tagged_float_buffering','numeric_command_decoder_retains_duplicate_unknown_and_type_refusals','actual_signature_survives_post_signature_custody_failure_without_resigning_partial_operation','ranking_numerical_entry_rejects_rebound_scope_and_retains_return_across_real_revocation','complete_empty_root_recovers_and_cannot_import_rehashed_trained_state','original_owner_shadow_requires_exact_lineage_selector_activation_and_current_sources','original_owner_shadow_replay_withdrawal_preserves_history_and_closes_use','original_owner_shadow_inherited_dataset_withdrawal_closes_use']
checks={name:bool(re.search(r'PASS[^\n]*'+re.escape(name),log)) for name in required}
passed=p.returncode==0 and before==after and (count or 0)>=454 and all(checks.values())
report={'intent':intent,'returncode':p.returncode,'wall_ns':elapsed,'source_unchanged':before==after,'executed_tests':count,'summary':summaries,'required_tests':checks,'test_pass':passed,'postfix_complete':False,'tests_after_fix_or_fmt':0,'logs':{n:{'bytes':(out/n).stat().st_size,'sha256':hashlib.sha256((out/n).read_bytes()).hexdigest()} for n in ['TEST.stdout','TEST.stderr']},'result':'TEST_PASS_POSTFIX_PENDING' if passed else 'FAILED'}
(out/'RESULT.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n');print(json.dumps(report),flush=True);sys.exit(0 if passed else 1)
