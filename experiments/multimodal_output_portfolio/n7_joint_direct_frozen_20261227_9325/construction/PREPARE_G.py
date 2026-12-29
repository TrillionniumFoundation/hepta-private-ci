"""Freeze G-only normal controls after the actual zero-forward qualification."""
from pathlib import Path
import sys,json
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1')
sys.path.insert(0,str(ROOT/'source'))
from new7_common import *
from pp_io import save as bound_save
spec=json.load(sys.stdin);sha=spec['source_manifest_sha256'];state=source_state(sha);reg=registration()
q=parse(external(spec['qualification'],16384))
assert q['passed'] and q['source_manifest_sha256']==sha and q['registration_identity']==digest(reg)
assert q['new_model_forward_encoder_codec_score_target_calls']==0 and q['T_access_permitted'] is False
assert not any((ROOT/x['output']).exists() for x in STAGES.values())
out=ROOT/'stage_controls_G_v1';out.mkdir(mode=0o700,exist_ok=False)
inp={'schema':'ndu.new7.stage-input.v1','stage':'G','source_manifest_sha256':sha,'registration_identity':digest(reg)}
ip=bound_save(out/'INPUT_BINDING.json',inp)
pub={'schema':'ndu.new7.source-publication.v1','stage':'G','source_manifest_sha256':sha,
 'registration_identity':digest(reg),'authorize_once':STAGES['G']['key'],'automatic_followup':False,
 'T_access_permitted':False,'zero_science_qualification_passed':True,'qualification':spec['qualification'],
 'source_publication_kind':'immutable_runtime_source_package','preexecution_GitHub_commit':None,
 'source_full_readback_passed':True,'all_candidate_saved_words_verified':True,
 'fixed_public_inputs_and_no_private_targets':True,'S_source_and_independent_new_R_still_required_for_T':True}
pp=bound_save(out/'PUBLICATION.json',pub)
r={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B',str(SOURCE/'run_new7.py'),
 '--stage','G','--source-sha',sha,'--output',str(ROOT/STAGES['G']['output']),
 '--publication',pp['path'],'--publication-sha',pp['sha256'],'--input',ip['path'],'--input-sha',ip['sha256']],
 'cwd':str(ROOT),'idempotency_key':STAGES['G']['key'],'timeout_seconds':STAGES['G']['normal_seconds'],
 'cpu_quota_percent':100,'memory_max_bytes':4<<30,'nice':15,
 'env':{'OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}}
rp=bound_save(out/'NORMAL_REQUEST.json',r)
assert source_state(sha)==state
print(json.dumps({'passed':True,'publication':pp,'input':ip,'request':rp,'request_value':r,
 'new_scientific_calls':0,'T_access_permitted':False},sort_keys=True,separators=(',',':')))
