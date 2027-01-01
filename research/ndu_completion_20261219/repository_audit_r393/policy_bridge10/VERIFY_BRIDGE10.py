from pathlib import Path
import base64
import gzip
import hashlib
import json

ROOT=Path('/workspace/scratch/282018167c22')
SOURCE=ROOT/'ndu_r386_policy_bridge10_audit_v1'
OUT=Path(__file__).parent
PREFIX='research/ndu_completion_20261219/repository_audit_r393/policy_bridge10/'


def pin(b):
    return len(b),hashlib.sha256(b).hexdigest(),hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()


def checked(p,wanted):
    b=p.read_bytes();assert pin(b)==wanted,str(p);return b


raw=checked(SOURCE/'POLICY_BRIDGE10.packet.json',(605237,
    '10710ee76f9c2e9c2336a13d0421a210c1b8baf8081d2e188cb978873da34d96',
    '565d9aa06676decbb51813da63d0ce8f268bddbd'))
before_raw=checked(OUT/'AFTER_1908.original.json',(326735,
    'e81da37b98d25245e0ec7d16bc5ab446c0aecf21cf42f50d06d1060ada8e0368',
    'f008e41771a691e0b40906186d55e87ba835d027'))
after_raw=checked(SOURCE/'REMAINING_AFTER.json',(325100,
    '42f920cfcd47fe9939750e1275b47f7c5b362880c3f28a15bfc7f5e117ccdd1f',
    'e7793b786148eb4c98f30fde138967eeac407511'))
members={}
for f in json.loads(raw)['files']:
    n,b=f['filename'],f['content'].encode()
    assert n not in members and not Path(n).is_absolute() and '..' not in Path(n).parts
    assert pin(b)[:2]==(f['bytes'],f['sha256']) and (SOURCE/n).read_bytes()==b
    members[n]=b
assert len(members)==33
before,after=map(json.loads,(before_raw,after_raw));delta=json.loads(members['CANONICAL_DELTA.json'])
paths={r['path'] for r in delta}
assert len(before)==1908 and len(after)==1898 and len(delta)==len(paths)==10
assert len({r['path'] for r in before})==len(before)
assert [r for r in before if r['path'] not in paths]==after
assert {r['path']:r for r in before if r['path'] in paths}=={r['path']:r for r in delta}
ledger=json.loads(members['FULL_READ_LEDGER.json']);scope=json.loads(members['READ_SCOPE.json'])
assert ledger==scope['primary'] and len(ledger)==10 and {r['path'] for r in ledger}==paths
for r in ledger:
    b=members['sources/'+r['path']]
    assert pin(b)==(r['size'],r['sha256'],r['sha']) and len(b.decode().splitlines())==r['lines']
    assert r['baseline']=='85f378d4738b655294ff3b31647a2817ba87232c' and r['status']=='FULL_SEMANTIC_READ'
    cursor=1
    for lo,hi in r['ranges']:
        assert lo==cursor and lo<=hi;cursor=hi+1
    assert cursor==r['lines']+1
assert sum(r['lines'] for r in ledger)==1542 and sum(r['size'] for r in ledger)==59465
assert len(scope['support'])==6
for r in scope['support']:
    b=members['support/'+r['path']]
    assert pin(b)==(r['bytes'],r['sha256'],r['git_blob']) and r['new_credit']==0
    assert r['status'] in ('PARTIAL_SUPPORT_READ_NO_CREDIT','FULL_SUPPORT_READ_NO_CREDIT')
assert scope['h_calls']==scope['ordinary_ref_writes']==scope['semantic_credit_for_math_or_support']==0
assert not scope['rust_execution'] and not scope['model_execution']
fresh_raw=(OUT/'BRIDGE10_IDENTITY.original.json').read_bytes();fresh=json.loads(fresh_raw)
assert len(fresh)==10 and {r['path'] for r in fresh}==paths
for r in fresh:
    assert not r['response'].get('isError')
    c=r['response']['structuredContent'];b=members['sources/'+r['path']]
    assert c['content'].encode()==b and c['sha']==pin(b)[2]
