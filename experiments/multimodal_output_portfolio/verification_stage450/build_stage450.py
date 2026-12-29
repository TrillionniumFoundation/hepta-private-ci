"""Freeze completed finite oracle/C audit and explicit full-modal control model."""
from pathlib import Path
import json
import build_stage448 as helper

B=Path(__file__).resolve().parent
S=B/'root_stage450'
BASE='experiments/multimodal_output_portfolio/'
PREFIX={
 'oracle_actual':BASE+'actor72_hard_generation_20261226/payoff_oracle_adapter_v2/actual_first_success_v1',
 'c_independent':BASE+'actor72_hard_generation_20261226/actual_composed_consumer_v1/independent_readonly_v1',
 'formulation':BASE+'research_formulation_20261227/merton_fullmodal_semantics_v1',
 'continuous_read':BASE+'continuous_allocation_20261225/fixed_source_reread_v1',
 'main_observation':BASE+'repository_audit_20261227/main_e97_single_commit_observation_v1',
}

def main():
 S.mkdir(exist_ok=True)
 assert not (S/'PUBLICATION_STATE.json').exists(), 'Resume existing frozen state'
 helper.S=S;helper.F=S/'files';helper.mapping={}
 add,directory,own=helper.add,helper.directory,helper.own
 prior=json.loads((B/'root_stage449/PUBLICATION_STATE.json').read_text())
 assert prior['verified'] and prior['commit']=='a1c91a2a82cdc5f0dd1a816dab9b10aba1303f4c'
 for d,name in [('root_oracle_actual_v2','ROOT_COMPLETE_REVIEW.json'),('root_c_readonly_review_v1','ROOT_COMPACT_REVIEW.json')]:
  assert json.loads((B/d/name).read_text())['passed']
 directory(PREFIX['oracle_actual'],B/'root_oracle_actual_v2')
 c=B/'repo_audit_actor72_c_readonly_v1'
 ci=json.loads((c/'COMPACT_PUBLICATION_INDEX.json').read_text())
 for row in ci['files']:
  raw=Path(row['path']).read_bytes();info=helper.pin(raw)
  assert (len(raw),info['sha256'])==(row['bytes'],row['sha256'])
  path=PREFIX['c_independent']+'/'+row['publication_path']
  if row['publication_path'].endswith('.npy'):
   target=helper.F/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
   assert path not in helper.mapping
   helper.mapping[path]={'local':str(target),**info,'encoding':'base64'}
  else:add(path,row['path'])
 for name in ['COMPACT_AUDIT.zip','COMPACT_PUBLICATION_INDEX.json','FINAL_HANDOFF.json']:
  add(PREFIX['c_independent']+'/'+name,c/name)
 directory(PREFIX['c_independent']+'/root_review',B/'root_c_readonly_review_v1')
 directory(PREFIX['formulation'],B/'root_merton_model_semantics_v1')
 directory(PREFIX['continuous_read'],B/'root_continuous_prior_review_v1')
 directory(PREFIX['main_observation'],B/'root_main_update_observation_450')
 add(BASE+'verification_stage450/build_stage450.py',Path(__file__))
 now=json.loads((S/'TIME.json').read_text())['recorded_at_utc']
 ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_text())
 ledger.update(schema='hepta.output-portfolio.research-blockers.v32',recorded_at_utc=now,
  research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,
  twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,
  previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 changes={
  'hard_output_actor72_generation_and_cache':(
   'separate_actual_C_success_independently_verified_858_checks_all_72_gradient_words',
   'Separate readonly normal1a2b58e47d5-d253-390ed succeeded0,982/0,858checks. Root verified full59-member compact and72original F64 bars; direct whole-SHA of28,537,509-byte full audit retained remote. No newFD/native/model. OriginalGfailure remains unchanged.', 'c_independent'),
  'fixed_hard_payoff_portfolio_relaxation_bound':(
   'finite_floor_oracle_actual_passed_strict_negative_external_CE_upper_bound_for_fixed_two_rows',
   'Normal1a2b5911891-d253-39178 succeeded0,1221/0,5returns,1.0054864s. Full66-member1,038,965BZIP independently verified;30rational recurrences and10uniqueEmitminima checked. Exactnormalized-p floor-relaxation CEgapupper=-17761071584665721570912117/9903520314283042199192993792. Distinct fromoriginalIEEEloglaw andrecursiveNDU. Analytic floorcostbound=-113/64000.', 'oracle_actual'),
  'continuous_physical_portfolio':(
   'both_seeds_completed_no_gain_existing_two_actuator_scope_rechecked',
   'Three fixedcommit source/docs plusoriginal manifest/results reread withGitblob/SHA equality. Existingcontinuousportfolio is2physicalactuators in2segments,token/image task; it does not implement4independentmodalresources. No oldscience rerun.', 'continuous_read'),
 }
 for row in ledger['items']:
  if row['id'] in changes:
   status,observed,which=changes[row['id']]
   row['status']=status;row['observed']+='\nStage450: '+observed
   row['evidence']=list(dict.fromkeys(row.get('evidence',[])+[PREFIX[which]]))
 ledger['items'].append({'id':'true_four_modality_control_hamiltonian_and_allocation',
  'status':'state_and_forward_semantics_defined_affine_vertex_and_quadratic_KKT_derived_actual_four_modal_controls_open',
  'observed':'Four output heads do not establish four independent control operations. An affineHamiltonian over a simplex admits a vertexoptimum. A stated shared-noise/curved-cost/risk-driver model yields explicitquadraticK andKKT; independent sqrt(a) modalclocks generallyyieldaffinequadraticvariation instead. Conditions onactualnaturalvalue/model remainopen.',
  'exit':'Execute genuine4modal/crossmodal actions inonebudgetedHepta state; calibratecontrolledlaw,costs,recursiveNDU andsolver class; showheldoutgain overstrongstatic withallcosts. Do not substituteoldtwo-actuator allocation.',
  'evidence':[PREFIX['formulation']+'/FORMULATION_AND_IMPLEMENTATION_ZH.md',PREFIX['continuous_read']]})
 ledger['current_source_and_agent_observations']={
  'actual_G_status':'FAILED1 preserved; complete returned science independently read back',
  'actual_C_status':'SUCCEEDED0; independent858checks andall72gradientwords passed',
  'actual_oracle_status':'SUCCEEDED0; strictnegativefiniteexternalCErelaxation; full66archiveverified',
  'actual_hard_NDU_actor_first_run':'not yet executed atfreeze; executor underpreparation',
  'actual_new_shared_text_head_training':'not yet executed atfreeze; implementation ongoing',
  'numeric_worker':'newentry underreview; knownforced-log-policy finitecheck blocker identified beforefirstscience',
  'main_observed_single_commit':'e97eadd75d6da5222614c97b18b021cb025544c8; notfullintermediatedeltaaudit',
  'all_original_blockers_closed':False}
 own(BASE+'RESEARCH_BLOCKERS_20261225.json',helper.enc(ledger))
 own(BASE+'PROGRESS_450_ZH.md',(B/'PROGRESS_450_ZH.md').read_bytes())
 known=set()
 for n in [445,446,447,448,449]:
  known.update(x['git_blob_sha'] for x in json.loads((B/f'root_stage{n}/PUBLICATION_STATE.json').read_text())['files'].values())
 large,seen,groups,group,size=[],set(),[],[],0
 for path,item in sorted(helper.mapping.items()):
  if item['git_blob_sha'] in known:
   entry={'path':path,'mode':'100644','type':'blob','sha':item['git_blob_sha']}
  elif item['encoding']=='base64' or item['bytes']>100000:
   if item['git_blob_sha'] not in seen:
    large.append({'path':path,**item});seen.add(item['git_blob_sha'])
   entry={'path':path,'mode':'100644','type':'blob','sha':item['git_blob_sha']}
  else:entry={'path':path,'mode':'100644','type':'blob','content':Path(item['local']).read_text()}
  n=len(json.dumps(entry).encode())
  if group and (size+n>160000 or len(group)>=80):groups.append(group);group,size=[],0
  group.append(entry);size+=n
 if group:groups.append(group)
 for i,rows in enumerate(groups):(S/f'GROUP_{i:02d}.json').write_bytes(helper.enc(rows))
 state={'parent':prior['commit'],'parent_tree':prior['tree'],'prefixes':PREFIX,
  'expected_subtrees':{k:helper.subtree(p) for k,p in PREFIX.items()},'files':helper.mapping,'large':large,
  'group_count':len(groups),'groups_completed':0,'blobs_created':[],'tree':prior['tree'],'commit':None,
  'branch_updated':False,'recorded_at_utc':now}
 (S/'PUBLICATION_STATE.json').write_bytes(helper.enc(state))
 print(json.dumps({'files':len(helper.mapping),'bytes':sum(x['bytes'] for x in helper.mapping.values()),
  'large':[(x['path'],x['bytes']) for x in large],'groups':len(groups),'subtrees':state['expected_subtrees']}))

if __name__=='__main__':main()
