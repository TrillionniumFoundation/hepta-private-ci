import json,sys
from pathlib import Path
r=Path('/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-recovery-v1')
s=r/'frozen_source';sys.path.insert(0,str(s/'source'))
from n7_bootstrap import paths
paths()
from pp_io import source,save
from n7_admission import checkpoint
b=json.load(sys.stdin)
before=source(s,'5fab1c7f502fd5982c18a8537b283de25e692df594d9b385e2b44ccdb4fce391')
out=r/'checkpoint_qualification_v1';out.mkdir(mode=0o700,exist_ok=False)
p=save(out/'CHECKPOINT_BINDING.json',b)
freeze,proof=checkpoint(b,'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9')
a=save(out/'CHECKPOINT_ADMISSION.json',proof)
assert source(s,'5fab1c7f502fd5982c18a8537b283de25e692df594d9b385e2b44ccdb4fce391')==before
result={'schema':'ndu.n7.original-checkpoint-requalification.v1','passed':True,'binding':p,'admission':a,
        'model_freeze_identity':freeze['identity'],'original_rog_root':b['root'],'same_host_no_transport':True,
        'model_target_codec_generation_calls':0}
z=save(out/'RESULT.json',result)
print(json.dumps({'passed':True,'result':z,'binding':p,'model_freeze_identity':freeze['identity'],
                  'new_scientific_calls':0},sort_keys=True,separators=(',',':')))

