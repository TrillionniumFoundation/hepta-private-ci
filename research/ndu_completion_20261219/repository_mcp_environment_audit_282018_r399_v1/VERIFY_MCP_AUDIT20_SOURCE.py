import hashlib,json
from pathlib import Path
root=Path('/home/agent/ndu-r399-root-v14')
def digest(b):return hashlib.sha256(b).hexdigest()
def oid(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
raw=(root/'R399_MCP_AUDIT20_SOURCE.original.packet.json').read_bytes();assert len(raw)==912152 and digest(raw)=='d2a9e540954529d0b2a7fab063b8e8dec81a48f75962b49077eb5300d3d63371' and oid(raw)=='7bc8278181aa32617a07d7c827e2d8ee9faa2f26'
p=json.loads(raw);fs={f['name']:f for f in p['files']};assert len(fs)==54
joins=0
for n,f in fs.items():
 b=f['content'].encode();assert len(b)==f['bytes'] and digest(b)==f['sha256'] and oid(b)==f['git_blob'];joins+=3
j=lambda n:json.loads(fs[n]['content'])
delta=j('CANONICAL_DELTA.json');manifest=j('MANIFEST.json');ledger=j('READ_LEDGER.json');identities=j('CURRENT_IDENTITY_JOIN.json');responses=j('evidence/ORIGINAL_GIT_RESPONSES.json')
old_raw=(root/'R399_MCP_AUDIT20_REMAINING.before.json').read_bytes();new_raw=(root/'R399_MCP_AUDIT20_REMAINING.after.json').read_bytes();old=json.loads(old_raw);new=json.loads(new_raw)
for b,v,expected in [(old_raw,old,delta['parent']),(new_raw,new,delta['after'])]:
 assert len(b)==expected['bytes'] and digest(b)==expected['sha256'] and oid(b)==expected['blob'] and len(v)==expected['count'];joins+=4
assert delta['baseline']==responses['baseline']==p['baseline']=='85f378d4738b655294ff3b31647a2817ba87232c'
assert responses['current']==p['current_ref']=='327f19471198b397e19b570641631da5f84334bd'
assert len(manifest)==len(ledger)==len(identities)==len(responses['rows'])==20
assert delta['removed']==manifest
m={x['path']:x for x in manifest};assert len(m)==20
om={x['path']:x for x in old};assert len(om)==1789
assert all(om[k]==v for k,v in m.items())
assert new==[x for x in old if x['path'] not in m] and len(new)==1769
lm={x['path']:x for x in ledger};im={x['path']:x for x in identities};rm={x['path']:x for x in responses['rows']}
assert set(lm)==set(im)==set(rm)==set(m)
line_sum=byte_sum=ranges=0
for n,row in m.items():
 f=fs['original/'+n];text=f['content'];b=text.encode();assert len(b)==row['size'] and oid(b)==row['sha'];joins+=2
 assert fs['notes/'+n+'.md']['content'].strip()
 for key in ['baseline_raw','current_raw']:
  response=rm[n][key];assert not response.get('isError');s=response['structuredContent'];assert s['content']==text
  if key=='current_raw':assert s['sha']==row['sha'] and s['encoding']=='utf-8'
  joins+=2
 ident=im[n];assert all(ident[k]==row[k] for k in row);assert ident['bytes']==len(b) and ident['sha256']==digest(b) and ident['current_sha']==row['sha'] and ident['current_full_text_equal'] is True and ident['current_ref']==p['current_ref'];joins+=1
 lines=len(text.splitlines());assert ident['lines']==lines
 entry=lm[n];assert entry['complete_to_eof'] is True
 next_line=1
 for lo,hi in entry['ranges']:assert lo==next_line and hi>=lo;next_line=hi+1;ranges+=1
 assert next_line==lines+1;joins+=1
 line_sum+=lines;byte_sum+=len(b)
assert line_sum==6488 and byte_sum==242695 and ranges==25
review={'schema':'hepta.repository-audit.mcp20.root-acceptance.v1','status':'ACCEPTED','fixed_baseline':p['baseline'],'current_source_join':p['current_ref'],'source_packet':'7bc8278181aa32617a07d7c827e2d8ee9faa2f26','packet_members':54,'saved_byte_and_metadata_joins':joins,'new_complete_source_files':20,'source_bytes':byte_sum,'source_lines':line_sum,'contiguous_eof_ranges':ranges,'accepted_before':2109,'accepted_after':2129,'total_fixed_inventory':3898,'remaining_before':1789,'remaining_after':1769,'remaining_after_blob':delta['after']['blob'],'all_remaining_order_and_fields_preserved':True,'duplicate_or_support_credit':0,'new_rust_or_model_calls':0,'scope':'Fixed canonical source audit and explicit 327 source identity; not latest-main full-tree completion.'}
with (root/'R399_MCP_AUDIT20_ROOT_ACCEPTANCE.json').open('x') as f:json.dump(review,f,indent=2);f.write('\n')
print(json.dumps(review))
