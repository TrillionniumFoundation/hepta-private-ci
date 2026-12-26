from pathlib import Path
import base64
import hashlib
import json
import re
import zlib

work=Path(__file__).resolve().parent
source=work/'qwen_owner_v5_prebuild'
source.mkdir(exist_ok=False)
prev=work/'decision_feature_join_v2/decision-feature-join-v2'
sha=lambda b:hashlib.sha256(b).hexdigest()
prior=json.loads((prev/'SOURCE_INPUT.json').read_bytes())
assert json.loads((prev/'RESULT.json').read_bytes())['ok']
assert sha((prev/'SOURCE_INPUT.json').read_bytes())=='3c94b21782da4a61bfda948c64a54a6c7fecf05b4a2966f6f9a4b7c543b913a4'
guards={x['path']:x['sha256'] for x in prior['qualified_source_guards']}
for row in json.loads((prev/'FINAL_SOURCE.json').read_bytes())['files']:
    assert row['path'] not in guards
    guards[row['path']]=row['sha256']
assert len(guards)==42
stem='codex-rs/hepta-agentd/src/'
parent='objective_input_json_features_tests.rs'
child='objective_input_qwen_v5_replay_tests.rs'
data='objective_input_qwen_v5_data.rs'
current=(work.parent/'hepta_episode_work'/stem/parent).read_bytes()
old=guards.pop(stem+parent)
assert sha(current)==old=='3c4523df869306c34fadb370a28bab3d1b3e29fa8cf239f38ccb34fbe0e2b326'
new=current+b'\n#[path = "objective_input_qwen_v5_replay_tests.rs"]\nmod qwen_v5;\n'
tests=(work/child).read_bytes()
names=re.findall(r'fn (objective_qwen_v5_\w+)\(',tests.decode())
assert len(names)==3
actual=work/'qwen_managed_v5/originals'
forward=(actual/'ACTUAL_FORWARD.json').read_bytes()
body=(actual/'INPUT_FIXTURE.json').read_bytes()
assert sha(forward)=='65726583b9a71ea3299d30defcc0794c86c8dcd91928baaccccfc0076b71b64e'
assert sha(body)=='29ad7919a3edbe50adfe97136ad6231aed90c56b2474beac75f9e68674c44d37' and body.isascii() and b'"#' not in body
f=json.loads(forward)
assert f['input_features_q24']==[v<<16 for v in body] and f['generation']==5
assert f['source_authentication']=='absent-explicit-protocol-fixture'
lines=['//! Frozen public fixture from one CPU V5 forward: ACTUAL_FORWARD.json SHA-256',f'//! {sha(forward)}. No raw user data.',f'pub(super) const BODY: &[u8] = br#"{body.decode()}"#;']
for label,value in [('REQUEST',f['request_id']),('ENCODER',f['encoder_digest']),('FEATURE',f['feature_digest']),('INPUT',f['input_digest']),('BODY_SHA256',sha(body))]:
    lines.append(f'pub(super) const {label}: &str = "{value}";')
lines.append('pub(super) const FEATURES: [i64; 1024] = [')
v=f['feature_vector_q24']
assert len(v)==1024
for offset in range(0,1024,8):
    lines.append('    '+', '.join(map(str,v[offset:offset+8]))+',')
lines.append('];')
table=('\n'.join(lines)+'\n').encode()
files=[]
for name,raw,pin in [(parent,new,old),(child,tests,None),(data,table,None)]:
    (source/name).write_bytes(raw)
    files.append(dict(path=stem+name,prior_sha256=pin,source_sha256=sha(raw),source_bytes=len(raw),content_base64=base64.b64encode(raw).decode()))
payload=dict(schema='hepta.qwen-cpu-single-input-owner-replay.v5',base=prior['base'],cargo_lock_sha256=prior['cargo_lock_sha256'],files=files,qualified_source_guards=[dict(path=k,sha256=v) for k,v in sorted(guards.items())],planned_test_filter='test(objective_qwen_v5_)',planned_tests=3,test_names=names,prior_input_sha256=sha((prev/'SOURCE_INPUT.json').read_bytes()),actual_forward_sha256=sha(forward),input_fixture_sha256=sha(body))
raw=(json.dumps(payload,indent=2)+'\n').encode()
(work/'QWEN_OWNER_V5_INPUT.json').write_bytes(raw)
(work/'QWEN_OWNER_V5_STDIN.b64').write_bytes(base64.b64encode(zlib.compress(raw,9)))
s=(work/'build_decision_feature_join_v2.py').read_text().replace('decision-feature-join-v2','qwen-owner-v5')
s=s.replace('decision-feature-join-v1','decision-feature-join-v2').replace("['stages'][0]['returncode'] == 100","['ok']")
s=s.replace('one corrected no-Outcome negative-control test only; 11 prior passes not repeated','three Qwen V5 closed-fixture replay controls; no actual model invocation or original test repeat')
s=s.replace('test(objective_decision_join_without_outcome_preserves_member_across_invocations)',payload['planned_test_filter'])
s=s.replace("== 1 and len(payload['files']) == 13","== 3 and len(payload['files']) == 3")
s=s.replace("'-E', 'test(objective_qwen_v5_)'","'--success-output', 'immediate', '-E', 'test(objective_qwen_v5_)'")
s=s.replace("('1 test run: 1 passed' in summary or '1 tests run: 1 passed' in summary)","'3 tests run: 3 passed' in summary")
s='\n'.join(line for line in s.splitlines() if "command('join-fix-ledger'" not in line)+'\n'
s=s.replace('join-test','qwen-test').replace('join-fix-agentd','qwen-fix-agentd')
s=s.replace('    owned = {row', '''    if 'QWEN_FIXED_AUTHBUS_INPUT=' in summary:
        evidence, = [line.split('QWEN_FIXED_AUTHBUS_INPUT=', 1)[1] for line in summary.splitlines() if 'QWEN_FIXED_AUTHBUS_INPUT=' in line]
        capture = json.loads(evidence)
        assert capture['profile']=='fixed-repository-authbus-fixture-only'
        assert sha(capture['body'].encode())==capture['protocol_digest'] and capture['protocol_digest']!=payload['input_fixture_sha256']
        write_json(out / 'FIXED_AUTHBUS_INPUT.json', capture)
    owned = {row''')
compile(s,'build_qwen_owner_v5.py','exec')
(work/'build_qwen_owner_v5.py').write_text(s)
print(json.dumps(dict(input_sha256=sha(raw),input_size=len(raw),script_sha256=sha(s.encode()),guards=len(guards),tests=names)))
