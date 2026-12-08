from pathlib import Path
import hashlib,json,re,os,time
original=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-canonical-decision-gate-20261208-v1')
out=Path('/home/qian-qi/hepta-cell-closure-ca1a-native-canonical-decision-coverage-reconciliation-20261208-v1')
assert not os.path.lexists(out)
began=time.perf_counter_ns()
result_raw=(original/'RESULT.json').read_bytes();result=json.loads(result_raw)
log=(original/'TEST.stderr').read_bytes()
assert len(log)==134911 and hashlib.sha256(log).hexdigest()=='7de7ed116c345664a3bfbb60a6015c91208cef3a6f16d269c7a07ccab36390b6'
assert result['returncode']==0 and result['source_unchanged'] and result['required_test_passed']
assert result['result']=='FAILED_OR_MISSING_COVERAGE' and result['executed_tests'] is None
assert result['intent']['source_commit']=='6cb367e72dec0074609503cd25917f3b8539ee5f'
before=(original/'SOURCE-BEFORE.json').read_bytes();after=(original/'SOURCE-AFTER.json').read_bytes();assert before==after
text=log.decode('utf-8')
matches=re.findall(r'Summary[^\n]*?([0-9]+) tests? run: ([0-9]+) passed, ([0-9]+) skipped',text)
assert matches==[('1','1','391')],matches
required='fixed_program_plan_binds_complete_feature_basis_request_and_private_implementation'
lines=[line.strip() for line in text.splitlines() if 'PASS' in line and line.rstrip().endswith(required)]
assert len(lines)==1
record={'schema':'hepta.original-test-coverage-reconciliation.v1','status':'ACTUAL_SINGLE_TEST_PASS_FROM_COMPLETE_ORIGINAL_LOG',
'original_job':'1a2561e60d8-e37d-1cb07','source_commit':result['intent']['source_commit'],
'original_result_sha256':hashlib.sha256(result_raw).hexdigest(),'original_log_sha256':hashlib.sha256(log).hexdigest(),
'source_manifest_sha256':hashlib.sha256(before).hexdigest(),'source_files':len(json.loads(before)),
'original_result_preserved':'FAILED_OR_MISSING_COVERAGE','original_wrapper_defect':'plural-only count regex omitted the singular 1 test run',
'actual_subprocess_returncode':0,'actual_executed_tests':1,'actual_passed_tests':1,'actual_skipped_tests':391,
'full_original_log_required_pass_lines':lines,'actual_original_command_wall_ns':result['wall_ns'],
'new_tests':0,'new_programs':0,'new_forwards':0,'new_fits':0,'source_unchanged':True,
'coverage_read_before_publication_ns':time.perf_counter_ns()-began,'adoption':'NO_ADOPTION'}
out.mkdir(mode=0o700)
with (out/'RESULT.json').open('x') as stream:stream.write(json.dumps(record,indent=2,sort_keys=True)+'\n');stream.flush();os.fsync(stream.fileno())
fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
print(json.dumps({'result':record,'total_read_and_publish_ns':time.perf_counter_ns()-began}),flush=True)
