"""ROOT-owned UTF-8/hash/text review; no Rust execution."""
import base64, difflib, hashlib, json
from pathlib import Path
R=Path('/tmp/hepta-ndu-root-20261218-recovered')
B=Path('/workspace/hepta-ndu-research/publication_queue/control_theory/terminal_attempt_config_v1')
p=json.loads((R/'config_packet.json').read_text());d=p['delivery'];checks=[]
def check(n,v): checks.append({'name':n,'ok':bool(v)})
def ident(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),'lines':len(b.splitlines())}
for x in d['sources']+d['documents']:
 b=(B/'files'/x['path'] if x in d['sources'] else B/x['path']).read_bytes()
 for k,v in ident(b).items(): check(x['path']+':'+k,v==x[k])
fresh={x['path']:x for x in p['fresh']}
delta=json.loads((B/'EXACT_DELTA.json').read_text());added=removed=0
check('ten_deltas',len(delta['changes'])==10)
for x in d['sources']:
 new=(B/'files'/x['path']).read_text();old='';f=fresh[x['path']]['result']
 if x['base_blob']:
  old=(B/'preimages'/x['path']).read_text();actual=f['structuredContent'];raw=actual['content']
  fb=base64.b64decode(raw) if actual.get('encoding')=='base64' else raw.encode()
  check(x['path']+':fresh_preimage',fb==old.encode() and ident(fb)['blob']==x['base_blob']==actual['sha'])
  changes=[c for c in delta['changes'] if Path(c['path']).name==Path(x['path']).name];forward=old
  for i,c in enumerate(changes):
   if c.get('operation')=='prefix': forward=c['after']+forward
   elif c.get('operation')=='append': forward=forward+c['after']
   else:
    check(x['path']+':unique_forward:'+str(i),forward.count(c['before'])==1);forward=forward.replace(c['before'],c['after'],1)
  check(x['path']+':forward',forward==new);inverse=new
  for i,c in enumerate(reversed(changes)):
   if c.get('operation')=='prefix':
    check(x['path']+':prefix_inverse',inverse.startswith(c['after']));inverse=inverse[len(c['after']):]
   elif c.get('operation')=='append':
    check(x['path']+':append_inverse',inverse.endswith(c['after']));inverse=inverse[:-len(c['after'])]
   else:
    check(x['path']+':unique_inverse:'+str(i),inverse.count(c['after'])==1);inverse=inverse.replace(c['after'],c['before'],1)
  check(x['path']+':inverse',inverse==old)
 else: check(x['path']+':fresh_absence',f.get('isError') and f.get('structuredContent',{}).get('error_code')=='NOT_FOUND')
 for op,a,b,c,e in difflib.SequenceMatcher(None,old.splitlines(),new.splitlines(),autojunk=False).get_opcodes():
  if op in ('replace','delete'): removed+=b-a
  if op in ('replace','insert'): added+=e-c
check('six_sources_93237',len(d['sources'])==6 and sum(x['bytes'] for x in d['sources'])==93237)
check('source_delta_136_8',(added,removed)==(136,8))
report={'schema':'hepta.root.terminal-attempt-config-reception.v1','delivery_git':'436581e282bdc2df887a9c004dc92e1c339a9474','peer_git':'bfcef0879583852a69a7c27d27430bb9c51b5f74','fresh_parent':p['fresh_parent'],'checks':checks,'check_count':len(checks),'failed_checks':[x for x in checks if not x['ok']],'added':added,'removed':removed,'root_semantic_scope':{'new_bootstrap_full':64,'contract_full':39,'all_ten_changes':True,'existing_config_identity_writer_lock_and_attachment':True,'six_existing_files_full_semantic_claim':False},'compiled':False,'tests_run':False,'no_candidate_execution':True,'legacy_training_migrated':False,'non_unix_old_bootstrap_preserved':True,'missing_history_not_reset':True,'recovery_read_only':True}
(R/'config_ROOT_RECEPTION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ('check_count','failed_checks','added','removed')}))
if report['failed_checks']:raise SystemExit(1)
