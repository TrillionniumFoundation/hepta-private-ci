from pathlib import Path
import json,sys
ROOT=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3')
sys.path.insert(0,str(ROOT/'frozen_source/source'))
from n7_bootstrap import paths
paths()
from pp_io import save,external,parse
from actor72_io import record
from n7_runtime_io import manifest
from n7_admission import checkpoint,generation,readback
from n7_contract import STAGES
spec=json.load(sys.stdin);out=ROOT/'G_R_FROZEN_BINDINGS_v1';out.mkdir(mode=0o700,exist_ok=False)
n={k:save(out/('R_'+k.upper()+'.original.json'),v) for k,v in spec['R_normal'].items()}
r=ROOT/STAGES['R']['output'];b={'root':str(r),'job_id':'1a2b8d2092f-49c7-a1f','normal_originals':n}
for k,p,cap in [('result',r/'science/RESULT.json',16<<20),('science_receipt',r/'control/science.RECEIPT.json',16<<20),
 ('outer_receipt',r/'OUTER_RECEIPT.json',16<<20),('science_archive',r/'science.original.zip',256<<20),
 ('control_archive',r/'control.original.zip',64<<20)]:b[k]={'path':str(p),**record(p,cap)}
rp=save(out/'READBACK_BINDING.json',b)
g=parse(external(spec['generation_binding'],1<<20));cp=parse(external(spec['checkpoint_binding'],1<<20))
freeze,_=checkpoint(cp,'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9')
sha=spec['source_manifest_sha256'];exe=spec['executor_manifest_sha256']
scope={'source_sha':sha,'executor_sha':exe,'source_files':manifest(ROOT/'frozen_source','SOURCE_MANIFEST.json',sha),
 'executor_files':manifest(ROOT/'execution','EXECUTOR_MANIFEST.json',exe)}
gen,public,gproof,_=generation(g,freeze,**scope);rb,rproof,_=readback(b,freeze,g,gen,gproof,**scope)
assert rb['full_payload_readback']['payloads_read_in_full']==112 and rb['new_model_codec_target_calls']==0
assert not (ROOT/STAGES['T']['output']).exists()
oldg=parse(external(g['result'],16<<20))
result={'schema':'ndu.n7.actual-G-R-complete-before-T.v1','passed':True,
 'generation_binding':spec['generation_binding'],'independent_readback_binding':rp,
 'source_manifest_sha256':sha,'executor_manifest_sha256':exe,'generation_admission':gproof,
 'readback_admission':rproof,'public_binding':public,
 'preparation_plan_identity':oldg['preparation_plan']['identity'],
 'model_freeze_identity':freeze['identity'],'actual_matrix':oldg['matrix'],
 'G_inputs_named':sum(x['phase']['counts']['named_calls'] for x in gen['inputs'].values()),
 'G_prediction_named':sum(x['phase']['counts']['named_calls'] for r in gen['predictions'].values() for x in r.values()),
 'G_phases':len(gen['inputs'])+sum(len(x) for x in gen['predictions'].values()),
 'R_payloads_read_in_full':112,'new_scientific_calls_in_this_qualification':0,
 'new_private_targets_read_or_transferred':0,'T_barrier_active':True,
 'T_requires_new_joint_Direct_frozen_code_and_actual_G_R':True}
rr=save(out/'RESULT.json',result)
print(json.dumps({'passed':True,'result':rr,'readback_binding':rp,'G_phases':result['G_phases'],
 'G_named':result['G_inputs_named']+result['G_prediction_named'],'R_payloads':112,'T_barrier_active':True},sort_keys=True,separators=(',',':')))
