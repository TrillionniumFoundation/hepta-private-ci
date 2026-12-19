"""ROOT pure bytes/text/JSON review of a new normal CI gate."""
import hashlib,json,re
from pathlib import Path
R=Path('/tmp/hepta-ndu-root-20261218-recovered');B=Path('/dev/shm/hepta-ndu-repo-audit-publication/terminal_attempt_settlement_actions_v1');p=json.loads((R/'settlement_gate_packet.json').read_text());d=p['delivery'];cfg=json.loads((B/'RUN_ACTIONS.json').read_text());oldcfg=json.loads(p['old_run']);delta=json.loads((B/'EXACT_DELTA.json').read_text());checks=[]
def check(n,v):checks.append({'name':n,'ok':bool(v)})
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
check('delivery_git',ident((B/'DELIVERY.json').read_bytes())['git_blob']=='788cac481dce2dbad5a928561808fce9d6d3eca8')
for row in d['payload']:
 file=B/Path(row['path']).name;b=file.read_bytes();a=ident(b)
 for k in ('bytes','sha256','git_blob'):check(row['path']+':'+k,a[k]==row[k])
 if 'lines' in row:check(row['path']+':lines',len(b.splitlines())==row['lines'])
check('nine_payloads_122882',len(d['payload'])==9 and sum(x['bytes'] for x in d['payload'])==122882)
for kind in ('helper','workflow'):
 check('old_'+kind+'_identity',ident(p['old_'+kind].encode())==delta['old_'+kind])
new_helper=(B/'run_terminal_attempt_settlement_ci.py').read_text();new_workflow=(B/'ndu-terminal-attempt-settlement-engineering-v1.yml').read_text()
forward=p['old_helper']
for i,x in enumerate(delta['helper_replacements']):
 check('helper_forward_unique:'+str(i),forward.count(x['before'])==1);forward=forward.replace(x['before'],x['after'],1)
check('helper_forward',forward==new_helper);inverse=new_helper
for i,x in enumerate(reversed(delta['helper_replacements'])):
 if x['after']:
  check('helper_inverse_unique:'+str(i),inverse.count(x['after'])==1);inverse=inverse.replace(x['after'],x['before'],1)
 else:
  anchor=delta['helper_deleted_block_inverse_anchor'];check('deleted_block_anchor_unique',inverse.count(anchor)==1);inverse=inverse.replace(anchor,x['before']+anchor,1)
check('helper_inverse',inverse==p['old_helper'])
forward=p['old_workflow']
for i,x in enumerate(delta['workflow_replacements']):
 check('workflow_before:'+str(i),forward.count(x['before'])==x['occurrences']);forward=forward.replace(x['before'],x['after'])
check('workflow_forward',forward==new_workflow);inverse=new_workflow
for i,x in enumerate(reversed(delta['workflow_replacements'])):
 check('workflow_after:'+str(i),inverse.count(x['after'])==x['occurrences']);inverse=inverse.replace(x['after'],x['before'])
check('workflow_inverse',inverse==p['old_workflow'])
def func(s,name):
 lines=s.splitlines(keepends=True);found=[i for i,l in enumerate(lines) if re.match(r'\s*def '+re.escape(name)+r'\(',l)];check('unique_function:'+name,len(found)==1);start=found[0];indent=len(lines[start])-len(lines[start].lstrip());end=start+1
 while end<len(lines) and (not lines[end].strip() or len(lines[end])-len(lines[end].lstrip())>indent):end+=1
 while end>start and not lines[end-1].strip():end-=1
 return ''.join(lines[start:end])
