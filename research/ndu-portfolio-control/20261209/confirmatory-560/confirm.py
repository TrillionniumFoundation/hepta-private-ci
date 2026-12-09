"""Prospective native paired clusters at fixed, proportionately allocated public conditions."""
import copy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile
import numpy as np
import torch
from collect import GAIN, PROGRAM, as_law, build_policy, packet, target_gram
from collect_tree import keep_archive
from cross_public import distribution, score
from history_only_controller_v1.forward import complete_history_path, file_sha, write_json
from proper_joint_training_v1.data import TargetTable, fraction
from proper_joint_data_v1.frozen.observable_codec_v3 import read_observation
from run_intervention import configure_model, seeds
from train import choose, feature
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest

def read(p):return json.loads(p.read_bytes())
def endpoints(q):
    d,cost=((0,65),(3,140),(3,155))[q//3]
    return d,cost,1/(2+(190-cost)/760),1/(1+(190-cost)/760)
def functional(y,d):
    return y/(1+d*y/16)
def bounds(q,prior_w):
    d,c,l,u=endpoints(q);b=d/16
    z=min(u,max(l,prior_w/(1-b*prior_w)))
    g=lambda v:functional(v,d)
    def tangent(v):return g(z)+(v-z)/(1+b*z)**2
    return (l,u,g(l),g(u),tangent(l),tangent(u),z)
def stop(data,target,weights):
    result=[]
    for r,obs,ps in data:
        c=r['service_account']['spent_service_credits']
        val=0.
        for t,wt in zip(target,weights):
            kernel,_=distribution(obs,t)
            a,b=(q[int(k)] for q,k in zip(ps,t['text']))
            val+=wt*np.dot([a*b,a*(1-b)+(1-a)*b,(1-a)*(1-b)],1/(1+kernel+(190-c)/760))
        result.append(float(val))
    return result
def main(t,ret,study,shard):
    plan=read(study/'PLAN.json');tplan=read(t/'PLAN.json');p=t/'joint-head-control-v1';e=p/'encoder-trained-across-inputs-v1'
    fit=e/'trained'
    assert file_sha(fit/'FROZEN-560-PREDICTIONS.json')==plan['previous_frozen_predictions_sha256']
    assert file_sha(fit/'FOLDS-AND-PARAMETERS.json')==plan['previous_frozen_parameters_sha256']
    frozen=read(fit/'FROZEN-560-PREDICTIONS.json');par=read(fit/'FOLDS-AND-PARAMETERS.json')
    full=TargetTable(ret/'original-data/qualification');base,_=configure_model(ret,tplan)
    trainable={}
    for gain in GAIN:
        m=copy.deepcopy(base)
        with torch.no_grad():
            m.emissions['text'].weight.mul_(gain);m.emissions['text'].bias.mul_(gain)
        trainable[gain]=m
    original_model={k:tensor_digest(m.state_dict()) for k,m in trainable.items()}
    templates=[read_observation(full.root/f'templates/config-{i:03d}/media')[0] for i in range(64)]
    gram=target_gram(templates)
    table=p/'solved-v2/FIT-POLICY.json';raw=read(table);pin=file_sha(table)
    groups=full.post['groups'];mass=sum(fraction(g['input_mass']) for i,g in enumerate(groups) if frozen[i]['choices']['encoder']!=4)
    assert mass==Fraction(1719,4000)
    out=study/f'shard-{shard}';out.mkdir(exist_ok=False)
    totals=[];running=0
    for i,(record,g) in enumerate(zip(frozen,groups)):
        ref=4;alt=record['choices']['encoder']
        if ref==alt or i%plan['shards']!=shard:continue
        assert shutil.disk_usage(study).free>12*2**30
        w=fraction(g['input_mass']);count=math.ceil(plan['allocation_base']*w/mass)
        assert record['public_sha256']==g['public_sha256']
        prior=read(e/'fresh-deployed'/f'group-{i:03d}.json')
        assert prior['choices']['encoder']==alt and prior['choices']['original']==4
        old=[prior['scores'][k] for k in ('original','encoder')]
        wood=[1/v['U_RB_plugin'] for v in old];temp=[bounds(q,m) for q,m in zip([ref,alt],wood)]
        ent=full.projections[g['mask'],g['config_ids'][0]]
        pub={k:torch.from_numpy(v.copy())[None] for k,v in full.npz(ent['path']).items()}
        with torch.no_grad():ctx=base.encode(pub).context.numpy()[0]
        fold=par['folds'][record['fold']];assert i in fold['TEST'] and int(choose(fold['rules']['encoder'],feature(ctx,g['mask'],'encoder')[None],np.asarray(par['credit_upper']))[0])==alt
        ids=[v['representative_config_id'] for v in g['observable_law']]
        target=[templates[z] for z in ids];prob=np.array([float(fraction(v['weight'])) for v in g['observable_law']])
        tt=float(prob@gram[np.ix_(ids,ids)]@prob)
        clusters=[]
        with tempfile.TemporaryDirectory(dir=out) as tempdir:
            d=Path(tempdir);tables={}
            for q in [ref,alt]:
                program=PROGRAM[q//3]
                if program not in tables:
                    ctl=build_policy(program,raw,pub,pin);pf=d/(program+'.json');write_json(pf,ctl.payload());tables[program]=(ctl,pf)
            for r in range(count):
                observations=[];u_estim=[];z_by_arm=[]
                for q,arm in [(ref,'original'),(alt,'encoder')]:
                    program=PROGRAM[q//3];gain=GAIN[q%3];ctl,pf=tables[program];packets=[]
                    for j in range(2):
                        stream=seeds(plan,'new-independent-confirmation',i,2*r+j)
                        leaf=d/f'cluster-{r:04d}'/f'rep-{j}'/arm
                        with torch.no_grad():
                            _,rec=complete_history_path(trainable[gain],pub,ctl,pf,stream,leaf,
                                  {'study':plan['study'],'arm':arm,'public_index':i,'cluster':r,'gain':gain})
                        assert rec['owned_streams']==stream and rec['service_account']['spent_service_credits']==endpoints(q)[1]
                        packets.append(packet(leaf))
                    data=as_law(packets,1.)
                    estimate=score(data,target,prob,tt);u_estim.append(estimate)
                    zz=stop(data,target,prob);z_by_arm.append(zz)
                    dep,_,lo,hi=endpoints(q);b=dep/16;anchor=temp[len(observations)][6]
                    assert all(lo-1e-12<=v<=hi+1e-12 for v in zz)
                    L=sum(functional(v,dep) for v in zz)/2
                    U=functional(anchor,dep)+(sum(zz)/2-anchor)/(1+b*anchor)**2
                    assert L<=U+1e-12
                    observations.append((L,U))
                clusters.append({'r':r,'R':u_estim[1]['R_RB']-u_estim[0]['R_RB'],'R_sampled':u_estim[1]['R_U']-u_estim[0]['R_U'],
                        'inverse_lower':observations[1][0]-observations[0][1],'inverse_upper':observations[1][1]-observations[0][0],
                        'z':z_by_arm,'reference_and_candidate_scores':u_estim})
            item={'index':i,'public_sha256':g['public_sha256'],'weight':g['input_mass'],'allocation':count,'options':[ref,alt],
                  'center_r':old[1]['R_RB']-old[0]['R_RB'],'center_w':wood[1]-wood[0],
                  'ranges':[[-3.,3.],[temp[1][2]-temp[0][5],temp[1][3]-temp[0][4]],
                           [temp[1][4]-temp[0][3],temp[1][5]-temp[0][2]]],
                  'anchors':[v[6] for v in temp],'clusters':clusters}
            write_json(d/'SCIENTIFIC.json',item);item['archive']=keep_archive(d,out/f'group-{i:03d}.tar.gz')
        write_json(out/f'group-{i:03d}.json',item);totals.append([i,count,item['archive']]);running+=count
        if len(totals)%10==0:print(shard,'finished groups/clusters',len(totals),running,flush=True)
    assert original_model=={k:tensor_digest(m.state_dict()) for k,m in trainable.items()}
    write_json(out/'RESULT.json',{'groups':totals,'clusters':running,'paths':running*4,'media':running*16})
    print(shard,running,flush=True)
