from pathlib import Path
import base64
import gzip
import hashlib
import json

ROOT=Path('/workspace/scratch/282018167c22')
SOURCE=ROOT/'ndu_r386_network_owner5_audit_v1'
OUT=Path(__file__).parent
PREFIX='research/ndu_completion_20261219/repository_audit_r393/network_owner5/'


def pin(b):
    return len(b),hashlib.sha256(b).hexdigest(),hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()


def checked(p,wanted):
    b=p.read_bytes();assert pin(b)==wanted,str(p);return b


raw=checked(SOURCE/'NETWORK_OWNER5.packet.json',(388544,
    '3b7a9bded2171d1cbd0e668f2b4ab0025891aa20c0c98a176c435858ca31c054',
    '7e094cc386c4ba7cca83349c999b4696a6ab0c90'))
before_raw=checked(OUT/'AFTER_1898.original.json',(325100,
    '42f920cfcd47fe9939750e1275b47f7c5b362880c3f28a15bfc7f5e117ccdd1f',
    'e7793b786148eb4c98f30fde138967eeac407511'))
after_raw=checked(SOURCE/'REMAINING_AFTER.json',(324315,
    '139e27d58a46021585114c538d5e0def5c5d15b155480807fdcb4974c7ae8d1f',
    '1dc79b8fc913500ec8786ad3dc077b5bf0923495'))
members={}
for f in json.loads(raw)['files']:
    n,b=f['filename'],f['content'].encode()
    assert n not in members and not Path(n).is_absolute() and '..' not in Path(n).parts
    assert pin(b)[:2]==(f['bytes'],f['sha256']) and (SOURCE/n).read_bytes()==b
    members[n]=b
assert len(members)==20
before,after=map(json.loads,(before_raw,after_raw));delta=json.loads(members['CANONICAL_DELTA.json'])
paths={r['path'] for r in delta}
assert len(before)==1898 and len(after)==1893 and len(delta)==len(paths)==5
assert len({r['path'] for r in before})==len(before)
assert [r for r in before if r['path'] not in paths]==after
assert {r['path']:r for r in before if r['path'] in paths}=={r['path']:r for r in delta}
ledger=json.loads(members['FULL_READ_LEDGER.json']);scope=json.loads(members['READ_SCOPE.json'])
assert ledger==scope['primary'] and len(ledger)==5 and {r['path'] for r in ledger}==paths
for r in ledger:
    b=members['sources/'+r['path']]
    assert pin(b)==(r['size'],r['sha256'],r['sha']) and len(b.decode().splitlines())==r['lines']
    assert r['baseline']=='85f378d4738b655294ff3b31647a2817ba87232c' and r['status']=='FULL_SEMANTIC_READ'
    cursor=1
    for lo,hi in r['ranges']:
        assert lo==cursor and lo<=hi;cursor=hi+1
    assert cursor==r['lines']+1
assert sum(r['lines'] for r in ledger)==7394 and sum(r['size'] for r in ledger)==269066
assert len(scope['contracts'])==3 and len(scope['immutable_support_references'])==2
for r in scope['contracts']:
    assert pin(members['contracts/'+r['path']])==(r['bytes'],r['sha256'],r['git_blob']) and r['new_credit']==0
assert all(r['credit']==0 for r in scope['immutable_support_references'])
assert scope['h_calls']==scope['ordinary_ref_writes']==scope['new_credit_support']==0
assert not scope['rust_execution'] and not scope['model_execution']
fresh_raw=(OUT/'OWNER5_IDENTITY.original.json').read_bytes();fresh=json.loads(fresh_raw)
assert len(fresh)==5 and {r['path'] for r in fresh}==paths
for r in fresh:
    assert not r['response'].get('isError')
    c=r['response']['structuredContent'];b=members['sources/'+r['path']]
    assert c['content'].encode()==b and c['sha']==pin(b)[2]
report=dict(schema='ndu.repository.owner5.root-acceptance.v1',status='PASS',
    fixed_baseline='85f378d4738b655294ff3b31647a2817ba87232c',fixed_denominator=3898,
    accepted_before=2000,accepted_after=2005,remaining_before=1898,remaining_after=1893,
    complete_packet_members_checked=20,new_source_bytes=269066,new_source_lines=7394,
    complete_packet_and_remaining_git_readbacks_equal=True,ordered_full_field_delta_checked=True,
    root_fresh_five_source_identity='a77441d0e076ca02d6b35843933f87d44d98a3b3',
    semantic_basis='Delegated five full EOF reads; root all notes and exact methods supporting both findings.',
    root_additional_source_reads=['proxy.rs 1490-1620','runtime.rs 484-537,810-910'],
    root_did_not_reread_all_five_source_bodies=True,contract_or_support_credit=0,current_identity_credit=0,
    findings=['Public wait/shutdown can drop taken raw JoinHandles before all owned listeners receive abort.',
              'Configuration update paths can overwrite intervening blocked-event additions/drains with old snapshots.',
              'force_reload preserves blocked entries but omits the cumulative blocked_total.'],
    counterevidence=['Normal LocalProcess stream/exit tasks are independently spawned; RPC cancellation is not automatically their cancellation.',
                     'replace_config_state already preserves both blocked fields from the final write guard.',
                     'The external observer receives its own event; no lost NDU charge or actual incident is established.'],
    repair_status='Two narrow source successors and meaningful ownership/state regressions are being prepared; no Rust run claimed.',
    h_calls=0,rust_runs=0,model_runs=0)
report_raw=(json.dumps(report,indent=2)+'\n').encode()
for n,b in [('OWNER5_ROOT_ACCEPTANCE.json',report_raw),('AFTER_1893.original.json',after_raw)]:
    with (OUT/n).open('xb') as h:h.write(b)
evidence=(json.dumps(dict(packet=json.loads(raw),root_fresh_identity=json.loads(fresh_raw)),
    ensure_ascii=False,separators=(',',':'))+'\n').encode()
compressed=gzip.compress(evidence,mtime=0)
wrapper=dict(encoding='gzip+base64',bytes=len(evidence),sha256=pin(evidence)[1],data=base64.b64encode(compressed).decode())
assert gzip.decompress(base64.b64decode(wrapper['data']))==evidence
notes=b'\n'.join(members[n] for n in sorted(members) if n.startswith('notes/'))
files=[]
for n,b in [('COMPLETE_EVIDENCE.gzip.base64.json',(json.dumps(wrapper,separators=(',',':'))+'\n').encode()),
            ('ROOT_ACCEPTANCE.json',report_raw),('REMAINING_1893.original.json',after_raw),
            ('SEMANTIC_NOTES_ZH.md',notes),('VERIFY_OWNER5.py',Path(__file__).read_bytes())]:
    files.append(dict(path=PREFIX+n,text=b.decode(),git_blob=pin(b)[2]))
lines=sum(r['text'].count('\n') for r in files);assert lines<500
plan=dict(label='network_owner5_root_acceptance',parent='8fa45dd4e2383a6a1aafb4d6cb9cf07c77af0521',
    message='audit: accept network owners and identify cancellation and diagnostic-state gaps',files=files)
text=json.dumps(plan,ensure_ascii=False)+'\n'
with (OUT/'OWNER5_PLAN.json').open('x') as h:h.write(text)
print(json.dumps(dict(status='PASS',accepted=2005,remaining=1893,lines=lines,plan_chars=len(text))))
