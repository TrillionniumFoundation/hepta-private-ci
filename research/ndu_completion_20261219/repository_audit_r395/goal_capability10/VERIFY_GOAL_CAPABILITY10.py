from pathlib import Path
import base64,gzip,hashlib,json
ROOT=Path('/home/agent/ndu-r395-audit-acceptance')
BASELINE='85f378d4738b655294ff3b31647a2817ba87232c'
CURRENT='57c7b86a93a38bf70923f0cdc548aec957c2a6b6'
def pin(raw):
 return (len(raw),hashlib.sha256(raw).hexdigest(),hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())
def checked(path,wanted):
 b=Path(path).read_bytes();assert pin(b)==wanted,str(path);return b
before_raw=checked('/workspace/scratch/282018167c22/r393_audit_acceptance/AFTER_1893.original.json',(324315,'139e27d58a46021585114c538d5e0def5c5d15b155480807fdcb4974c7ae8d1f','1dc79b8fc913500ec8786ad3dc077b5bf0923495'))
fresh_raw=(ROOT/'FRESH10.original.json').read_bytes()
fresh=json.loads(fresh_raw);assert len(fresh)==10
fresh_by={r['path']:r for r in fresh};assert len(fresh_by)==10
specs=[
 ('goal4','/home/ndu_r393_goal_store4_v1/GOAL_STORE4.packet.json',(280397,'e4e10a14cc67faaeb1983679fe519921cf239c1d88a0c36fbf46f80db591ecc0','137d4b8d868126c8217689d5f8e81e1ac3bb1058'),'/home/ndu_r393_goal_store4_v1/REMAINING_1889.compact.json',(323618,'259c196774e244c7caa37f5af4bcbc75bef4b6cca3e14b8fd619b1f7bb9667cf','ee5cb892f650a50ff82aef0bdd4d411334024bb2'),4,1764,65353,15),
 ('capability6','/home/ndu_r393_capability6_v1/CAPABILITY6.packet.json',(508595,'5e1a768b57db30ceb75363c6ff03e31190a562559db25caf9168122fb4a87aee','23d19a8e2a9772fde768996119df76ee859912f4'),'/home/ndu_r393_capability6_v1/REMAINING_1883.compact.json',(322622,'ec21b1d90e49085a65a23edae29b1a48e7d40f51bdec7ed620ca0d5326c6b144','9a31e9f4bd44fb85cfd31b59fede4e8abb835f33'),6,1410,51417,21)
]
notes=[]; all_paths=set(); packet_objects=[]; steps=[]
for label,packet_path,packet_pin,after_path,after_pin,count,lines,size,member_count in specs:
 raw=checked(packet_path,packet_pin);obj=json.loads(raw);packet_objects.append(obj)
 members={}
 for item in obj['files']:
  n=item['filename'];b=item['content'].encode()
  assert n not in members and not Path(n).is_absolute() and '..' not in Path(n).parts
  assert pin(b)[:2]==(item['bytes'],item['sha256']),n
  members[n]=b
 assert len(members)==member_count
 delta=json.loads(members['DELTA.json']);assert delta['baseline']==BASELINE
 assert pin(before_raw)==(delta['parent']['bytes'],delta['parent']['sha256'],delta['parent']['blob'])
 before=json.loads(before_raw);after_raw=checked(after_path,after_pin);after=json.loads(after_raw)
 rows=delta['removed_rows'];paths={r['path'] for r in rows}
 assert len(rows)==len(paths)==count and not paths&all_paths
 assert len({r['path'] for r in before})==len(before)==delta['parent']['count']
 assert [r for r in before if r['path'] not in paths]==after
 assert {r['path']:r for r in before if r['path'] in paths}=={r['path']:r for r in rows}
 assert len(after)==len(before)-count==delta['after']['count']
 assert pin(after_raw)==(delta['after']['bytes'],delta['after']['sha256'],delta['after']['blob'])
 ledger=json.loads(members['FULL_TEXT_LEDGER.json']);assert len(ledger)==count
 assert {r['path'] for r in ledger}==paths
 actual_lines=actual_bytes=0
 for row in ledger:
  b=members['originals/'+row['path']]
  assert pin(b)==(row['size'],row['sha256'],row['sha'])
  n=row['line_count'] if label=='goal4' else row['lines'];assert len(b.decode().splitlines())==n
  cursor=1
  for lo,hi in row['read_ranges']:
   assert lo==cursor and lo<=hi;cursor=hi+1
  assert cursor==n+1
  if label=='goal4':
   assert row['baseline']==BASELINE and row['full_text_read'] is True
   assert row['current_identity']==dict(commit=CURRENT,git_blob=row['sha'],same_bytes=True,new_credit=0)
  else:
   assert row['fixed_baseline']==BASELINE and row['classification']=='canonical_full_text_semantic_read'
   assert row['current_identity_snapshot']==CURRENT and row['current_oid']==row['sha'] and row['current_bytes_equal'] is True
  receipt=fresh_by[row['path']];assert receipt['ref']==CURRENT and not receipt['response'].get('isError')
  value=receipt['response']['structuredContent'];assert value['content'].encode()==b and value['sha']==row['sha']
  actual_lines+=n;actual_bytes+=len(b)
 assert (actual_lines,actual_bytes)==(lines,size)
 support=json.loads(members['SUPPORT_SCOPE.json'])
 for s in ([support] if label=='goal4' else support):
  b=members['support/'+s['path']]
  assert pin(b)==(s['bytes'],s['sha256'],s['git_blob'] if label=='goal4' else s['blob'])
  assert s['canonical_credit' if label=='goal4' else 'new_canonical_credit']==0
 for name in sorted(members):
  if name.startswith('notes/'):notes.append(members[name])
 all_paths.update(paths)
 steps.append(dict(label=label,remaining_before=len(before),remaining_after=len(after),new_sources=count,source_lines=lines,source_bytes=size,packet_blob=packet_pin[2]))
 before_raw=after_raw