report=dict(schema='ndu.repository.bridge10.root-acceptance.v1',status='PASS',
    fixed_baseline='85f378d4738b655294ff3b31647a2817ba87232c',fixed_denominator=3898,
    accepted_before=1990,accepted_after=2000,remaining_before=1908,remaining_after=1898,
    complete_packet_members_checked=33,new_source_bytes=59465,new_source_lines=1542,
    complete_packet_and_remaining_git_readbacks_equal=True,ordered_full_field_delta_checked=True,
    root_fresh_ten_source_identity='8849d1af11a157f8d8a7fb8965f1df3048d6e9c7',
    root_semantic_basis='Delegated ten complete EOF reads, root complete notes and explicit owner/cancellation/audit contexts.',
    root_additional_source_reads=['execution_scope.rs 1-53','rpc_server_requests.rs 1-170',
        'local_process.rs 300-340','client.rs 1710-1740'],
    root_did_not_reread_all_ten_source_bodies=True,support_credit=0,current_identity_credit=0,
    counterevidence=['Actual RPC sender has 256 in-flight slots and a Drop guard that removes pending calls.',
        'Execution scope closes a watch lifetime consumed by the remote decision future.',
        'The normal core caller creates fresh registration and attribution identifiers.',
        'Client audit resolves the current session before using its audit context.'],
    remaining_contract='Managed Unix path lowercase comparison versus exact runtime path comparison needs complete real configuration/reload caller analysis.',
    model_boundary='Best-effort policy notifications and log_only audit are not a complete mandatory NDU fee or output-quality ledger.',
    h_calls=0,rust_runs=0,model_runs=0,
    library_file_id='libfile_fde3_f-24e2eed437dc8191a4265db5ede0673a_8da960a3c0b48191a74898256d846263')
report_raw=(json.dumps(report,indent=2)+'\n').encode()
for n,b in [('BRIDGE10_ROOT_ACCEPTANCE.json',report_raw),('AFTER_1898.original.json',after_raw)]:
    with (OUT/n).open('xb') as h:h.write(b)
evidence=(json.dumps(dict(packet=json.loads(raw),root_fresh_identity=json.loads(fresh_raw)),
    ensure_ascii=False,separators=(',',':'))+'\n').encode()
compressed=gzip.compress(evidence,mtime=0)
wrapper=dict(encoding='gzip+base64',bytes=len(evidence),sha256=pin(evidence)[1],data=base64.b64encode(compressed).decode())
assert gzip.decompress(base64.b64decode(wrapper['data']))==evidence
notes=b'\n'.join(members[n] for n in sorted(members) if n.startswith('notes/'))
files=[]
for n,b in [('COMPLETE_EVIDENCE.gzip.base64.json',(json.dumps(wrapper,separators=(',',':'))+'\n').encode()),
            ('ROOT_ACCEPTANCE.json',report_raw),('REMAINING_1898.original.json',after_raw),
            ('SEMANTIC_NOTES_ZH.md',notes),('VERIFY_BRIDGE10.py',Path(__file__).read_bytes())]:
    files.append(dict(path=PREFIX+n,text=b.decode(),git_blob=pin(b)[2]))
lines=sum(r['text'].count('\n') for r in files);assert lines<500
plan=dict(label='policy_bridge10_root_acceptance',parent='a77441d0e076ca02d6b35843933f87d44d98a3b3',
    message='audit: accept policy bridge sources and preserve cancellation counterevidence',files=files)
text=json.dumps(plan,ensure_ascii=False)+'\n'
with (OUT/'BRIDGE10_PLAN.json').open('x') as h:h.write(text)
print(json.dumps(dict(status='PASS',accepted=2000,remaining=1898,lines=lines,plan_chars=len(text))))
