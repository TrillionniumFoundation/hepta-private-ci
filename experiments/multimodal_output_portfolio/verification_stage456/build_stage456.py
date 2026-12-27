"""Freeze full head verification, actual runtime repair qualification and live HIA contract."""
from pathlib import Path
import json
import build_stage448 as h
from publication_finalize import finalize
B=Path(__file__).resolve().parent; S=B/'root_stage456'; BASE='experiments/multimodal_output_portfolio/'
P={'head':BASE+'hard_text_head_20261227/complete_independent_readback_v3',
   'runtime':BASE+'runtime_worker_20261227/normal_identity_repair_v2r2',
   'hia':BASE+'hia_integration_20261227/live_contract_v1',
   'verification':BASE+'verification_stage456'}
def add_reference(path,origin):
 raw=Path(origin).read_bytes()
 if path in h.mapping:raise ValueError('Duplicate publication path '+path)
 binary=Path(origin).suffix in ('.zip','.gz','.bin','.zlib')
 if not binary:raw.decode('utf-8')
 h.mapping[path]={'local':str(Path(origin).resolve()),**h.pin(raw),'encoding':'base64' if binary else 'utf-8'}
def main():
 S.mkdir(exist_ok=True);assert not (S/'PUBLICATION_STATE.json').exists()
 h.S=S;h.F=S/'files';h.mapping={};h.add=add_reference
 prior=json.loads((B/'root_stage455/PUBLICATION_STATE.json').read_bytes())
 assert prior['verified'] and prior['commit']=='6e8e32736b879f4a5d1db4bb52f95a44b1deb0ed'
 for d,n in [('root_runtime_numeric_v2_review','ROOT_REVIEW.json'),('root_missing_text_full_review_v1','ROOT_FULL_REVIEW.json')]:
  assert json.loads((B/d/n).read_bytes())['passed']
 d=B/'runtime_hia_numeric_dispatch_profile_v2';idx=json.loads((d/'PUBLICATION_INDEX.json').read_bytes())
 for r in idx['files']:h.add(P['runtime']+'/'+r['relative_path'],r['absolute_path'])
 for n in ['READY_HANDOFF.json','PUBLICATION_INDEX.json','FROZEN_SOURCE_PACKET.json','ROOT_REVIEW_PACKET.json','COMPACT_FILE_MANIFEST.json','SOURCE_AND_ACTUAL_COMPACT.zip']:
  path=P['runtime']+'/'+n
  if path not in h.mapping:h.add(path,d/n)
 h.directory(P['runtime']+'/root_review',B/'root_runtime_numeric_v2_review')
 d=B/'repo_audit_missing_text_actual_readonly_v3';idx=json.loads((d/'PUBLICATION_INDEX.json').read_bytes())
 for r in idx['entries']:
  p=Path(r['path'])
  relative=p.relative_to(d) if p.is_relative_to(d) else Path('predecessors')/p.relative_to(B)
  if 'full_readback_originals' not in relative.parts:h.add(P['head']+'/'+relative.as_posix(),p)
 for n in ['FINAL_HANDOFF.json','PUBLICATION_INDEX.json','REVIEW_ZH.md']:
  path=P['head']+'/'+n
  if path not in h.mapping:h.add(path,d/n)
 selected=['READBACK_RESULT.json','FILE_MANIFEST.json','PROCESS.json','OBJECTIVE_REVIEW.json',
  'COMPLETE_OWNER_WORD_REVIEW.json','EXACT_SAVED_PAYOFF_REVIEW.json','TARGET_RELEASE_REVIEW.json',
  'PRIOR_READONLY_FAILURE_REVIEW.json','SECOND_READONLY_FAILURE_REVIEW.json','originals/science/RESULT.json']
 for n in selected:h.add(P['head']+'/full_readback_originals/'+n,d/'full_readback_originals'/n)
 h.own(P['head']+'/PUBLICATION_LAYOUT.json',h.enc({'all_86_originals':'transport_download/first_readback_v3.original.zip.gz',
  'decompressed_ZIP_bytes':27528552,'decompressed_ZIP_sha256':'1b015f4b822c9190a4687052aa7e80bcec66aa1b201a6b5509197e121db64bdc',
  'additional_flat_originals':selected,'all_members_root_SHA_CRC_EOF_verified':True,'complete_index':'PUBLICATION_INDEX.json',
  'large_scientific_originals_retained_on_rog':True}))
 h.directory(P['head']+'/root_review',B/'root_missing_text_full_review_v1')
 h.directory(P['hia'],B/'root_live_hia_capability_v1')
 h.add(P['verification']+'/build_stage456.py',B/'build_stage456.py')
 h.add(P['verification']+'/publication_finalize.py',B/'publication_finalize.py')
 h.add(P['verification']+'/PRE_FREEZE_COPY_FAILURE.json',S/'PRE_FREEZE_COPY_FAILURE.json')
 h.add(P['verification']+'/PUBLISHED_TRANSPORT_CACHE_COMPACTION.json',B/'root_published_group_cache_compaction.json')
 now=json.loads((S/'TIME.json').read_bytes())['recorded_at_utc']
 ledger=json.loads(Path(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local']).read_bytes())
 ledger.update(schema='hepta.output-portfolio.research-blockers.v38',recorded_at_utc=now,research_head=prior['commit'],
  source_observation_commit=prior['commit'],all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,
  scheduled_continuation_tasks_created=0,previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 changes={
  'ordinary_product_integration_and_ci':('normal_identity_repair_v2r2_actual_interface_passed_ready_for_corrected_scientific_execution',
   'Actual qualification1a2b5f87867-d253-3a27b succeeded0 complete532/0;36CAS6780109B/835449tensor84leaf admitted;0 science. Root1753checks all253source/412compactmembers,production limitsand223workermembersunchanged. Original scienceV1 andpreparationFAILED preserved.','runtime'),
  'actual_hard_text_quality_bottleneck':('actual_head_complete_independent11211_and_root430_readback_passed_same_owner_dynamic_still_dominated',
   'Root141identities,full86member27.5MBZIP andscientificRESULT verified;184payload/twofull829287wordowners9714changedwords. Static.970968194560948 vsdynamicNDU.8357027389417868. All42exactpathssamestaticdominated. Rows8/9exposeddevelopment only.','head')}
 for r in ledger['items']:
  if r['id'] in changes:
   status,obs,key=changes[r['id']];r['status']=status;r['observed']+='\nStage456: '+obs
   r['evidence']=list(dict.fromkeys(r.get('evidence',[])+[P[key]]))
 ledger['current_source_and_agent_observations']={'main_complete_inventory_commit':'fa24ba17912cf340026b16662e2a3682af198858',
  'main_and_HIA_refs_changed':False,'runtime_repair_qualification':'actual passed;corrected science notstarted atfreeze',
  'head_independent_audit':'11211passed;root fullarchive430checks passed',
  'live_selected_HIA':'program.v8 direct-linux-x86_64.v1 integer/bool/buffer contract;no native F64 in this catalog',
  'T_experiment':'public original inputs installed;source andtargetpreparation inprogress',
  'raw_log_mass_bridge':'22originalarrayprojectionavailable;exact rationalproofinprogress',
  'all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger))
 h.own(BASE+'PROGRESS_456_ZH.md',(B/'PROGRESS_456_ZH.md').read_bytes())
 finalize(456,prior,P,now)
if __name__=='__main__':main()
