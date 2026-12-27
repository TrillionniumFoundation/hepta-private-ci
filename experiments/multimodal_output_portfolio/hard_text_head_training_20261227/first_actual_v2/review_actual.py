"""Read saved original result and exact quality arithmetic; no candidate calls."""
from pathlib import Path
from fractions import Fraction as F
import json,math,sys,csv
B=Path(__file__).resolve().parents[1];sys.path.insert(0,str(B))
from review_stage449_actuals import pin,tool,normal,write
R=Path(__file__).resolve().parent;O=R/'originals'
def f(x):return F(int(x['numerator']),int(x['denominator']))
def mapping(rows):return {tuple(tuple(x) if isinstance(x,list) else x for x in r['key']):r['value'] for r in rows}
def main():
 streams=normal(tool(R/'STATUS_TOOL.original.json'),tool(R/'LOGS_TOOL.original.json'),'1a2b5c3c86d-d253-39824',(168,0))
 returned=json.loads(streams['stdout'])
 d=json.loads((O/'RESULT.original.json').read_text());info=tool(R/'RESULT_INFO_TOOL.original.json')
 assert pin((O/'RESULT.original.json').read_bytes())=={'bytes':info['size'],'sha256':info['sha256']}
 assert d['passed'] and d['published_commit']=='cac0feac43b44a59ddf8816d1a58485305353564'
 assert d['source_manifest_sha256']=='9a8a5a8c2d237d222bc414ee18f494d16e32af3012bc84a0d6a3b6bdb894e504'
 assert d['executor_manifest_sha256']=='3e718686b66bcd124b900b9e4266eadb92f7b0d16334c5ed6efca62db01a4be0'
 assert d['training_rows_only']==[8,9] and d['new_target_source_reads']==d['new_QVI_encoder_VJP_FD_compile']==0
 assert d['original_G_status']=='FAILED' and not d['automatic_adoption']
 outer=json.loads((O/'first_hard_text_q1.OUTER_RECEIPT.json').read_text())
 science=json.loads((O/'science.RECEIPT.json').read_text());proc=json.loads((O/'PROCESS.json').read_text())
 out=json.loads((O/'OUTER_RESULT.json').read_text());owners=json.loads((O/'OWNER_ARCHIVE_IDENTITIES.json').read_text())
 assert returned['passed'] and returned['archive']==outer['archive']['archive_record']
 for rec in [outer,science]:
  assert rec['passed'] and rec['error'] is None and rec['finalization_errors']==[]
  assert not rec['automatic_adoption'] and not rec['automatic_retry']
  arc=rec['archive'];assert arc['preservation_passed'] and arc['full_member_sha_and_eof_crc_checked'] and arc['within_fixed_cap'] and not arc['errors']
 assert out['passed_before_archive'] and out['error'] is None and not out['finalization_errors']
 assert out['child']['exit_code']==0 and not out['child']['timed_out'] and out['science_receipt']==science
 assert proc['status']=='PASSED' and proc['error'] is None and not proc['finalization_errors']
 assert all(proc['setup'].values()) and proc['scientific_return_received'] and proc['new_compile_runs']==0
 assert 0<proc['work_wall_seconds']==d['work_wall_seconds']<180
 rb=json.loads((O/'COMPLETE_RETURN_READBACK.json').read_text());assert rb==d['complete_return_readback']
 assert rb['passed'] and rb['capture_count']==2353 and rb['frames']==2355 and rb['events']==2
 assert rb['actual_return_count']==sum(rb['actual_return_roles'].values())==1063
 assert rb['generation_seal_frame']<rb['scoring_target_release_frame']<rb['acceptance_summary_frame']
 assert rb['native_commands']==['HELLO']+['LINEARIZE']*40+['QUIT'] and rb['native_terminal']['exit_code']==0 and not rb['native_terminal']['failed']
 c=d['actual_named_counts'];assert all(c[k]==1063 for k in ['actual_returned_calls','recorded_return_calls','durable_return_calls'])
 for key,n in rb['actual_return_roles'].items():
  assert c['calls']['missing_text:'+key]=={'requested':n,'attempted':n,'returned':n,'failed':0,'refused_before_call':0}
 assert not c['open_call_ids'] and not c['pending_return_ids'] and not c['logging_errors']
 seal=d['complete_generation_seal'];assert seal['bundles']==46 and seal['payloads']==184 and seal['complete_payload_readback']
 assert all(x['construction_usable'] and x['all_proposed_text_bytes_realized'] for x in seal['realization'].values())
 assert d['pure4_all_passed'] and d['pure4_cases']==['P01_ASCII94','P02_UTF8_target_length','P03_shared94','P04_identical_refusal']
 rows={k:mapping(v) for k,v in d['hard_scores'].items()};score_count=0
 for mode,paths in rows.items():
  assert len(paths)==(21 if mode=='shared_dynamic' else 1)
  for path,pair in paths.items():
   assert len(pair)==2
   for i,row in enumerate(pair):
    qs=[f(x) for x in row['quality']['per_modality']];assert len(qs)==4 and all(0<=q<=1 for q in qs) and qs[0]==1
    gross=sum(qs,F())/8+min(qs)/2;assert gross==f(row['gross_quality'])==f(row['quality']['joint'])
    fee=row['fees'];assert fee['depth']==len(path)
    assert f(fee['external_total_fee'])==f(fee['operation_fee'])+f(fee['setup_fee'])+f(fee['copy_fee'])
    assert f(row['external_net_reward'])==gross-f(fee['external_total_fee'])
    assert fee['abstract_path_units']==(16+18*len(path) if mode=='shared_dynamic' else 15)
    assert f(fee['operation_fee'])==F(fee['abstract_path_units'],2000)
    assert row['target_identity']==rows['shared_static'][()][i]['target_identity']
    score_count+=1
 assert score_count==46
 for i in range(2):
  assert rows['shared_static'][()][i]['quality']==rows['strong_static'][()][i]['quality']
  assert rows['shared_static'][()][i]['fees']==rows['strong_static'][()][i]['fees']
 for name,row in d['proposals'].items():
  assert row['proposal_supported'] and row['reason']=='positive_stored_word_margin' and row['solver_success'] and row['solver_status']==0
  assert row['changed_words']==9714 and row['owner_archive']==owners[name]
  assert owners[name]['words']==829287 and len(owners[name]['block_names'])==23 and owners[name]['all_words_read_back']
  margins=[f(x) for x in row['certificate']['stored_word_real_margins']]
  assert len(margins)==(44 if name=='shared_all_paths' else 2) and min(margins)==f(row['certificate']['minimum_margin'])>0
  assert [bytes.fromhex(x['bytes_hex']) for x in row['texts']]==[b'carry bowl',b'pick up teapot']
 comp=d['comparison'];objective=d['actual_objectives'];table=[]
 assert set(objective)=={'base_dynamic','base_static','shared_dynamic','shared_static','strong_static'}
 assert sum(v['new_native_forward_scalars'] for v in objective.values())==40
 for name in ['base_dynamic','base_static','shared_dynamic','shared_static','strong_static']:
  row=objective[name];assert row['new_native_forward_scalars']==(20 if name.endswith('dynamic') else 0) and row['old_factors_reused']==0
  table.append({'mode':name,'NDU':row['recursive_ndu'],'external_CE':row['external_ce'],
    'NDU_change_from_original_static':row['recursive_ndu']-objective['base_static']['recursive_ndu']})
 assert objective['shared_static']['recursive_ndu']==objective['strong_static']['recursive_ndu']
 assert comp['same_owner_dynamic_minus_static']==objective['shared_dynamic']['recursive_ndu']-objective['shared_static']['recursive_ndu']<0
 assert comp['selected_research_report']['name']=='shared_static' and not comp['useful_continuation_machine_evidence']
 for record in comp['records']:
  assert record['research_machine_gate_passed'] and record['machine_CE_baseline_feasible'] and record['realized_proposed_texts']
  for path,pair in mapping(record['exact_quality_changes']).items():
   for i,row in enumerate(pair):assert f(row['exact_text_gain'])==1-[F(3,5),F(9,14)][i] and f(row['exact_joint_gain'])>0
 dominance=comp['conditional_same_owner_static_dominance']
 assert dominance['saved_premises_verified'] and f(dominance['conditional_real_recursive_NDU_gap_upper'])==-F(1,2000)
 result={'schema':'ndu.hard-text.root-complete-small-actual-review.v2','passed':True,
  'normal_job_id':'1a2b5c3c86d-d253-39824','normal_complete_durable_bytes':[168,0],
  'complete_result_original':pin((O/'RESULT.original.json').read_bytes()),'full_hard_score_rows_checked':46,
  'actual_named_calls':1063,'captures':2353,'frames':2355,'fresh_native_LINEARIZE':40,'VJP':0,
  'changed_words_each_proposal':9714,'candidate_owner_words_each':829287,
  'actual_text_qualities_all_endpoints':[1,1],'original_text_qualities':['3/5','9/14'],
  'objective_table':table,'selected_research_report':comp['selected_research_report'],
  'same_owner_dynamic_minus_static':comp['same_owner_dynamic_minus_static'],
  'work_wall_seconds':d['work_wall_seconds'],'outer_archive':outer['archive']['archive_record'],
  'science_archive':science['archive']['archive_record'],'original_G_failed_preserved':True,
  'complete_owner_NPZ_and_payload_independent_review':'separate complete read-only audit in progress',
  'new_root_model_codec_native_or_target_calls':0,'unseen_or_foundation_gain_claimed':False,
  'automatic_adoption':False}
 write(R/'ROOT_ACTUAL_SMALL_REVIEW.json',result)
 with (R/'OBJECTIVE_COMPARISON.csv').open('w',newline='') as fp:
  w=csv.DictWriter(fp,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
 print(json.dumps({'passed':True,'score_rows':46,'table':table,'captures':2353,'changed_words_each':9714}))

if __name__=='__main__':main()
