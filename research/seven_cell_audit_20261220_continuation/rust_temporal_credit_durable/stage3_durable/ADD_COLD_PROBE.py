import pathlib,json,hashlib,difflib,sys
root=pathlib.Path('/home/qian-qi/hepta-seven-cell-4f93-a4b-durable');data=json.loads(sys.stdin.read())
result=json.loads((root/'evidence/durable_round2/TEST_RESULT.json').read_text())
assert result['exit_code']==0 and not result['source_changes']
log=(root/'evidence/durable_round2/TEST_STDOUT.txt').read_text();assert '6 passed; 0 failed' in log
manifest=json.loads((root/'SOURCE_MANIFEST.json').read_text())
for name,p in manifest['files'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==p['sha256'],name
assert (root/'temporal/lib.rs').read_text()==data['old_lib']
assert not (root/'temporal/training_cold_tests.rs').exists()
(root/'temporal/lib.rs').write_text(data['new_lib'])
(root/'temporal/training_cold_tests.rs').write_text(data['cold'])
(root/'REVISION3_INPUTS.json').write_text(json.dumps(data,indent=2)+'\n')
for name in ['lib.rs','training_cold_tests.rs']:
 raw=(root/'temporal'/name).read_bytes();manifest['files']['temporal/'+name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
manifest['revision']=3;manifest['revision_reason']='Add ignored separate-process data-only cold qualification; no live path changed.'
(root/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({'live_tests':'6 passed; 0 failed','retained_files':result['retained_files'],'files':len(manifest['files']),'manifest_sha256':hashlib.sha256((root/'SOURCE_MANIFEST.json').read_bytes()).hexdigest()}))
print('\n'.join(line for line in log.splitlines() if line.startswith(('test result:','test ','DURABLE_COMPLETED','CURRENT_RUN_REJECTED','ADMISSION_ACK_UNCERTAIN','COMPLETION_ACK_UNCERTAIN','COLD_EMPTY'))))
