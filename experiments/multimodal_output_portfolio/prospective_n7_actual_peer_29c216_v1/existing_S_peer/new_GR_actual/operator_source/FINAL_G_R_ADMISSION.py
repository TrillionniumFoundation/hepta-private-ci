"""Full new G/R admission and fixed policy closure before any target transfer."""
from pathlib import Path
import json,sys
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1')
sys.path.insert(0,str(ROOT/'source'))
from new7_common import *
from new7_artifacts import admit
from pp_io import save as bound_save
spec=json.load(sys.stdin);sha=spec['source_manifest_sha256'];state=source_state(sha);reg=registration()
out=ROOT/'G_R_FROZEN_BINDINGS_v1';out.mkdir(mode=0o700,exist_ok=False)
normal={k:bound_save(out/('R_'+k.upper()+'.original.json'),v) for k,v in spec['R_normal'].items()}
if set(normal)!={'request','start','status','logs'}:raise ValueError('Complete actual R normal originals')
r=ROOT/STAGES['R']['output'];binding={'root':str(r),'job_id':spec['R_job_id'],'normal_originals':normal}
for k,p,cap in [('result',r/'science/RESULT.json',16<<20),('receipt',r/'ARTIFACT_RECEIPT.json',16<<20),
 ('science_archive',r/'science.original.zip',STAGES['R']['archive_bytes']),('control_archive',r/'control.original.zip',64<<20)]:
 binding[k]={'path':str(p),**record(p,cap)}
rp=bound_save(out/'READBACK_BINDING.json',binding)
gb=parse(external(spec['generation_binding'],1<<20));gen,gproof=admit(gb,'G',sha,reg)
rb,rproof=admit(binding,'R',sha,reg)
rinp=parse(read(r/'control/INPUT_BINDING.original.json',1<<20))
if (rinp['generation']!=gb or rb['passed'] is not True or rb['payloads_read_in_full']!=1120
    or rb['both_candidates_all7_complete'] is not True
    or rb['generation_closure_identity']!=gen['closure_identity']
    or rb['registration_identity']!=digest(reg) or rb['new_model_codec_native_target_calls']!=0):
 raise ValueError('Actual independent R belongs to exactly the same complete fixed G')
c=gen['closure'];summaries=[]
for i,e in enumerate(EPISODES):
 inp=c['inputs'][e];pred=c['predictions'][e]
 if inp['alpha']!=reg['cohort_weights'][i]:raise ValueError('Frozen original canonical cohort strings')
 summaries.append({'episode_id':e,'participant_id':PARTICIPANTS[i],
  'observation_identity':inp['observation_identity'],'alpha':reg['cohort_weights'][i],
  'fees':reg['per_row_fees'][i],'candidates':{
   n:{'row_identity':pred[n]['row_identity'],'policy_words':pred[n]['policy_words'],
      'declared_actual_work':pred[n]['declared_actual_work'],'readback':rb['rows'][e][n]}
   for n in CANDIDATES}})
if source_state(sha)!=state:raise ValueError('Whole generation/readback source changed')
if (DEPENDENCY.parent/'first_target_install_r3').exists():raise ValueError('Target release must remain absent here')
result={'schema':'ndu.new7.actual-G-R-complete-before-T.v1','passed':True,
 'source_manifest_sha256':sha,'registration_identity':digest(reg),
 'generation_binding':spec['generation_binding'],'independent_readback_binding':rp,
 'generation_closure_identity':gen['closure_identity'],
 'generation_normal_and_two_archives':gproof,'readback_normal_and_two_archives':rproof,
 'G_named':5271,'G_phases':21,'G_bundles':280,'G_payloads':1120,'R_payloads_read_in_full':1120,
 'rows':summaries,'candidate_model_and_policy_frozen_before_target_release':True,
 'new_model_encoder_codec_native_score_or_target_calls':0,'T_access_permitted':False,
 'T_still_requires_exact_scoring_source_independent_review_and_explicit_operator_release':True}
pp=bound_save(out/'RESULT.json',result)
print(json.dumps({'passed':True,'result':pp,'readback_binding':rp,
 'generation_closure_identity':gen['closure_identity'],'G_named':5271,'G_phases':21,
 'G_payloads':1120,'R_payloads_read_in_full':1120,'T_access_permitted':False},
 sort_keys=True,separators=(',',':')))
