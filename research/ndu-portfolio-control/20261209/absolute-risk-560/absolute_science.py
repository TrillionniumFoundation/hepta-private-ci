"""Prospective absolute per-input risk on all frozen encoder decisions."""
import copy,hashlib,json,math,shutil,sys,tempfile
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import torch
from collect import GAIN,PROGRAM,as_law,build_policy,packet,target_gram
from collect_tree import keep_archive
from cross_public import score
from history_only_controller_v1.forward import complete_history_path,file_sha,write_json
from proper_joint_training_v1.data import TargetTable,fraction
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from run_intervention import configure_model,seeds
from train import choose,feature
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest

def read(path):return json.loads(path.read_bytes())
def assignment(groups,plan):
    jobs=[];loads=[0]*plan['shards']
    for i,g in enumerate(groups):
        n=math.ceil(plan['allocation_base']*F(*map(int,g['input_mass'])))
        jobs.append((n*(16+len(g['observable_law'])),i,n))
    out={}
    for cost,i,n in sorted(jobs,key=lambda t:(-t[0],t[1])):
        owner=min(range(len(loads)),key=lambda j:(loads[j],j))
        out[i]=(owner,n)
        loads[owner]+=cost
    return out
def run(tree,ret,study,shard):
    plan=read(study/'PLAN.json')
    assert file_sha(study/'PLAN.json')=='97bfbdfb814b39004c7749541984a46ba9a539bc592952f800cbd62251c4af22'
    p=tree/'joint-head-control-v1';e=p/'encoder-trained-across-inputs-v1';trained=e/'trained'
    frozen_file=trained/'FROZEN-560-PREDICTIONS.json';param_file=trained/'FOLDS-AND-PARAMETERS.json'
    assert file_sha(frozen_file)==plan['previous_frozen_predictions_sha256'] and file_sha(param_file)==plan['previous_frozen_parameters_sha256']
    frozen=read(frozen_file);params=read(param_file)
    table=TargetTable(ret/'original-data/qualification');groups=table.post['groups']
    assert len(frozen)==len(groups)==560 and sum(fraction(g['input_mass']) for g in groups)==1
    model,_=configure_model(ret,read(tree/'PLAN.json'));heads={}
    for gain in GAIN:
        m=copy.deepcopy(model)
        with torch.no_grad():
            m.emissions['text'].weight.mul_(gain);m.emissions['text'].bias.mul_(gain)
        heads[gain]=m
    pins={g:tensor_digest(m.state_dict()) for g,m in heads.items()}
    targets=[read_observation(table.root/f'templates/config-{j:03d}/media')[0] for j in range(64)]
    gram=target_gram(targets);f=p/'solved-v2/FIT-POLICY.json';history=read(f);history_sha=file_sha(f)
    schedule=assignment(groups,plan);out=study/f'shard-{shard}';out.mkdir(exist_ok=False)
    results=[];total=0
    for i,(record,g) in enumerate(zip(frozen,groups,strict=True)):
        owner,n=schedule[i]
        if owner!=shard:continue
        assert shutil.disk_usage(study).free>12*2**30 and record['public_sha256']==g['public_sha256']
        q=record['choices']['encoder'];old=read(e/'fresh-deployed'/f'group-{i:03d}.json')
        assert old['choices']['encoder']==q and old['prior']==g['input_mass']
        center=old['scores']['encoder']['R_RB']
        ent=table.projections[g['mask'],g['config_ids'][0]]
        pub={k:torch.from_numpy(v.copy())[None] for k,v in table.npz(ent['path']).items()}
        fold=params['folds'][record['fold']]
        with torch.no_grad():x=feature(model.encode(pub).context.numpy()[0],g['mask'],'encoder')[None]
        assert i in fold['TEST'] and int(choose(fold['rules']['encoder'],x,np.asarray(params['credit_upper']))[0])==q
        ids=[s['representative_config_id'] for s in g['observable_law']]
        weights=np.array([float(fraction(s['weight'])) for s in g['observable_law']])
        tt=float(weights@gram[np.ix_(ids,ids)]@weights)
        rows=[]
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            d=Path(tmp);pol=build_policy(PROGRAM[q//3],history,pub,history_sha);pf=d/'policy.json';write_json(pf,pol.payload())
            for j in range(n):
                samples=[]
                for k in range(2):
                    rng=seeds(plan,'absolute-new-seeds-all-560',i,2*j+k)
                    leaf=d/f'cluster-{j:04d}'/f'rep-{k}'
                    with torch.no_grad():_,rec=complete_history_path(heads[GAIN[q%3]],pub,pol,pf,rng,leaf,{'study':plan['study'],'public_index':i,'option':q,'rep':k,'cluster':j})
                    assert rec['owned_streams']==rng and rec['service_account']['spent_service_credits']==(65,140,155)[q//3]
                    samples.append(packet(leaf))
                values=score(as_law(samples,1.),[targets[k] for k in ids],weights,tt)
                rows.append([j,values['R_RB'],values['R_U']])
            group={'index':i,'public_sha256':g['public_sha256'],'option':q,'prior':g['input_mass'],'center':center,'n':n,'scores':rows}
            write_json(d/'SCIENTIFIC.json',group);group['archive']=keep_archive(d,out/f'group-{i:03d}.tar.gz')
        write_json(out/f'group-{i:03d}.json',group);results.append([i,n,group['archive']]);total+=n
        if len(results)%25==0:print(shard,len(results),total,flush=True)
    assert pins=={g:tensor_digest(m.state_dict()) for g,m in heads.items()}
    write_json(out/'RESULT.json',{'groups':results,'clusters':total,'neural_paths':2*total,'media':8*total})
    print('finished',shard,len(results),total,flush=True)
