"""Evidence aggregation only; no scientific execution."""
import hashlib
import json
from pathlib import Path
B=Path(__file__).resolve().parent
E=Path('/tmp/hepta-wsp-9b72/neuron_audit_e')
def read(p): return json.loads(p.read_bytes())
def pin(p):
    x=p.read_bytes();return {'file':p.name,'bytes':len(x),'sha256':hashlib.sha256(x).hexdigest()}
def save(p,d):
    with p.open('x') as f: f.write(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
def main():
    s=read(B/'SOLVE_RESULT.original.json');r=read(B/'evaluation/RESULT.original.json');a=read(B/'evaluation/INDEPENDENT_RESULT_REVIEW.public.json')
    phases=[]
    for name,file,extra in [
      ('math_v1','QUALIFICATION.original.json',{'tests':8,'synthetic_GD_steps':1024,'additional_synthetic_autograd_calls':1}),
      ('math_v2','QUALIFICATION_V2.original.json',{'tests':9,'synthetic_GD_steps':1024,'additional_synthetic_autograd_calls':1}),
      ('replay_qualification','evaluation/QUALIFICATION.original.json',{'tests':5,'synthetic_Predictor_calls':40}),
      ('TRAIN_solve_once','SOLVE_RESULT.original.json',{'real_head_GD_steps':2048,'real_Predictor_calls':0,'real_checkpoint_loads':4}),
      ('five_split_replay_once','evaluation/RESULT.original.json',{'real_head_GD_steps':0,'real_Predictor_calls':2080,'real_checkpoint_loads':4,'edits':24,'restores':24,'restore_batches':960})]:
        d=read(B/file);phases.append({'phase':name,'wall_seconds':d['wall_seconds'],'CPU_seconds':d['CPU_seconds'],'peak_memory_bytes':d.get('peak_rss_bytes',int(d.get('cgroup_terminal',{}).get('memory.peak',0))),**extra})
    ef={}
    fields=('wall_seconds','CPU_seconds','children_CPU_seconds','peak_rss_bytes','bytes_received','download_attempts','source_rows','selected_rows','candidate_audio_decodes','resampled_rows','model_calls','scientific_quality_evaluations','synthetic_FLAC_encodes','synthetic_FLAC_decode_invocations')
    for n in ('ACQUISITION_RESULT','PREPARATION_RESULT','PREPROCESS_QUALIFICATION','WRAPPER_QUALIFICATION','POSTCHECK'):
        d=read(E/(n+'.public.json'));ef[n]={k:d[k] for k in fields if k in d}
    ef['textual_exposure_scan_wall_seconds']=[read(E/n)['elapsed_seconds'] for n in ('WORKSPACE_EXPOSURE_QUERY.private.json','WORKSPACE_HIDDEN_EXPOSURE_QUERY.private.json')]
    ef['original_scalar_E_224_batch_plan_executed']=False
    cost={'schema':'hepta.head-refit.cost-ledger.public.v1','recorded_phases':phases,
      'science_wall_seconds':s['wall_seconds']+r['wall_seconds'],'science_CPU_seconds':s['CPU_seconds']+r['CPU_seconds'],
      'qualification_plus_science_recorded_wall_seconds':sum(x['wall_seconds'] for x in phases),
      'qualification_plus_science_recorded_CPU_seconds':sum(x['CPU_seconds'] for x in phases),
      'direct_six_gamma_and_preparation_CPU_seconds':a['solver_review']['direct_grid_and_preparation_CPU_seconds'],
      'direct_six_gamma_and_preparation_wall_seconds':a['solver_review']['direct_grid_and_preparation_wall_seconds'],
      'additional_GD_2048_steps_CPU_seconds':a['solver_review']['additional_GD_CPU_seconds'],
      'additional_GD_2048_steps_wall_seconds':a['solver_review']['additional_GD_wall_seconds'],
      'cost_allocation':s['arms'][0]['cost_allocation'],'actual_math_counts':s['counts']['math'],
      'candidate_payload_bytes_private':51118080,'diagnostic_bytes':1735987,'solve_private_output_bytes':s['private_output_bytes'],
      'candidate_manifest_bytes':27021,'solve_result_bytes':111592,'replay_result_bytes':1074787,
      'checkpoint_payload_PCM_bytes_published_to_git':0,'external_data_preparation':ef,
      'independent_review':{k:a[k] for k in ('review_wall_seconds','review_CPU_seconds','additional_checkpoint_loads','additional_model_forward_calls','additional_gradient_calls')},
      'not_measured_as_complete_totals':['MCP/SSH transport and staging wall/CPU','all custody hashing/documentation wall/CPU','agent reasoning tokens/financial charges','previous A/B/C/D/representation or separate native shadow costs'],
      'billing_amount':None,'GPU_allocated_for_G':False,
      'resource_scope':'Original authorized ROG CPU lineage; one core, 2 GiB cap, nice 15. No new G GPU reservation.',
      'scope':'Process-stage timings only; not complete end-to-end wall or equal-budget full-backbone BP comparison.'}
    save(B/'COST_LEDGER.public.json',cost)
    attempts=[]
    for n,p in [('TRAIN_solve_once',B/'SOLVE_EXECUTION_RECEIPTS.private.json'),('five_split_replay_once',B/'evaluation/EXECUTION_RECEIPTS.private.json')]:
        d=read(p);attempts.append({'attempt':n,'request_digest':d['launch']['job']['request_digest'],**{k:d['status'][k] for k in ('state','exit_code','output_complete','output_durable','terminal_publication_confirmed','automatic_retry')},'retained_private_receipt':pin(p)})
    history={'schema':'hepta.head-refit.history.public.v1','scientific_attempts':attempts,'science_reruns':0,'quality_based_reselection':False,
      'issues':[
       {'id':'math_v1_length_boundary','phase':'independent review before any real solve','finding':'V1 truncated lengths for groups but retained input dtype for masks; fractional lengths could silently mismatch the objective.','fix':'V2 requires detached CPU int64 lengths and adds fractional/float/int32/zero/out-of-range rejection tests.','v1_tests_passed':8,'v2_tests_passed':9,'v1_real_scientific_runs':0,'v1_originals_retained':True},
       {'id':'LOO_count_semantics','phase':'before freeze','finding':'Old output_coordinates counted valid scored elements, not all tanh elements.','fix':'V2 separately records scored coordinates, executed tanh elements and surrogate objective forwards.'},
       {'id':'candidate_readback_transport','phase':'after successful solve','finding':'Four of 24 parallel file_info observations errored or were rejected; same-path sequential reads reconciled all four.','all_24_byte_SHA_pass':True,'science_reruns':0,'retained_private_receipt':pin(B/'CANDIDATE_FILEINFO_RECONCILIATION.private.json')},
       {'id':'non_dispatch_tool_interruptions','finding':'Some local/read-only tool calls aborted before dispatch on incoming messages; missing preparation/documentation resumed.','science_reruns':0,'complete_interruption_count_not_recorded':True},
       {'id':'negative_quality','finding':'Direct wins against original in20/20 but loses to zero and constant in18/20 including all16 non-TRAIN groups. All results retained; no parameter reselection.','candidate_adopted':False}],
      'prior_D_transport_unknown_history':'Separate prior D history remains retained; G completion does not resolve earlier unknown management outcomes.',
      'all_frozen_sources_protocols_and_raw_results_preserved':True,'production_eligible':False}
    save(B/'FAILURE_AND_REVISION_HISTORY.public.json',history)
    print(json.dumps({'cost':pin(B/'COST_LEDGER.public.json'),'history':pin(B/'FAILURE_AND_REVISION_HISTORY.public.json')}))
if __name__=='__main__':main()
