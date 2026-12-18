"""Independent exact-text and prior-evidence inspection; no candidate execution."""
import hashlib,json,re,zipfile
from pathlib import Path
R=Path('/tmp/hepta-ndu-root-20261218-recovered')
B=Path('/dev/shm/hepta-ndu-repo-audit-publication/sequence_cache_postprocess_v1')
D=json.loads((B/'DELIVERY.json').read_text());cfg=json.loads((B/'RUN_ACTIONS.json').read_text());delta=json.loads((B/'EXACT_DELTA.json').read_text());checks=[]
def check(n,v):checks.append({'name':n,'ok':bool(v)})
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
check('delivery_git',ident((B/'DELIVERY.json').read_bytes())['git_blob']=='cfc26c17f1ab37436e15741e00d3acd67189e10b')
pre=D['suggested_repository_directory']
for row in D['files']:
 local=row['path'][len(pre)+1:] if row['path'].startswith(pre+'/') else Path(row['path']).name
 a=ident((B/local).read_bytes())
 for k in ('bytes','sha256'):check(local+':'+k,a[k]==row[k])
 check(local+':git',a['git_blob']==row['sha'])
 if 'lines' in row:check(local+':lines',len((B/local).read_bytes().splitlines())==row['lines'])
check('eleven_payloads_287250',len(D['files'])==11 and sum(x['bytes'] for x in D['files'])==287250)
with zipfile.ZipFile('/dev/shm/hepta-ndu-repo-audit-publication/cache_v3_actual_50373299389/original_artifact.zip') as z:
 old_helper=z.read('gate/engineering/experiments/multimodal_output_portfolio/control/continuation_20261217/sequence_cache_actions_v3/run_sequence_cache_ci.py').decode()
 old_workflow=z.read('gate/engineering/.github/workflows/ndu-sequence-cache-engineering-v3.yml').decode()
 prior_map={'receipt.json':'gate/execution_receipt.json','junit.xml':'gate/junit.xml','workflow_context.json':'workflow_context.json','RUN_ACTIONS.original.json':'gate/engineering/experiments/multimodal_output_portfolio/control/continuation_20261217/sequence_cache_actions_v3/RUN_ACTIONS.json'}
 for name,oldpath in prior_map.items():
  b=(B/'prior'/name).read_bytes();check('prior_exact_original:'+name,b==z.read(oldpath));check('prior_new_pin:'+name,ident(b)==cfg['prior_evidence'][name])
 old_cfg=json.loads(z.read(prior_map['RUN_ACTIONS.original.json']));old_receipt=json.loads(z.read('gate/execution_receipt.json'))
 for k in ('pins','changed_rust','packages','required_tests'):check('same_original_config:'+k,cfg[k]==old_cfg[k])
 check('actual_source_pins',cfg['pins']==[{k:p[k] for k in ('path','bytes','sha256','git_blob')} for p in old_receipt['verified_pins'] if p['scope']=='source'])
new_helper=(B/'run_sequence_cache_postprocess.py').read_text();new_workflow=(B/'ndu-sequence-cache-postprocess-v1.yml').read_text()
forward=old_helper
for i,x in enumerate(delta['helper_replacements']):
 off=x['offset'];check('helper_before:'+str(i),forward[off:off+len(x['before'])]==x['before']);forward=forward[:off]+x['after']+forward[off+len(x['before']):]
check('helper_full_forward',forward==new_helper);inverse=new_helper
for i,x in enumerate(reversed(delta['helper_replacements'])):
 off=x['offset'];check('helper_after:'+str(i),inverse[off:off+len(x['after'])]==x['after']);inverse=inverse[:off]+x['before']+inverse[off+len(x['after']):]
check('helper_full_inverse',inverse==old_helper)
forward=old_workflow
for i,x in enumerate(delta['workflow_replacements']):
 check('workflow_before_count:'+str(i),forward.count(x['before'])==x['count']);forward=forward.replace(x['before'],x['after'])
check('workflow_full_forward',forward==new_workflow);inverse=new_workflow
for i,x in enumerate(reversed(delta['workflow_replacements'])):
 check('workflow_after_count:'+str(i),inverse.count(x['after'])==x['count']);inverse=inverse.replace(x['after'],x['before'])
check('workflow_full_inverse',inverse==old_workflow)
def function_text(text,name):
 lines=text.splitlines(keepends=True);found=[i for i,l in enumerate(lines) if re.match(r'\s*def '+re.escape(name)+r'\(',l)]
 if len(found)!=1:raise ValueError('function unique '+name)
 start=found[0];indent=len(lines[start])-len(lines[start].lstrip());end=start+1
 while end<len(lines):
  l=lines[end]
  if l.strip() and len(l)-len(l.lstrip())<=indent:break
  end+=1
 while end>start and not lines[end-1].strip():end-=1
 return ''.join(lines[start:end])
for name in delta['functions_byte_identical']:check('unchanged_function:'+name,function_text(old_helper,name)==function_text(new_helper,name))
for pin in cfg['engineering_sources']:
 local=B/Path(pin['path']).name;check('new_engineering_pin:'+pin['path'],ident(local.read_bytes())=={k:pin[k] for k in ('bytes','sha256','git_blob')})
check('same_fixed_source',(cfg['source_commit'],cfg['source_tree'],cfg['base_commit'])==('f6c34307bdd884b577783bac6e5617779eaaaae9','d0f02b1772c101b8aea870df5e1fe3b1b362dfce','c3955df63675bcfdb759974d914d585e21980731'))
check('new_event_only',D['old_workflows_or_RUN_modified'] is False)
report={'schema':'hepta.root.cache-postprocess-source-reception.v1','delivery_git':'cfc26c17f1ab37436e15741e00d3acd67189e10b','prior_actual_ROOT_report':'8be2b484c50956a5ec69435cfe11d3bc56d782ad','checks':checks,'check_count':len(checks),'failed_checks':[x for x in checks if not x['ok']],'semantic_read_full':{'helper':400,'workflow':114,'protocol':73,'peer':39},'execution_authorized_scope':'one new ordinary GitHub push: fixed original source, just fix then just fmt, no old-run retry, no CLI/test reexecution','time_budget':{'job_minutes':45,'step_minutes':36,'absolute_command_seconds':2040,'fix_seconds':1800,'fmt_seconds':120,'command_cleanup_seconds':2,'final_capture_command_seconds':90,'all_python_work_hard_bounded_by_internal_deadline':False},'candidate_code_executed':False,'prior_236_testcases_verified':True,'future_postimage_tested':False,'nonempty_patch_requires_review':True}
(R/'cache_post_source_ROOT_RECEPTION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ('check_count','failed_checks')}))
if report['failed_checks']:raise SystemExit(1)
