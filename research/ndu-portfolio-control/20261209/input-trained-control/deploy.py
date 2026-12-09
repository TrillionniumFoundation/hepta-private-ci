"""Recompute fold-specific resource and generator decisions from each live public encoder state."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np
import torch

from collect import GAIN,PROGRAM,as_law,build_policy,packet,read,target_gram
from collect_tree import keep_archive
from cross_public import score
from history_only_controller_v1.forward import complete_history_path,file_sha,write_json
from proper_joint_training_v1.data import TargetTable,fraction
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from run_intervention import configure_model,seeds
from train import ARMS,choose,feature
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest


def summarize(rows):
    w=np.array([float(fraction(r['prior'])) for r in rows]);weight=w/w.sum()
    result={}
    for arm in ARMS:
        vals={k:float(weight@np.array([r['scores'][arm][k] for r in rows])) for k in ('R_U','R_RB','text_NLL','credits')}
        for k,m in [('U_plugin','U'),('U_RB_plugin','U_RB')]:
            vals[m]=float(1/(weight@np.array([1/r['scores'][arm][k] for r in rows])))
        pred=np.array([r['choices'][arm] for r in rows])
        vals['options']=np.bincount(pred,minlength=9).tolist();result[arm]=vals
    ref=result['original']
    return {'groups':len(rows),'prior':float(w.sum()),'strategies':result,
            'differences':{arm:{k:result[arm][k]-ref[k] for k in ('R_U','R_RB','U','U_RB','text_NLL','credits')} for arm in ARMS[1:]},
            'distribution_free_R_difference_two_sided_95_halfwidth_each':float(6*np.sqrt(np.log(40)*(weight@weight)/2))}


def main(t,retained,study):
    out=study/'fresh-deployed';out.mkdir(exist_ok=False)
    trained=study/'trained';p=t/'joint-head-control-v1';protocol=read(study/'PLAN.json')
    par=read(trained/'FOLDS-AND-PARAMETERS.json');frozen=read(trained/'FROZEN-560-PREDICTIONS.json')
    full=TargetTable(retained/'original-data/qualification')
    base,_=configure_model(retained,read(t/'PLAN.json'))
    models={}
    for gain in GAIN:
        model=copy.deepcopy(base)
        with torch.no_grad():
            model.emissions['text'].weight.mul_(gain);model.emissions['text'].bias.mul_(gain)
        models[gain]=model
    hashes={s:tensor_digest(m.state_dict()) for s,m in models.items()}
    templates=[read_observation(full.root/f'templates/config-{i:03d}/media')[0] for i in range(64)]
    gram=target_gram(templates)
    table=p/'solved-v2/FIT-POLICY.json';raw=read(table);pin=file_sha(table)
    results=[]
    for i,g in enumerate(full.post['groups']):
        assert shutil.disk_usage(study).free>8*2**30
        record=frozen[i];assert g['group_id']==record['group'] and g['public_sha256']==record['public_sha256']
        entry=full.projections[g['mask'],g['config_ids'][0]]
        pub={k:torch.from_numpy(v.copy())[None] for k,v in full.npz(entry['path']).items()}
        with torch.no_grad():ctx=base.encode(pub).context.numpy()[0]
        fold=par['folds'][record['fold']]
        assert i in fold['TEST'] and i not in fold['FIT'] and i not in fold['DEV']
        actual={}
        for arm in ARMS:
            x=feature(ctx,g['mask'],'encoder' if arm=='encoder' else 'mask')[None]
            choice=choose(fold['rules'][arm],x,np.array(par['credit_upper']))
            actual[arm]=int(choice[0])
        assert actual==record['choices']
        samples={arm:[] for arm in ARMS};m=g['mask']
        with tempfile.TemporaryDirectory(dir=study) as temp:
            d=Path(temp);pool={}
            for arm in ARMS:
                program=PROGRAM[actual[arm]//3];gain=GAIN[actual[arm]%3]
                if program not in pool:
                    pol=build_policy(program,raw,pub,pin);path=d/(program+'.json');write_json(path,pol.payload());pool[program]=(pol,path)
                pol,path=pool[program]
                for j in range(protocol['fresh_validation_reps']):
                    stream=seeds(protocol,'frozen-prospective-final',i,j)
                    leaf=d/f'rep-{j:02d}'/arm
                    with torch.no_grad():
                        _,r=complete_history_path(models[gain],pub,pol,path,stream,leaf,
                            {'study':protocol['study'],'arm':arm,'public_index':i,'gain':gain,'frozen_choice':actual[arm]})
                    samples[arm].append(packet(leaf))
                    assert r['owned_streams']==stream
            ids=[v['representative_config_id'] for v in g['observable_law']]
            mass=np.array([float(fraction(v['weight'])) for v in g['observable_law']])
            target=[templates[v] for v in ids];tt=float(mass@gram[np.ix_(ids,ids)]@mass)
            scores={}
            for arm,packets in samples.items():
                scores[arm]=score(as_law(packets,1.),target,mass,tt)
                scores[arm]['credits']=np.mean([r['service_account']['spent_service_credits'] for r,_,_ in packets]).item()
            row={'id':i,'group':record['group'],'mask':m,'prior':g['input_mass'],'choices':actual,'scores':scores}
            write_json(d/'SCORE.json',row)
            row['archive']=keep_archive(d,out/f'group-{i:03d}.tar.gz')
        write_json(out/f'group-{i:03d}.json',row);results.append(row)
        if (i+1)%40==0:print('actual test groups',i+1,flush=True)
    assert len(results)==560 and hashes=={s:tensor_digest(m.state_dict()) for s,m in models.items()}
    save={'study':protocol['study'],'actual_paths':4480,'actual_media':17920,'new_paired_streams':1120,
          'original_raw_files':sum(v['archive']['members'] for v in results),'original_raw_bytes':sum(v['archive']['raw_bytes'] for v in results),
          'compressed_bytes':sum(v['archive']['bytes'] for v in results),'all':summarize(results),
          'mask':{str(m):summarize([r for r in results if r['mask']==m]) for m in range(1,16)},
          'frozen_parameters_sha':file_sha(trained/'FOLDS-AND-PARAMETERS.json'),'frozen_predictions_sha':file_sha(trained/'FROZEN-560-PREDICTIONS.json')}
    write_json(out/'RESULT.json',save);print(save['all'],flush=True)


if __name__=='__main__':main(*(Path(z) for z in sys.argv[1:]))
