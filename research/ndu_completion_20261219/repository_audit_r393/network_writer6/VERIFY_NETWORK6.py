from pathlib import Path
import base64
import gzip
import hashlib
import json

ROOT=Path('/workspace/scratch/282018167c22')
SOURCE=ROOT/'ndu_r386_network_writer6_audit_v1'
OUT=Path(__file__).parent
PREFIX='research/ndu_completion_20261219/repository_audit_r393/network_writer6/'


def pin(raw):
    return len(raw),hashlib.sha256(raw).hexdigest(),hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def checked(path,wanted):
    raw=path.read_bytes();assert pin(raw)==wanted,str(path);return raw


raw=checked(SOURCE/'NETWORK_WRITER6.packet.json',(178541,
    'ab13d0adbc655be5f98ae8c4600b2dcd98827895f5e46f9a54f555f422ddc678',
    '07c602cf131b02c463cde11d618b519bc2f81ad8'))
before_raw=checked(ROOT/'r392_audit_acceptance/AFTER_1914.original.json',(327692,
    '1ab1d7e4f489705e99331764b3f7e6644f0500ab609d9c4913e7740ad35f530f',
    'cd41566e1fd34e6b58687f12d7a49a89e90e948b'))
after_raw=checked(SOURCE/'REMAINING_AFTER.json',(326735,
    'e81da37b98d25245e0ec7d16bc5ab446c0aecf21cf42f50d06d1060ada8e0368',
    'f008e41771a691e0b40906186d55e87ba835d027'))
members={}
for item in json.loads(raw)['files']:
    name,b=item['filename'],item['content'].encode()
    assert name not in members and not Path(name).is_absolute() and '..' not in Path(name).parts
    assert pin(b)[:2]==(item['bytes'],item['sha256'])
    assert (SOURCE/name).read_bytes()==b
    members[name]=b
assert len(members)==20
before,after=map(json.loads,(before_raw,after_raw))
delta=json.loads(members['CANONICAL_DELTA.json'])
paths={r['path'] for r in delta}
assert len(before)==1914 and len(after)==1908 and len(delta)==len(paths)==6
assert len({r['path'] for r in before})==len(before)
assert [r for r in before if r['path'] not in paths]==after
assert {r['path']:r for r in before if r['path'] in paths}=={r['path']:r for r in delta}
ledger=json.loads(members['FULL_READ_LEDGER.json'])
assert len(ledger)==6 and {r['path'] for r in ledger}==paths
for r in ledger:
    b=members['sources/'+r['path']]
    assert pin(b)==(r['size'],r['sha256'],r['sha'])
    assert len(b.decode().splitlines())==r['lines']
    assert r['baseline']=='85f378d4738b655294ff3b31647a2817ba87232c'
    assert r['status']=='FULL_SEMANTIC_READ'
    cursor=1
    for lo,hi in r['ranges']:
        assert lo==cursor and lo<=hi;cursor=hi+1
    assert cursor==r['lines']+1
assert sum(r['lines'] for r in ledger)==3738
scope=json.loads(members['SCOPE.json'])
assert not scope['candidate_execution'] and not scope['rust_execution']
assert scope['h_calls']==scope['ordinary_ref_writes']==0
for r in scope['support']:
    b=members['support/'+r['path']]
    assert pin(b)==(r['bytes'],r['sha256'],r['git_blob']) and r['new_credit']==0
fresh_raw=(OUT/'NETWORK6_IDENTITY.original.json').read_bytes()
fresh=json.loads(fresh_raw)
assert len(fresh)==6 and {x['path'] for x in fresh}==paths
for x in fresh:
    response=x['response'];assert not response.get('isError')
    data=response['structuredContent'];b=members['sources/'+x['path']]
    assert data['content'].encode()==b and data['sha']==pin(b)[2]
report=dict(schema='ndu.repository.network6.root-acceptance.v1',status='PASS',
    fixed_baseline='85f378d4738b655294ff3b31647a2817ba87232c',
    accepted_before=1984,accepted_after=1990,remaining_before=1914,remaining_after=1908,
    fixed_denominator=3898,full_packet_members_checked=20,new_full_source_lines=3738,
    new_full_source_bytes=sum(r['size'] for r in ledger),
    root_whole_packet_git_readback_equal=True,root_whole_remaining_git_readback_equal=True,
    root_fresh_six_complete_source_identity='8849d1af11a157f8d8a7fb8965f1df3048d6e9c7',
    ordered_full_field_delta_checked=True,support_credit=0,current_identity_credit=0,
    semantic_basis='Delegated six full EOF source reads; root complete six notes, prior cancellation source chain, and complete fix patch.',
    root_did_not_reread_all_six_source_bodies=True,
    findings=['File lock does not own the original async caller continuation that publishes policy.',
              'Domain allow may be followed by a separate mode or method rejection.',
              'Policy audit and response-header timing do not establish completed output quality or physical NDU cost.',
              'Attribution frame timeout excludes the first-byte peek; complete listener lifetime remains a separate dependency.'],
    repair='Owned-worker execpolicy source reviewed; Rust qualification remains UNRUN.',
    scope='Fixed canonical source subset; not an assertion that the entire current main repository is audited.',
    h_calls=0,rust_runs=0,model_provider_calls=0,
    library_file_id='libfile_fde3_f-a22f29444674819191ddf51711e030ba_8da960a3c0b48191a74898256d846263')
report_raw=(json.dumps(report,indent=2)+'\n').encode()
for name,b in [('NETWORK6_ROOT_ACCEPTANCE.json',report_raw),('AFTER_1908.original.json',after_raw)]:
    with (OUT/name).open('xb') as h:h.write(b)
notes=b'\n'.join(members[n] for n in sorted(members) if n.startswith('notes/'))
evidence=dict(packet=json.loads(raw),root_fresh_identity=json.loads(fresh_raw))
evidence_raw=(json.dumps(evidence,ensure_ascii=False,separators=(',',':'))+'\n').encode()
compressed=gzip.compress(evidence_raw,mtime=0)
wrapper=dict(encoding='gzip+base64',bytes=len(evidence_raw),sha256=pin(evidence_raw)[1],
    data=base64.b64encode(compressed).decode())
assert gzip.decompress(base64.b64decode(wrapper['data']))==evidence_raw
files=[]
for name,b in [('COMPLETE_EVIDENCE.gzip.base64.json',(json.dumps(wrapper,separators=(',',':'))+'\n').encode()),
               ('ROOT_ACCEPTANCE.json',report_raw),('REMAINING_1908.original.json',after_raw),
               ('SEMANTIC_NOTES_ZH.md',notes),('VERIFY_NETWORK6.py',Path(__file__).read_bytes())]:
    files.append(dict(path=PREFIX+name,text=b.decode(),git_blob=pin(b)[2]))
lines=sum(x['text'].count('\n') for x in files);assert lines<500
plan=dict(label='network_writer6_root_acceptance',parent='SET_CURRENT_HEAD',
    message='audit: accept policy writer and network callers with exact remaining-source delta',files=files)
text=json.dumps(plan,ensure_ascii=False)+'\n'
with (OUT/'NETWORK6_PLAN.json').open('x') as h:h.write(text)
print(json.dumps(dict(status='PASS',accepted=1990,remaining=1908,lines=lines,plan_chars=len(text))))
