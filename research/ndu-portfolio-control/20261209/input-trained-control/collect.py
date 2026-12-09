"""Collect matched causal controls at every public condition and integrate three true head gains."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile

import numpy as np
from scipy.special import softmax
import torch

from collect_tree import keep_archive
from cross_public import distribution,score
from deploy_full import compile_table
from history_only_controller_v1.forward import complete_history_path,file_sha,write_json
from proper_joint_training_v1.data import TargetTable
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from run_intervention import configure_model,seeds
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest

GAIN=(.5,1.,2.)
PROGRAM=('stop','history','shared-audio-video')
def read(p):return json.loads(p.read_bytes())


def build_policy(program,raw,pub,pin):
    static=[] if program=='stop' else ['shared','audio','video']
    ctl={'best_static_word':static,'complete_empirical_policy_on_observed_nodes':raw}
    return compile_table(ctl,'feedback' if program=='history' else 'static',pub,pin)


def packet(path):
    with np.load(path/'OBSERVATION.npz') as ds:obs={k:ds[k] for k in ds.files}
    val,pins=read_observation(path/'media')
    receipt=read(path/'PATH.json')
    assert pins==receipt['media_sha256'] and all(np.array_equal(v,obs[k]) for k,v in val.items())
    z=torch.load(path/'RAW_DECODER.pt',weights_only=True,map_location='cpu')['text']
    return receipt,obs,[v.numpy().ravel() for v in z]


def former(archive,receipt):
    assert file_sha(archive)==receipt['archive']['sha256']
    rows=[]
    with tarfile.open(archive,'r:gz') as tar:
        for j in range(4):
            pre=f'rep-{j:02d}/original/'
            def val(n):return tar.extractfile(pre+n).read()
            r=json.loads(val('PATH.json'))
            with np.load(io.BytesIO(val('OBSERVATION.npz'))) as ds:obs={k:ds[k] for k in ds.files}
            b=val('RAW_DECODER.pt');assert hashlib.sha256(b).hexdigest()==r['decoder']['file_sha256']
            z=torch.load(io.BytesIO(b),map_location='cpu',weights_only=True)['text']
            rows.append((r,obs,[v.numpy().ravel() for v in z]))
    return rows


def as_law(rows,gain):
    return [(r,o,[softmax(gain*v) for v in z]) for r,o,z in rows]


def target_gram(templates):
    g=np.zeros((64,64))
    for i in range(64):
        for j in range(i+1):
            k,m=distribution(templates[i],templates[j]);g[i,j]=g[j,i]=k[m]
    return g


def main(t,retained,study):
    plan=read(study/'PLAN.json');out=study/'training-opportunities';out.mkdir(exist_ok=False)
    p=t/'joint-head-control-v1';cross=p/'all-public-560-transfer-v1';treeplan=read(t/'PLAN.json')
    base,_=configure_model(retained,treeplan);pin=tensor_digest(base.state_dict())
    dataset=TargetTable(retained/'original-data/qualification')
    originalplan=read(cross/'CROSS_PUBLIC_PLAN.json')
    table=p/'solved-v2/FIT-POLICY.json';raw=read(table);tablepin=file_sha(table)
    templates=[read_observation(dataset.root/f'templates/config-{i:03d}/media')[0] for i in range(64)]
    gram=target_gram(templates);records=[]
    for i,group in enumerate(dataset.post['groups']):
        assert shutil.disk_usage(study).free>8*2**30
        gid=group['group_id'];mask=group['mask'];gsrc=cross/'actual'
        gold=read(gsrc/f'group-{i:03d}.json');assert gold['group']==gid and gold['mask']==mask
        cols={'history':former(gsrc/f'group-{i:03d}.tar.gz',gold)}
        ids=[z['representative_config_id'] for z in group['observable_law']]
        w=np.array([int(z['weight'][0])/int(z['weight'][1]) for z in group['observable_law']])
        target=[templates[j] for j in ids];tt=float(w@gram[np.ix_(ids,ids)]@w)
        proj=dataset.projections[mask,group['config_ids'][0]]
        pub={k:torch.from_numpy(v.copy())[None] for k,v in dataset.npz(proj['path']).items()}
        with torch.no_grad():context=base.encode(pub)
        if hasattr(context,'context'):context=context.context
        assert context.shape==(1,32)
        with tempfile.TemporaryDirectory(dir=out) as where:
            d=Path(where)
            for name in ('stop','shared-audio-video'):
                policy=build_policy(name,raw,pub,tablepin);pp=d/(name+'.json');write_json(pp,policy.payload())
                cols[name]=[]
                for j in range(4):
                    stream=seeds(originalplan,'prospective-public',i,j)
                    assert cols['history'][j][0]['owned_streams']==stream
                    leaf=d/name/f'rep-{j:02d}'
                    with torch.no_grad():
                        _,receipt=complete_history_path(base,pub,policy,pp,stream,leaf,{'study':plan['study'],'arm':name,'group':i})
                    assert receipt['owned_streams']==stream
                    cols[name].append(packet(leaf))
            options=[]
            for name in PROGRAM:
                for gain in GAIN:
                    data=as_law(cols[name],gain)
                    scored=score(data,target,w,tt)
                    if name=='history' and gain in (1.,2.):
                        reference=gold['scores']['original' if gain==1 else 'trained']
                        for key in ('R_RB','U_RB_plugin','text_NLL'):assert abs(scored[key]-reference[key])<1e-12
                    cost=np.mean([r['service_account']['spent_service_credits'] for r,_,_ in data])
                    options.append({'program':name,'gain':gain,'W':1/scored['U_RB_plugin'],'R':scored['R_RB'],'C':float(cost),'NLL':scored['text_NLL']})
            record={'id':i,'group':gid,'public_sha256':group['public_sha256'],'prior':group['input_mass'],'mask':mask,
                    'encoder_initial':context.numpy()[0].tolist(),'options':options,'parent_complete_originals':gold['archive']['sha256']}
            write_json(d/'FITTING_INPUT.json',record);archive=keep_archive(d,out/f'group-{i:03d}.tar.gz')
        write_json(out/f'group-{i:03d}.json',{'archive':archive,**record});records.append(record)
        if (i+1)%40==0:print('complete intervention groups',i+1,flush=True)
    assert len(records)==560 and tensor_digest(base.state_dict())==pin
    write_json(out/'ROWS.json',records)
    write_json(out/'RESULT.json',{'groups':560,'output_options':9,'new_actual_paths':4480,'reused_actual_paths':2240,'new_media':17920,
               'conditional_group_options':5040,'table':file_sha(out/'ROWS.json'),'model_source':pin})


if __name__=='__main__':main(*(Path(v) for v in sys.argv[1:]))
