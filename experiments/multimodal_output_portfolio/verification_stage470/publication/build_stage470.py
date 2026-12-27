from pathlib import Path
import json
import build_stage448 as h
from build_stage462 import add_ref
from publication_finalize import finalize
B=Path(__file__).resolve().parent;S=B/'root_stage470';BASE='experiments/multimodal_output_portfolio/'
ROOTS={
 'four_modal_training_20261227/recovery_actual_v2r2':'root_modal4_B_actual_v2r2',
 'prospective_modal4_20261227/bridge_v2':'ndu_modal4_prospective_bridge_v2',
 'prospective_modal4_20261227/bridge_peer_v2':'repo_audit_modal4_prospective_bridge_peer_v2',
 'prospective_modal4_20261227/windows_producer_v2':'ndu_modal4_prospective_pipeline_v2',
 'prospective_modal4_20261227/windows_producer_peer_v2':'repo_audit_modal4_prospective_pipeline_peer_v2',
 'multinoise_theory_20261227/covariance_canonical_v1':'ndu_covariance_canonical_stencil_v1',
 'multinoise_theory_20261227/covariance_canonical_peer_v1':'repo_audit_covariance_canonical_stencil_peer_v1'}
P={k:BASE+k for k in ROOTS};P['bridge_install']=BASE+'prospective_modal4_20261227/bridge_source_install_v2';P['verification']=BASE+'verification_stage470/publication'
def load(p):return json.loads(Path(p).read_bytes())
def check(p,v):assert {k:h.pin(Path(p).read_bytes())[k] for k in ('bytes','sha256')}=={k:v[k] for k in ('bytes','sha256')},str(p)
def main():
 S.mkdir(exist_ok=True);assert not(S/'PUBLICATION_STATE.json').exists(),'Resume frozen publication'
 h.S=S;h.F=S/'files';h.mapping={};h.add=add_ref
 prior=load(B/'root_stage469/PUBLICATION_STATE.json');assert prior['verified'] and prior['commit']=='5a30d1b9b61ca0d2880a59d57be1ffe96413d6df'
 for folder in ('ndu_modal4_prospective_bridge_v2','ndu_modal4_prospective_pipeline_v2'):
  for n,v in load(B/folder/'SOURCE_MANIFEST.json')['files'].items():check(B/folder/n,v)
 assert load(B/'root_modal4_B_actual_v2r2/ROOT_PUBLIC_RESULT_ANALYSIS.json')['passed']
 assert load(B/'ndu_covariance_canonical_stencil_v1/EXACT_CHECKS.json')['checks_passed']==154
 for prefix,folder in ROOTS.items():h.directory(BASE+prefix,B/folder,exclude=('UPLOADS.private.json',))
 prep=Path('/tmp/repo_audit_29c21622cfa1_modal4_prospective_bridge_sourceprep_v2')
 for n,v in load(prep/'PUBLICATION_INDEX.json')['files'].items():check(v['path'],v);h.add(P['bridge_install']+'/'+n,v['path'])
 for n in ('PUBLICATION_INDEX.json','HANDOFF.json','READY.json'):
  if (prep/n).is_file() and P['bridge_install']+'/'+n not in h.mapping:h.add(P['bridge_install']+'/'+n,prep/n)
 for n in ('build_stage470.py','analyze_modal4_B2_470.py','prepare_modal4_B_recovery469.py','root_verified_immutable_cache_relocation_470.json','publication_finalize.py'):h.add(P['verification']+'/'+n,B/n)
 now=load(S/'TIME.json')['recorded_at_utc'];ledger=load(prior['files'][BASE+'RESEARCH_BLOCKERS_20261225.json']['local'])
 ledger.update(schema='hepta.output-portfolio.research-blockers.v52',recorded_at_utc=now,research_head=prior['commit'],source_observation_commit=prior['commit'],all_original_blockers_closed=False,twenty_hours_continuous_research_claimed=False,scheduled_continuation_tasks_created=0,previous_ledger={'commit':prior['commit'],'path':BASE+'RESEARCH_BLOCKERS_20261225.json'})
 for row in ledger['items']:
  if row['id']=='true_four_modality_control_hamiltonian_and_allocation':
   row['status']='B2_actual_success_fixed50_verified_dynamic_gap_localized_checkpoint_export_next'
   row['observed']+='\nStage470: B2 actual0 complete267/0,244.760s; cumulative435.502s. Full public RESULT:76 arrays/128 hard scores/50 menu. Shared static mask9=.8164151459538317;Direct=.8163727833400132;shared dynamic=.7401673022938778. Fixed-action-table optimum remains pointwise below best static; action set/prefix cost and policy optimization are next. BridgeV2 actual source install and seven-window source peer passed. Actual checkpoint export/GPU/N7 remain.'
   row['evidence']=list(dict.fromkeys(row.get('evidence',[])+list(P.values())))
 ledger['current_source_and_agent_observations']={'four_modal':'B2 succeeds; public result fully read. Independent B full archives/typed admission follows in exporter. Original failed B retained.','dynamic_control':'Saved action-table optimum is Stop; current forced mask15 prefix plus critic remains below shared mask9.','prospective':'BridgeV2 deployed; seven-window source reviewed. Exact checkpoint freeze/transport precedes inputs. No N7 run yet.','theory':'Covariance-canonical radial stencil proof and154 exact checks independently reviewed; new native integration remains.','cloud':'Owned FREE T4 past probe succeeded; later metadata job UNKNOWN with same-job read-only recovery. Explicit GPU asset/route source being finalized.','main_and_HIA_refs_changed':False,'private_target_bodies_published':False,'all_original_blockers_closed':False}
 h.own(BASE+'RESEARCH_BLOCKERS_20261225.json',h.enc(ledger));h.own(BASE+'PROGRESS_470_ZH.md',(B/'PROGRESS_470_ZH.md').read_bytes());finalize(470,prior,P,now)
if __name__=='__main__':main()
