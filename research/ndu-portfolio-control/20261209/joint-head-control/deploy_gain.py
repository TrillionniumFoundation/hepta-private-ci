"""Materialize the trained affine head and run the frozen full-history table and reference."""
from pathlib import Path
import copy
import json
import sys
import numpy as np
import torch

from deploy_full import compile_table
from mixed_control import observed_value
from run_intervention import configure_model,seeds
from history_only_controller_v1.forward import complete_history_path,write_json,file_sha
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation


def run(t,retained,out):
    study=t/'joint-head-control-v1'
    solved=study/'solved-v2'
    plan=json.loads((out/'DEPLOY_GAIN_PLAN.json').read_bytes())
    assert file_sha(solved/'FIT.json')==plan['fit_sha']
    fit=json.loads((solved/'FIT.json').read_bytes())
    theta=fit['gain']
    assert theta==2. and fit['complete'] and .75 in fit['global_caps_certified']
    original,_=configure_model(retained,json.loads((t/'PLAN.json').read_bytes()))
    trained=copy.deepcopy(original)
    with torch.no_grad():
        layer=trained.emissions['text']
        for p in (layer.weight,layer.bias):p.mul_(theta)
    old=original.state_dict();new=trained.state_dict()
    changed={k for k in new if not torch.equal(new[k],old[k])}
    assert changed=={'emissions.text.weight','emissions.text.bias'}
    assert all(torch.equal(new[k],theta*old[k]) for k in changed)
    torch.save({'gain':theta,'ancestor_model_sha256':tensor_digest(old),'parameters':{k:new[k] for k in sorted(changed)},
                'frozen_training_result':file_sha(solved/'FIT.json')},out/'TRAINED_HEAD.pt')
    data=retained/'original-data/qualification'
    pub_file=data/'public/mask-15/config-000.npz'
    with np.load(pub_file) as f:pub={k:torch.from_numpy(f[k].copy())[None] for k in f.files}
    target,_=read_observation(data/'templates/config-000/media')
    table=json.loads((solved/'FIT-POLICY.json').read_bytes())
    policy=compile_table({'best_static_word':[],'complete_empirical_policy_on_observed_nodes':table},'feedback',pub,file_sha(solved/'FIT-POLICY.json'))
    abi=out/'FROZEN_POLICY.json'
    write_json(abi,policy.payload())
    rows={'trained':[],'original':[]}
    n=plan['seeds']
    originals={}
    for j in range(n):
        stream=seeds(plan,'fresh',j,0)
        for k,model in [('original',original),('trained',trained)]:
            folder=out/'paths'/f'seed-{j:03d}'/k
            with torch.no_grad():
                _,receipt=complete_history_path(model,pub,policy,abi,stream,folder,{'study':plan['study'],'arm':k})
            obs,pins=read_observation(folder/'media')
            assert pins==receipt['media_sha256']
            rows[k].append((receipt,obs))
        a,b=(rows[k][-1] for k in ('original','trained'))
        assert a[0]['history_word']==b[0]['history_word']
        assert [v['after_state_sha256'] for v in a[0]['core_transitions']]==[v['after_state_sha256'] for v in b[0]['core_transitions']]
        assert all(np.array_equal(a[1][k],b[1][k]) for k in ('audio','image','video'))
    result={k:observed_value(v,target) for k,v in rows.items()}
    files={str(p.relative_to(out)):[p.stat().st_size,file_sha(p)] for p in sorted((out/'paths').rglob('*')) if p.is_file()}
    write_json(out/'ORIGINALS.json',files)
    assert len([k for k in files if '/media/' in k])==n*2*4
    write_json(out/'RESULT.json',{'study':plan['study'],'gain':theta,'original_model':tensor_digest(old),'trained_model':tensor_digest(new),
      'actual_trained_tensor_file':file_sha(out/'TRAINED_HEAD.pt'),'frozen_policy':file_sha(abi),'base_gains':list(result),'paired_seeds':n,
      'paths':n*2,'media':8*n,'identical_physical_triplets':n,'changed_text_deliveries':sum(not np.array_equal(a[1]['text'],b[1]['text']) for a,b in zip(rows['original'],rows['trained'])),
      'raw_files':len(files),'raw_bytes':sum(z[0] for z in files.values()),'raw_manifest':file_sha(out/'ORIGINALS.json'),'result':result})
    print(result,flush=True)


if __name__=='__main__':run(*(Path(x) for x in sys.argv[1:]))
