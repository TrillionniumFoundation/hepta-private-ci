from pathlib import Path
import json,hashlib,os,time,subprocess,sys
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v2')
core=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-registered-learning-core-20261208-v6')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-normal-fresh-readout-20261208-v4')
config_path=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-recovery/normal-readout-v4-config.json')
config_sha='08c91941a20986928c775f642b5ba9182c2ac968def1bac28912f130e140c03e'
base_source='fe353a55cf4aa99c64654444a5f34042e1c1f996'
source='6cb367e72dec0074609503cd25917f3b8539ee5f'
original_core=(core/'RESULT.json').read_bytes()
assert hashlib.sha256(original_core).hexdigest()=='c0991eb71f345b2288e0028fb17a546dabae7436176287caf63e8687cf07bfc0'
cr=json.loads(original_core)
assert cr['source_unchanged'] and cr['intent']['source_commit']==base_source
assert cr['returncode']==0 and cr['executed_tests']==645 and cr['result']=='FAILED'
parser=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-cli-parser-20261208-v1/RESULT.json').read_bytes()
assert hashlib.sha256(parser).hexdigest()=='e5b150427969445ccc73a822e88df96e66aa471094b34c56e64e64bf39c5cb70'
pr=json.loads(parser);assert pr['result']=='PASS' and pr['source_unchanged'] and pr['intent']['source_commit']==base_source and all(pr['required_tests'].values())
for name,passed in cr['required_tests'].items():
 assert passed or (name in pr['required_tests'] and pr['required_tests'][name]),name
canonical=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-canonical-decision-gate-20261208-v1')
reconciled=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-canonical-decision-coverage-reconciliation-20261208-v1')
canonical_raw=(canonical/'RESULT.json').read_bytes()
assert hashlib.sha256(canonical_raw).hexdigest()=='df869bf9544ee792b79ca1389f20cd028e5e5b010f3c07223ebe8777dc3d9744'
cg=json.loads(canonical_raw)
assert cg['intent']['source_commit']==source and cg['returncode']==0 and cg['source_unchanged'] and cg['required_test_passed']
assert cg['result']=='FAILED_OR_MISSING_COVERAGE' and cg['executed_tests'] is None
coverage_raw=(reconciled/'RESULT.json').read_bytes()
assert hashlib.sha256(coverage_raw).hexdigest()=='ef6aa1c92a97c8829ea4bf41d90fda5a5fcb6f4b4b806fed2a7ffe207be9bdd7'
coverage=json.loads(coverage_raw)
assert coverage['status']=='ACTUAL_SINGLE_TEST_PASS_FROM_COMPLETE_ORIGINAL_LOG' and coverage['actual_passed_tests']==1 and coverage['new_tests']==0
before_raw=(canonical/'SOURCE-BEFORE.json').read_bytes()
assert before_raw==(canonical/'SOURCE-AFTER.json').read_bytes()
assert hashlib.sha256(before_raw).hexdigest()=='cf80270d593ca7ea3cd63991dadadacf59c0773d2c574f92ce31ec43a6599460'
pins=json.loads(before_raw)
assert len(pins)==10812
for n,d in pins.items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==d,n
config_raw=config_path.read_bytes();assert hashlib.sha256(config_raw).hexdigest()==config_sha
config=json.loads(config_raw);execution=Path(config['output'])
assert not os.path.lexists(out) and not os.path.lexists(execution)
assert config['namespace'].startswith('research:')
assert config['program']['memory']['lifetime_ms']==600000
assert config['namespace']=='research:ca1a-normal-fresh-readout-20261208-v3'
out.mkdir(mode=0o700)
env=os.environ.copy()
env.update(PATH='/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR='/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target',CARGO_TERM_COLOR='never',NO_COLOR='1',
 HEPTA_FRESH_READOUT_NATIVE_CONFIG=str(config_path),HEPTA_FRESH_READOUT_NATIVE_CONFIG_SHA256=config_sha,
 HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
argv=['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','--test','research_fresh_readout_entry','-E','test(=normal_entry_runs_fresh_native_bce_artifact_cold_and_next_task_shadow)','--run-ignored','only','--test-threads','1','--retries','0','--success-output','immediate']
intent={'schema':'hepta.actual-normal-fresh-readout-launch.v3','source_commit':source,'frozen_files':len(pins),'frozen_source_manifest_sha256':hashlib.sha256(before_raw).hexdigest(),'config_sha256':config_sha,'execution_directory':str(execution),'argv':argv,
'previous_launch_wrapper':{'job':'1a255e3b76e-e37d-1c7d5','state':'FAILED','error':'KeyError authority_lifetime_ms; before output or subprocess creation','forward_program_fit_calls':0},'previous_full_package_result':'645_PASS_WITH_ORIGINAL_MISSING_CLI_COVERAGE_FAILURE_RETAINED_AND_SEPARATE_TWO_CLI_TESTS_PASS','previous_actual_normal':{'job':'1a255e4191d-e37d-1c7de','result':'FAILED_TRAIN_PARSE','actual_qwen_forwards':2,'actual_prompt_tokens':313,'gradient_steps':0,'old_namespace_and_grants_reused':False,'original_tasks_and_costs_preserved':True},'previous_second_actual_normal':{'job':'1a2560a8ec2-e37d-1c9dc','result':'FAILED_NATIVE_CANONICAL_DECISION_JOIN','actual_qwen_forwards':2,'actual_prompt_tokens':313,'gradient_steps':0,'old_namespace_and_grants_reused':False,'original_tasks_and_costs_preserved':True},'canonical_regression':{'original_job':'1a2561e60d8-e37d-1cb07','actual_original_test_passed':1,'original_plural_only_count_failure_preserved':True,'complete_original_log_count_reconciled_without_new_test':True},'all_source_clock_lease_deadline_limits_unchanged':True,'automatic_retries':0,'maximum_new_qwen_forwards':4,'maximum_new_program_executions':2,'planned_gradient_steps':config['training']['steps'],'independent_science_n':0,'adoption':'NO_ADOPTION'}
(out/'INTENT.json').write_text(json.dumps(intent,indent=2,sort_keys=True)+'\n')
(out/'CONFIG-ORIGINAL.json').write_bytes(config_raw)
print(json.dumps({'phase':'UNIQUE_NORMAL_ENTRY_STARTED','source_commit':source,'config_sha256':config_sha,'execution_directory':str(execution)}),flush=True)
began=time.perf_counter_ns()
with (out/'TEST.stdout').open('xb') as so,(out/'TEST.stderr').open('xb') as se:
 p=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=so,stderr=se)