for x in delta['unchanged_functions']:check('unchanged_function:'+x['function'],func(p['old_helper'],x['function'])==func(new_helper,x['function']))
oldpins={x['path']:x for x in oldcfg['pins']};pins={x['path']:x for x in cfg['pins']}
check('78_unique_pins_1193634',len(pins)==len(cfg['pins'])==78 and sum(x['bytes'] for x in cfg['pins'])==1193634)
check('all_68_old_paths_preserved',len(oldpins)==68 and set(oldpins)<=set(pins))
check('59_unchanged_9_updated_10_new',sum(oldpins[k]==pins[k] for k in oldpins)==59 and sum(oldpins[k]!=pins[k] for k in oldpins)==9 and len(set(pins)-set(oldpins))==10)
source_files={}
for folder in ('terminal_attempt_settlement_v1','terminal_attempt_config_v1'):
 base=Path('/workspace/hepta-ndu-research/publication_queue/control_theory')/folder
 manifest=json.loads((base/'REVIEW_PACKAGE.json').read_text())
 for x in manifest['sources']:source_files[x['path']]=(base/'files'/x['path']).read_bytes()
check('exact_16_changed_sources',set(source_files)==set(cfg['changed_rust']) and len(source_files)==16)
for name,b in source_files.items():check('actual_final_source_pin:'+name,ident(b)=={k:pins[name][k] for k in ('bytes','sha256','git_blob')})
memory=(R/'settlement_gate_memory_tests.original.rs').read_bytes();memory_path='codex-rs/hepta-agentd/src/shared_terminal_process_memory_tests.rs';check('extra_original_memory_test_source',ident(memory)=={k:pins[memory_path][k] for k in ('bytes','sha256','git_blob')});source_files[memory_path]=memory
check('12_required_actual_names',len(cfg['required_agentd_tests'])==12 and cfg['required_new_test_count']==9 and cfg['required_existing_test_count']==3 and cfg['agentd_total_test_count'] is None)
for binding in cfg['required_test_source_bindings']:
 check('one_declared_match:'+binding['name'],len(binding['matches'])==1)
 row=binding['matches'][0];b=source_files[row['path']];check('actual_declaration:'+binding['name'],ident(b)['git_blob']==row['git_blob'] and len(re.findall(r'\b(?:async\s+)?fn\s+'+re.escape(binding['name'])+r'\s*\(',b.decode()))==1)
for pin in cfg['engineering_sources']:check('engineering_pin:'+pin['path'],ident((B/Path(pin['path']).name).read_bytes())=={k:pin[k] for k in ('bytes','sha256','git_blob')})
check('fixed_source_tree_base',(cfg['source_commit'],cfg['source_tree'],cfg['base_commit'],cfg['source_base_distance'])==('aeea160d0d9070dc733fea2496d15cb8d928bbb7','8f54a4775a308bfee311f58c44e4ef1d1e839ec8','856d7e28dbc5bc5a542535f05688f4f2808e360e',2))
check('whole_agentd_only',cfg['selected_test_crates']==['codex-hepta-agentd'])
check('unchanged_budget',cfg['limits']==oldcfg['limits'])
report={'schema':'hepta.root.terminal-attempt-CI-source-reception.v1','delivery_git':'788cac481dce2dbad5a928561808fce9d6d3eca8','peer_git':'8fc9e7109b39fb864246c747355a04886c827823','checks':checks,'check_count':len(checks),'failed_checks':[x for x in checks if not x['ok']],'source_commit':cfg['source_commit'],'root_full_semantic_read':{'helper':376,'workflow':114,'protocol':72,'peer':29},'source_scope':{'all_16_changed_product_bytes_hashed':True,'all_78_pins_re_fetched_by_ROOT':False,'old_68_tuple_scope_preserved':True,'59_unchanged_9_updated_10_added':True,'two_extra_original_memory_test_leaves_checked':True},'new_execution_authorized_scope':'one fresh fixed-source normal GitHub push, same-source CLI then whole Agentd test/fix/fmt','candidate_executed':False,'actual_tests_run':False,'later_capacity_or_legacy_migration_in_scope':False,'postprocessed_content_tested':False}
(R/'settlement_gate_ROOT_RECEPTION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps({'check_count':len(checks),'failed_checks':report['failed_checks']}))
if report['failed_checks']:raise SystemExit(1)
