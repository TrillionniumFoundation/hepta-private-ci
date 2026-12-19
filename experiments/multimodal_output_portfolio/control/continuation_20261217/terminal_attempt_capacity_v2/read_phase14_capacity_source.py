"""ROOT byte/JSON/text reception only; never import or execute candidate source."""
import base64, hashlib, json, re
from pathlib import Path
ROOT=Path('/tmp/hepta-ndu-root-20261218-recovered')
P=json.loads((ROOT/'phase14_capacity_root_packet.json').read_text())
O=json.loads((ROOT/'phase14_capacity_original_packet.json').read_text())
checks=[]
def check(name,ok): checks.append({'name':name,'pass':bool(ok)})
def identity(raw):
 return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}
def pinned(name,text,pin):
 got=identity(text.encode())
 for key in ['bytes','sha256']: check(name+':'+key,got[key]==pin[key])
 check(name+':git',got['git_blob']==pin.get('git_blob',pin.get('blob')))
 if 'lines' in pin: check(name+':lines',len(text.splitlines())==pin['lines'])
def block(text,name):
 m=re.search(r'^def '+re.escape(name)+r'\(',text,re.M); assert m
 n=re.search(r'^def ',text[m.end():],re.M)
 return text[m.start():m.end()+n.start() if n else len(text)]
A=P['phase14'];D=json.loads(A['delivery']);F=A['files']
for pin in D['files']: pinned('phase14:'+pin['path'],F[pin['path']],pin)
pinned('phase14:peer',A['peer'],D['peer'])
delta=json.loads(F['EXACT_DELTA.json']);new=F['run_phase14_successor.py'];old=A['base']
check('phase14:base identity',identity(old.encode())=={'bytes':delta['old_bytes'],'sha256':delta['old_sha256'],'git_blob':delta['old_git']})
text=old
for i,r in enumerate(delta['replacements']):
 check('phase14:unique forward '+str(i),text.count(r['old'])==1);text=text.replace(r['old'],r['new'],1)
check('phase14:exact forward',text==new)
for i,r in reversed(list(enumerate(delta['replacements']))):
 check('phase14:unique inverse '+str(i),text.count(r['new'])==1);text=text.replace(r['new'],r['old'],1)
check('phase14:exact inverse',text==old)
for name in ['need','failure','encode','frozen_producer','transfer_part','assemble_extent','expected_plan']:
 check('phase14:unchanged '+name,block(old,name)==block(new,name))
binding=json.loads(F['BINDING.json']);process=json.loads(F['PROCESS.json']);create=json.loads(F['CREATE_SOURCE.json'])
check('phase14:actual create bytes',base64.b64decode(create['data_base64'],validate=True)==new.encode())
check('phase14:create only',create['expected_version']=='absent' and create['host']=='desktop')
check('phase14:actual stdin bytes',process['stdin']==F['BINDING.json'])
check('phase14:actual args',process['args']==['-I','-S','-B','-u',create['path'],hashlib.sha256(new.encode()).hexdigest(),hashlib.sha256(F['BINDING.json'].encode()).hexdigest()])
check('phase14:process budgets',process['host']=='desktop' and process['timeout_seconds']==900 and process['memory_max_bytes']==1073741824 and process['cpu_quota_percent']==100 and process['nice']==5)
check('phase14:phase only',binding['phase_index']==14 and set(binding)=={'schema','phase_index','plan_sha256','prefix_receipt_sha256','observations'})
check('phase14:observations set',set(binding['observations'])==set(D['original_history_observation_pins']))
for name,pin in D['original_history_observation_pins'].items():
 pinned('phase14:original '+name,O['histories'][name],pin)
 check('phase14:binding raw '+name,binding['observations'][name]==O['histories'][name])
