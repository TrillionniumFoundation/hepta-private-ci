from pathlib import Path
import json,hashlib,os,time,subprocess,re,sys
root=Path('/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-isolated-rust-v2')
core=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-registered-learning-core-20261208-v6')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-cli-parser-20261208-v1')
source='fe353a55cf4aa99c64654444a5f34042e1c1f996'
result=(core/'RESULT.json').read_bytes()
assert hashlib.sha256(result).hexdigest()=='c0991eb71f345b2288e0028fb17a546dabae7436176287caf63e8687cf07bfc0'
record=json.loads(result)
assert record['returncode']==0 and record['source_unchanged'] and record['executed_tests']==645 and record['intent']['source_commit']==source
assert record['result']=='FAILED'
before=(core/'SOURCE-AFTER.json').read_bytes()
assert before==(core/'SOURCE-BEFORE.json').read_bytes()
pins=json.loads(before);assert len(pins)==10812
for name,digest in pins.items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
assert not os.path.lexists(out)
out.mkdir(mode=0o700)
argv=['/home/qian-qi/.cargo/bin/just','test','-p','codex-hepta-agentd','--bin','hepta-learning-research','--test-threads','1','--retries','0','--success-output','immediate']
env=os.environ.copy()
env.update(PATH='/home/qian-qi/.cargo/bin:/home/qian-qi/.local/bin:/usr/local/bin:/usr/bin:/bin',CARGO_BUILD_JOBS='2',CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR='/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-rust/codex-rs/target',CARGO_TERM_COLOR='never',NO_COLOR='1')
intent={'schema':'hepta.explicit-cli-parser-tests.v1','source_commit':source,'source_files':len(pins),'argv':argv,
'prior_core_result_sha256':hashlib.sha256(result).hexdigest(),'prior_core':'645_PASS_WITH_TWO_REQUIRED_BINARY_TESTS_NOT_RUN',
'original_core_gate_failure_preserved':True,'reason':'binary test=false excludes its unit tests from default package targets; explicit --bin selects same frozen source',
'production_limits_unchanged':True,'actual_forwards':0,'actual_fits':0,'automatic_retries':0,'postfix_started':False}
(out/'INTENT.json').write_text(json.dumps(intent,sort_keys=True,indent=2)+'\n')
print(json.dumps({'phase':'EXPLICIT_BINARY_TESTS_STARTED','source_commit':source}),flush=True)
began=time.perf_counter_ns()
with (out/'TEST.stdout').open('xb') as so,(out/'TEST.stderr').open('xb') as se:
 run=subprocess.run(argv,cwd=root/'codex-rs',env=env,stdout=so,stderr=se)
elapsed=time.perf_counter_ns()-began
after={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in pins}
(out/'SOURCE-AFTER.json').write_text(json.dumps(after,sort_keys=True,indent=2)+'\n')
log=(out/'TEST.stderr').read_text(errors='replace')
required=['original_training_decimal_commands_decode_without_tagged_float_buffering','numeric_command_decoder_retains_duplicate_unknown_and_type_refusals']
checks={name:any('PASS' in line and line.rstrip().endswith(name) for line in log.splitlines()) for name in required}
summary=[line.strip() for line in log.splitlines() if 'Summary [' in line]
passed=run.returncode==0 and after==pins and all(checks.values())
report={'intent':intent,'returncode':run.returncode,'wall_ns':elapsed,'source_unchanged':after==pins,'required_tests':checks,
'summary':summary,'result':'PASS' if passed else 'FAILED_OR_MISSING_COVERAGE','tests_after_fix_or_fmt':0,
'logs':{n:{'bytes':(out/n).stat().st_size,'sha256':hashlib.sha256((out/n).read_bytes()).hexdigest()} for n in ['TEST.stdout','TEST.stderr']}}
(out/'RESULT.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
print(json.dumps(report),flush=True);sys.exit(0 if passed else 1)