assert len(all_paths)==10 and len(json.loads(before_raw))==1883
report=dict(schema='hepta.repository.audit.goal-capability.root-acceptance.v1',status='PASS',
 fixed_baseline=BASELINE,denominator=3898,accepted_before=2005,accepted_after=2015,remaining_after=1883,
 steps=steps,source_lines=3174,source_bytes=116770,whole_packet_members_checked=36,
 ordered_original_rows_and_fields_preserved=True,root_fresh_identity_commit=CURRENT,
 root_fresh_all_ten_sources_equal=True,support_and_current_identity_credit=0,
 semantic_basis='Delegated complete EOF source reads; root complete semantic notes, exact coverage and source identity joins.',
 root_did_not_claim_ten_independent_full_semantic_rereads=True,
 findings=['No new confirmed P0/P1. Goal runtime effects require the full request lifecycle for cancellation claims.',
           'InMemoryThreadStore is a tests/debug adapter, not production StateRuntime goal storage.',
           'Capability discovery accepted UTF-8 payload bound is not an aggregate serialized-response or total I/O bound.'],
 counterevidence=['Goal API holds a prepare/write permit and uses expected_goal_id.',
                  'Sandbox fallback retains the original per-root sandbox parameters.',
                  'Captured environment handles and real caller root bounds restrict lower-level interpretations.'],
 no_rust_tests_run=True,h_calls=0,model_calls=0,production_activation=False)
out=(json.dumps(report,indent=2)+'\n').encode()
(ROOT/'ROOT_ACCEPTANCE.json').write_bytes(out);(ROOT/'REMAINING_1883.original.json').write_bytes(before_raw)
notes_raw=b'\n'.join(notes);(ROOT/'SEMANTIC_NOTES_ZH.md').write_bytes(notes_raw)
evidence=(json.dumps(dict(packets=packet_objects,fresh_identity=fresh),ensure_ascii=False,separators=(',',':'))+'\n').encode()
compressed=gzip.compress(evidence,mtime=0);assert gzip.decompress(compressed)==evidence
wrapper=dict(encoding='gzip+base64',bytes=len(evidence),sha256=pin(evidence)[1],data=base64.b64encode(compressed).decode())
(ROOT/'COMPLETE_EVIDENCE.gzip.base64.json').write_text(json.dumps(wrapper,separators=(',',':'))+'\n')
files=[]
for name in ('ROOT_ACCEPTANCE.json','REMAINING_1883.original.json','SEMANTIC_NOTES_ZH.md','COMPLETE_EVIDENCE.gzip.base64.json','VERIFY_GOAL_CAPABILITY10.py'):
 b=(ROOT/name).read_bytes();files.append(dict(path='research/ndu_completion_20261219/repository_audit_r395/goal_capability10/'+name,text=b.decode(),git_blob=pin(b)[2]))
changed=sum(f['text'].count('\n') for f in files);assert changed<500
req=dict(label='goal_capability10_r395',parent='fb2b421c32495e24d5824e589886f0c005279fa0',message='audit: accept goal lifecycle and execution capability source coverage',files=files)
plan=json.dumps(req,ensure_ascii=False)+'\n';(ROOT/'PUBLICATION.PLAN.json').write_text(plan)
print(json.dumps(dict(status='PASS',accepted=2015,remaining=1883,changed_lines=changed,plan_chars=len(plan))))