start=json.loads(O['histories']['original_start'])['job'];fence=json.loads(O['histories']['retirement'])
check('phase14:unknown retained',start['id']==D['original_job_id'] and start['launch_state']=='launch_unknown')
check('phase14:exact future fence',fence['job_id']==start['id'] and fence['request_digest']==start['request_digest'] and fence['future_original_launch_fenced'] is True and fence['original_request_must_not_be_replayed'] is True and fence['retirement_publication_confirmed'] is True)
check('phase14:history not promoted',fence['historical_execution_outcome']=='unknown' and fence['current_process_quiescence_verified'] is False and D['original_cost'] is None)
intent=json.loads(F['FROZEN_INTENT.json']);plan=json.loads(O['plan']);sel=intent['selection']
check('phase14:canonical plan identity',identity(O['plan'].encode())['git_blob']==intent['canonical_plan_git'] and hashlib.sha256(O['plan'].encode()).hexdigest()==intent['canonical_plan_sha256']==binding['plan_sha256'])
phase=plan['phases'][13];specs=[next(e for e in plan['extents'] if e['id']==key) for key in phase['extent_ids']]
check('phase14:selection original',phase['phase_index']==14 and sel['canonical_extent_ids']==phase['extent_ids']==['e%03d'%i for i in range(197,213)])
parts=[]
for e in specs:
 for j,first in enumerate(range(e['first'],e['last']+1,2097152)):
  size=min(2097152,e['last']+1-first)
  part={k:e[k] for k in ['url','etag','last_modified','object_id','object_index','total_bytes']}
  part.update(id=e['id']+'_p'+str(j),parent_extent_id=e['id'],part_index=j,first=first,last=first+size-1,bytes=size);parts.append(part)
check('phase14:63 derived parts',len(parts)==63 and len(sel['parts'])==63)
for i,(a,b) in enumerate(zip(parts,sel['parts'])):check('phase14:all fields part '+str(i),a==b)
check('phase14:payload bounds',sum(p['bytes'] for p in parts)==phase['body_bytes']==sel['http_body_bytes']==131999498 and sel['new_payload_storage_bytes']==263998996)
C=P['capacity'];CD=json.loads(C['delivery'])
for pin in CD['sources']:pinned('capacity:'+pin['filename'],C['files'][pin['filename']],pin)
check('capacity:peer identity',identity(C['peer'].encode())['git_blob']=='34b0e9be6011b01d2cba1a7b6089e2eb95f0ea8d')
for key,name,git in [('base','shared_terminal_attempt_store.rs',CD['source_preimage']),('tests_base','shared_terminal_attempt_store_tests.rs',CD['tests_preimage'])]:
 fresh=O['capacity_preimages'][name]
 check('capacity:fresh preimage '+name,fresh['sha']==git and fresh['encoding']=='utf-8' and fresh['content']==C[key] and identity(C[key].encode())['git_blob']==git)
text=C['base']
for i,r in enumerate(CD['substitutions']):
 check('capacity:unique forward '+str(i),text.count(r['before'])==1);text=text.replace(r['before'],r['after'],1)
check('capacity:exact forward',text==C['files']['shared_terminal_attempt_store.rs'])
for i,r in reversed(list(enumerate(CD['substitutions']))):
 check('capacity:unique inverse '+str(i),text.count(r['after'])==1);text=text.replace(r['after'],r['before'],1)
check('capacity:exact inverse',text==C['base'])
tests=C['files']['shared_terminal_attempt_store_tests.rs']
check('capacity:old tests exact prefix',tests.startswith(C['tests_base']) and len(tests.splitlines())-len(C['tests_base'].splitlines())==42)
check('capacity:six plus two leaves',len(re.findall(r'^#\[test\]',C['tests_base'],re.M))==6 and len(re.findall(r'^#\[test\]',tests,re.M))==8)
report={'schema':'hepta.root.phase14-capacity-source-reception.v1','candidate_execution':False,'candidate_AST':False,'candidate_compiled':False,'checks':checks,'check_count':len(checks),'failures':[x for x in checks if not x['pass']],'phase14_semantic_read':{'source_lines':417,'protocol_lines':41,'delta_lines':57,'peer_lines':41},'capacity_semantic_read':{'source_lines':210,'tests_lines':153,'contract_lines':30,'peer_lines':48},'scope':'Frozen source, actual request/history bytes and static semantics; no source execution or runtime result'}
(ROOT/'phase14_capacity_ROOT_RECEPTION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'checks':len(checks),'failures':report['failures'],'phase14_actual':False,'capacity_actual':False}))
raise SystemExit(bool(report['failures']))
