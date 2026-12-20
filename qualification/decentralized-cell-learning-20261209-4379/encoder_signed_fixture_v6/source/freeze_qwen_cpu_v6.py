"""Generate an explicit, corpus-free single-input CPU job from repository fixtures only."""
from pathlib import Path
import hashlib, json, runpy

work=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
previous=work/'qwen_managed_v5/originals'
source=(previous/'SOURCE.py').read_bytes()
assert sha(source)=='cf726f8acef79131c9663d1c940bb06255a5dc51077088953fdfcf7dfab0bb6b'
old=json.loads((work/'QWEN_MANAGED_SOURCE_FREEZE_V5.json').read_bytes())
capture=work/'qwen_owner_v5/qwen-owner-v5/FIXED_AUTHBUS_INPUT.json'
assert sha(capture.read_bytes())=='22cb3010f5dd52d4a91ae12fc41286aa7edc101c5767dbf70c1bbeeb3596eb67'
c=json.loads(capture.read_bytes())
assert c['profile']=='fixed-repository-authbus-fixture-only'
b=c['body'].encode()
assert len(b)==2576 and sha(b)==c['protocol_digest']=='8b3e8c8228263c0281cfdd2b76b0dac2e4234c776ed747c83c14e394d2be2159'
obj=json.loads(b)
assert obj['objectiveId']=='capture.1' and obj['principalScope']['scopeDigest']=='3'*64
assert obj['allowedActionClasses']==[{'id':'abstain','confirmation':'not_required'},{'id':'action.read','confirmation':'not_required'}]
assert obj['resourceEndowment']['externalEffectCount']==obj['resourceEndowment']['networkBytes']==0
assert b!= (previous/'INPUT_FIXTURE.json').read_bytes()
assert sha((work/'qwen_owner_v5/qwen-owner-v5-originals.tar.xz').read_bytes())=='c249f3f091904aa912bafe598da3010217474f3734c56c4103be418ce1feb307'
s=source.decode().replace('cpu-v5','cpu-v6').replace('CPU V5','CPU V6')
s=s.replace('one explicit protocol-fixture forward','one exact signed-test-fixture body forward')
s=s.replace('absent-explicit-protocol-fixture','not-supplied-to-cloud-repository-signed-fixture-body-only')
s=s.replace('"generation": 5,','"generation": 6,')
s=s.replace('len(tokens) <= 512','len(tokens) <= 1024').replace('"max_prompt_tokens": 512','"max_prompt_tokens": 1024')
start=s.index('def fixture():')
end=s.index('def decode_input(',start)
s=s[:start]+'''def fixture():
    # Only the synthetic ObjectiveFunction body, never a live user run or grant.
    body = '''+repr(b)+'''
    if len(body) != 2576 or sha(body) != "'''+sha(b)+'''":
        raise RuntimeError("repository AuthBus fixture changed")
    return body


'''+s[end:]
assert s.count('model.model(input_ids=')==1 and 'cpu-v5' not in s
assert 'urllib' not in s and 'pip' not in s and 'subprocess' not in s
assert all(c[key] not in s for key in ['observation_digest','binding_digest','semantic_digest'])
out=work/'qwen_profile_restore_v6.py'
with out.open('x') as f:
    f.write(s)
ref=runpy.run_path(str(previous/'SOURCE.py'))
new=runpy.run_path(str(out))
for field in ['REPOSITORY','REVISION','MODEL_SOURCE','ASSETS','PACKAGES','EXACT_HF_METADATA','INPUT_PROFILE','PREFIX','OUTPUT_PROFILE']:
    assert new[field]==ref[field]
assert new['fixture']()==b and new['decode_input']([v<<16 for v in b])[0]==b
freeze={**old,'schema':'hepta.preinstalled-qwen-exact-cpu-profile-freeze.v6','source_bytes':len(s.encode()),'source_sha256':sha(s.encode()),
        'previous_verified_source_sha256':sha(source),'request_id':'hepta-objective-qwen-preinstalled-cpu-4379-v6',
        'run_contract':'one CPU-only model pass over the independently captured public repository fixture; no live input and no source authority transported',
        'input_origin':'codex-rs/hepta-agentd/src/objective_input_tests.rs::request, FeatureFixture::new(0), signed synthetic fixture',
        'capture_sha256':sha(capture.read_bytes()),'capture_archive_sha256':sha((work/'qwen_owner_v5/qwen-owner-v5-originals.tar.xz').read_bytes()),
        'fixture_bytes':len(b),'fixture_sha256':sha(b),'generation':6,'max_prompt_tokens':1024,'truncate':False,'model_source':new['MODEL_SOURCE'],
        'wall_seconds_provider_budget':600,'wall_seconds_internal_deadline':540,'synthetic_fixture':True,
        'source_is_authenticated_agentd':False,'source_authority_transported':False,'original_rust_fixture_checked_locally':True}
del freeze['previous_failed_source_sha256']
with (work/'QWEN_MANAGED_SOURCE_FREEZE_V6.json').open('x') as f:
    json.dump(freeze,f,indent=2)
    f.write('\n')
print(json.dumps({key:freeze[key] for key in ['source_bytes','source_sha256','fixture_bytes','fixture_sha256','max_prompt_tokens']}))
