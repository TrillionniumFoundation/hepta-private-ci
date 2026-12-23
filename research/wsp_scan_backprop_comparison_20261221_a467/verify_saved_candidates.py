"""Verify serialized candidates and cached unchanged-base scores; no model forward."""
from pathlib import Path
import hashlib,json,os,sys,time
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OLD=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v1/wsp_scan_bp_work')
FIT=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v2/wsp_scan_bp_work/evidence')
sys.dont_write_bytecode=True;sys.path.insert(0,str(OLD/'upstream'))
import numpy as np
from weightcode.baselines.instance_io import load_instance
from weightcode.common.identity import params_sha256
from weightcode.data import scan as S
from weightcode.evalkit import scanskill as K
start=time.monotonic();cpu=time.process_time()
inst=load_instance(OLD/'downloads/hf/weights/instances/ncc5c260f')
assert inst.params_sha256=='9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc'
selection=json.loads((FIT/'SELECTION_FROZEN.json').read_bytes())
verified=[]
for row in selection['candidates']:
    meta=json.loads((FIT/'candidates'/(row['name']+'.json')).read_bytes())
    path=FIT/'candidates'/(row['name']+'.npz')
    assert path.stat().st_size==meta['npz']['bytes']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==meta['npz']['sha256']
    child={k:v.copy() for k,v in inst.params.items()}
    with np.load(path,allow_pickle=False) as z:
        for t in meta['tensors']:
            if t['mode']=='dense_values':child[t['name']]=z[t['key']].copy()
            else:child[t['name']].reshape(-1)[z[t['index']]]=z[t['value']]
    assert params_sha256(child)==row['child_params_sha256']==meta['child_params_sha256']
    changed=sum(int(np.count_nonzero(child[k].view(np.uint32)!=v.view(np.uint32))) for k,v in inst.params.items())
    assert changed==row['changed_coordinates']
    verified.append({**row,'serialized_values_restored_exactly':True,'archive_sha256':meta['npz']['sha256']})
prior=ROOT/'weightcode_scan_evidence'
manifest=json.loads((prior/'final_artifact_manifest.json').read_bytes())
cache=prior/'ablation/base_predictions.npz'
pin=next(x for x in manifest['files'] if x['path']=='ablation/base_predictions.npz')
assert hashlib.sha256(cache.read_bytes()).hexdigest()==pin['sha256'] and cache.stat().st_size==pin['bytes']
prior_result=json.loads((prior/'ablation/result.json').read_bytes())
assert prior_result['plan']['base_params_sha256']==inst.params_sha256
built=S.build_condition_splits(OLD/'downloads/scan','addprim_jump')
assert params_sha256(built.sealed)==prior_result['plan']['test_sha256']=='32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a'
with np.load(cache,allow_pickle=False) as z:
    scores={name:K.part_summary(built.sealed['y'][built.sealed['part']==part],z[name],z[name]) for name,part in (('new',S.PART_NEW),('old',S.PART_OLD))}
assert scores['new']['em_child']==0.0 and scores['old']['em_child']==0.996
official={}
for family in ('seq_grad_full','seq_grad_emb_head','seq_grad_new_row'):
    chosen=selection['selected'][family]
    assert chosen['name']=='base' and chosen['changed_coordinates']==0 and chosen['child_params_sha256']==inst.params_sha256
    official[family]={'selected':chosen,'readout':scores,'reused_prior_exact_model_and_test_identity':True,
                      'new_full_test_model_forward_claimed':False}
result={'schema':'scan-saved-candidates-and-cached-base-audit-v1','completed':True,
        'candidate_count':len(verified),'candidates':verified,'official_selected_procedures':official,
        'cache_file_sha256':pin['sha256'],'test_content_sha256':params_sha256(built.sealed),
        'same257_selected':selection['selected']['same257'],'same257_full_test_quality':'unmeasured',
        'rejected_candidate_test_quality':'unmeasured','model_forwards':0,'backward_calls':0,'optimizer_steps':0,
        'scope':'Artifact roundtrip and cached scores for unchanged selected models; not fresh test evaluation or a strong-training impossibility claim',
        'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time()-cpu}
with (HERE/'SAVED_CANDIDATE_VERIFICATION.json').open('xb') as f:f.write((json.dumps(result,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({'completed':True,'verified_candidate_artifacts':len(verified),'unchanged_official_procedures':len(official),'model_forwards':0,'wall_seconds':result['wall_seconds']}))
