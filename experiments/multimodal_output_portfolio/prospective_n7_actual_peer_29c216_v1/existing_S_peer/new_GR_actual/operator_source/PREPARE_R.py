"""Persist actual G originals, full-admit its two archives, freeze independent R."""
from pathlib import Path
import sys,json,os
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1')
sys.path.insert(0,str(ROOT/'source'))
from new7_common import *
from new7_artifacts import admit
from pp_io import save as bound_save
from mm4_environment import before,after
spec=json.load(sys.stdin);sha=spec['source_manifest_sha256'];state=source_state(sha);reg=registration()
q=parse(external(spec['qualification'],16384))
if not (q['passed'] and q['source_manifest_sha256']==sha and q['registration_identity']==digest(reg)
        and q['new_model_forward_encoder_codec_score_target_calls']==0 and q['T_access_permitted'] is False):
 raise ValueError('Successful exact zero-science qualification')
if (ROOT/STAGES['R']['output']).exists():raise ValueError('No repeated or overwritten R')
out=ROOT/'stage_controls_R_v1';out.mkdir(mode=0o700,exist_ok=False)
normal={k:bound_save(out/'G_NORMAL'/('NORMAL_'+k.upper()+'.json'),v) for k,v in spec['G_normal'].items()}
if set(normal)!={'request','start','status','logs'}:raise ValueError('Complete actual normal originals')
g=ROOT/STAGES['G']['output'];bound={'root':str(g),'job_id':spec['G_job_id'],'normal_originals':normal}
for k,p,cap in [('result',g/'science/RESULT.json',16<<20),('receipt',g/'ARTIFACT_RECEIPT.json',16<<20),
 ('science_archive',g/'science.original.zip',STAGES['G']['archive_bytes']),('control_archive',g/'control.original.zip',64<<20)]:
 bound[k]={'path':str(p),**record(p,cap)}
gp=bound_save(out/'GENERATION_BINDING.json',bound)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});env=before(DEPENDENCY/'vendor_b2',out)
gen,proof=admit(bound,'G',sha,reg)
if (gen['closure']['named_calls']!=5271 or gen['closure']['payloads']!=1120
        or gen['closure']['scientific_private_target_reads']!=0 or gen['closure_identity']!=digest(gen['closure'])):
 raise ValueError('Complete registered seven-row candidate closure')
bound_save(out/'GENERATION_ADMISSION.json',proof);after(env,out)
inp={'schema':'ndu.new7.stage-input.v1','stage':'R','source_manifest_sha256':sha,
 'registration_identity':digest(reg),'generation':bound}
ip=bound_save(out/'INPUT_BINDING.json',inp)
pub={'schema':'ndu.new7.source-publication.v1','stage':'R','source_manifest_sha256':sha,
 'registration_identity':digest(reg),'authorize_once':STAGES['R']['key'],'automatic_followup':False,
 'T_access_permitted':False,'zero_science_qualification_passed':True,'qualification':spec['qualification'],
 'source_publication_kind':'immutable_runtime_source_package','preexecution_GitHub_commit':None,
 'source_full_readback_passed':True,'actual_G_complete_normal_and_archives_verified':True,
 'generation_binding':gp,'S_source_and_independent_new_R_still_required_for_T':True}
pp=bound_save(out/'PUBLICATION.json',pub)
r={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B',str(SOURCE/'run_new7.py'),
 '--stage','R','--source-sha',sha,'--output',str(ROOT/STAGES['R']['output']),
 '--publication',pp['path'],'--publication-sha',pp['sha256'],'--input',ip['path'],'--input-sha',ip['sha256']],
 'cwd':str(ROOT),'idempotency_key':STAGES['R']['key'],'timeout_seconds':STAGES['R']['normal_seconds'],
 'cpu_quota_percent':100,'memory_max_bytes':4<<30,'nice':15,
 'env':{'OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}}
rp=bound_save(out/'NORMAL_REQUEST.json',r)
if source_state(sha)!=state:raise ValueError('Whole frozen source unchanged')
print(json.dumps({'passed':True,'generation_binding':gp,'publication':pp,'input':ip,'request':rp,
 'request_value':r,'generation_closure_identity':gen['closure_identity'],
 'new_scientific_calls':0,'T_access_permitted':False},sort_keys=True,separators=(',',':')))