elapsed=time.perf_counter_ns()-began
after={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in pins}
(out/'SOURCE-AFTER.json').write_text(json.dumps(after,indent=2,sort_keys=True)+'\n')
originals={}
if execution.exists():
 for path in sorted(execution.rglob('*')):
  if path.is_file() and not path.is_symlink():
   b=path.read_bytes();originals[str(path.relative_to(execution))]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
(out/'EXECUTION-ORIGINAL-INDEX.json').write_text(json.dumps(originals,indent=2,sort_keys=True)+'\n')
actual=json.loads((execution/'RESULT.json').read_text()) if (execution/'RESULT.json').exists() else None
passed=p.returncode==0 and after==pins and actual is not None and actual.get('status')=='NATIVE_READOUT_CURRENT_SHADOW_MECHANISM_PASS'
report={'intent':intent,'returncode':p.returncode,'wall_ns':elapsed,'source_unchanged':after==pins,'result':'NATIVE_MECHANISM_PASS_NO_ADOPTION' if passed else 'FAILED_OR_PARTIAL_ORIGINALS_RETAINED',
'actual_result_present':actual is not None,'original_files':len(originals),'original_bytes':sum(x['bytes'] for x in originals.values()),
'logs':{n:{'bytes':(out/n).stat().st_size,'sha256':hashlib.sha256((out/n).read_bytes()).hexdigest()} for n in ['TEST.stdout','TEST.stderr']},'postfix_complete':False,'tests_after_fix_or_fmt':0}
(out/'RESULT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps(report),flush=True);sys.exit(0 if passed else 1)

