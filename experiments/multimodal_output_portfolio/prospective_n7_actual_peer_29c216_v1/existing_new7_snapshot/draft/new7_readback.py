"""Full independent typed graph and1120 hard-payload readback. No forward replay."""
from pathlib import Path
import gc
from new7_common import *
from n7_saved import auxiliary
from mm4_readback import Session,receipt_matches
from mm4_typed import admitted_classes
from pe_prediction import small_projection

def restore_entry(root,entry):
 session=Session(Path(root)/'records');view=None
 try:
  view=session.view(entry);row,proof=view.restore_live(admitted_classes())
  return row,proof
 finally:
  if view is not None:view.close()
  session.close()
def verify_row(item,*,name,observation,root,sha,reg):
 ref=item['phase'];expected=item['declared_actual_work'];count=named(name)
 complete=auxiliary(ref,source_sha=sha,expected_root=root,expected_named=count,expected_work=expected)
 entries=complete['entries'];hits=[x for x in entries if x['label']=='new7.complete_candidate_row']
 if len(hits)!=1 or not receipt_matches(item['row_receipt'],hits[0],ref['phase_id']):
  raise ValueError('One complete retained actual candidate row')
 row,restoration=restore_entry(root,hits[0]);meta=row['metadata']
 if (row['identity']!=item['row_identity'] or digest(meta)!=row['identity']
     or digest(meta)!=digest(item['metadata']) or meta['packet_identity']!=observation
     or row['packet'].identity!=observation or meta['target_reads']!=0
     or meta['base_identity']!=reg['base_identity']
     or meta['actuator_identity']!=reg['candidates'][name]['actuator_identity']
     or tuple(row['emitted'])!=keys(name) or tuple(row['frames'])!=keys(name)
     or policy_words(row,name)!=item['policy_words']):
  raise ValueError('Exact candidate, input, complete support and T-before policy words')
 if name=='joint':
  if (meta['critic_owner_identity']!=reg['candidates'][name]['critic_identity']
      or meta['kernel_identity']!=reg['kernel_identity']):raise ValueError('Frozen joint critic/kernel')
  for m in range(4):
   a=row['frames']['paid',m,-1];b=row['frames']['paid',m,1]
   if a.routing['signal'].probability_plus.tobytes()!=b.routing['signal'].probability_plus.tobytes():
    raise ValueError('Same retained event law across two signed branches')
 byseq={e['sequence']:e for e in entries};payloads=[];session=Session(Path(root)/'records')
 try:
  for key in keys(name):
   emitted=row['emitted'][key];entry=byseq[emitted['complete_return_receipt']['sequence']]
   if entry['label']!='modal.complete_hard_output_return' or not receipt_matches(emitted['complete_return_receipt'],entry,ref['phase_id']):
    raise ValueError('Original returned emitted bytes and ACK')
   view=session.view(entry)
   try:view.validate();actual=view.materialize()
   finally:view.close()
   if (actual['frame_identity']!=emitted['frame_identity'] or actual['output_identity']!=emitted['output_identity']
       or actual['emitted']!=emitted['emitted'] or actual['emitted']['observation_identity']!=observation
       or actual['emitted']['target_accesses']!=0 or actual['emitted']['complete_heads_consumed']!=4
       or row['frames'][key].identity!=dict(meta['frame_identities'])[key]):
    raise ValueError('Full original source/frame/codec return equality')
   for m,b in enumerate(actual['emitted']['payloads']):
    if type(b) is not bytes:raise TypeError('Original hard bytes only')
    payloads.append({'key':key,'mode':m,**identity(b)})
 finally:session.close()
 if digest(payloads)!=digest(meta['payloads']) or len(payloads)!={'joint':96,'direct':64}[name]:
  raise ValueError('Every hard payload and its seal')
 report={'passed':True,'phase':ref,'complete_row_entry':hits[0],'row_identity':row['identity'],
  'restoration':restoration,'all_typed_returns':complete['typed'],'payloads':payloads,
  'policy_words':item['policy_words'],'new_model_codec_target_calls':0}
 return row,report
def run(gen,reg,*,generation_root,output,sha,guard):
 out=Path(output);out.mkdir(mode=0o700,exist_ok=False);c=gen['closure'];rows={};total=0
 if (gen['schema']!='ndu.new7.target-free-generation-return.v1' or gen['passed'] is not True
     or gen['closure_identity']!=digest(c) or c['registration_identity']!=digest(reg)
     or c['source_manifest_sha256']!=sha or c['bundles']!=280 or c['payloads']!=1120
     or c['phases']!=21 or c['named_calls']!=5271 or c['scientific_private_target_reads']!=0
     or c['training_reselection_DP_LP_VJP_FD']!=0 or tuple(c['episodes'])!=EPISODES
     or tuple(c['participants'])!=PARTICIPANTS or c['cohort_weights']!=reg['cohort_weights']):
  raise ValueError('Full registered seven-row target-free closure')
 for i,e in enumerate(EPISODES):
  guard();inp=c['inputs'][e];root=Path(generation_root)/'phases'/('new7_public_%02d'%i)
  q=auxiliary(inp['phase'],source_sha=sha,expected_root=root,expected_named=17,expected_work=cost(decode=4))
  hit=[x for x in q['entries'] if x['label']=='pe.complete_public_row']
  if len(hit)!=1:raise ValueError('Whole original public return')
  public,restore=restore_entry(root,hit[0])
  if (public['observation_identity']!=inp['observation_identity'] or public['packet'].identity!=inp['observation_identity']
      or public['metadata']!=reg['public_rows'][i] or public['episode_id']!=e
      or public['participant_id']!=PARTICIPANTS[i] or public['target_reads']!=0 or public['new_encoder_calls']!=0
      or inp['alpha']!=reg['cohort_weights'][i]):
   raise ValueError('Exact original public words, identity and fixed cohort weight')
  save(out/('PUBLIC_%02d.json'%i),{'typed':q['typed'],'restoration':restore,'passed':True})
  del public;rows[e]={}
  if set(c['predictions'][e])!=set(CANDIDATES):raise ValueError('Both frozen candidates for every row')
  for name in CANDIDATES:
   guard();item=c['predictions'][e][name];pr=Path(generation_root)/'phases'/('new7_%02d_%s'%(i,name))
   row,proof=verify_row(item,name=name,observation=inp['observation_identity'],root=pr,sha=sha,reg=reg)
   pin=save(out/('ROW_%02d_%s.json'%(i,name)),proof);count=len(proof['payloads']);total+=count
   rows[e][name]={'passed':True,'row_identity':row['identity'],'payload_count':count,
    'readback':{'path':str(out/('ROW_%02d_%s.json'%(i,name))),**pin},
    'full_policy_and_event_words_equal':True,'new_model_codec_target_calls':0}
   del row,proof;gc.collect()
 if total!=1120:raise ValueError('No partial-candidate or partial-cohort success')
 result={'schema':'ndu.new7.independent-all-payload-readback.v1','passed':True,
  'source_manifest_sha256':sha,'generation_closure_identity':gen['closure_identity'],
  'registration_identity':digest(reg),'rows':rows,'payloads_read_in_full':total,'both_candidates_all7_complete':True,
  'full_typed_parameters_state_policy_event_law_and_hard_bytes_read_back':True,
  'new_model_codec_native_target_calls':0,'T_access_permitted':False,
  'T_still_requires_separately_frozen_scoring_source_and_root_barrier':True}
 save(out/'READBACK_RETURN.json',result);return result
