"""Frozen public SCAN direct-edit/gradient comparison for HeptaRuntime GPU jobs.

Source/model/program hashes are pinned. All training data exclude both declared
validation and test commands. C selects checkpoints; F is read only after all
choices are frozen. Original tests were already public: this is reproduction,
not a new unseen benchmark. Only public artifacts are downloaded.
"""
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

os.environ.update(OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',
                  CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_DISABLE_TELEMETRY='1')
COMMIT='297c24db4b63c09a78d3552ac5f90865eaf95c9a'
out={'schema':'hepta.wsp.scan-gradient.v1','source_commit':COMMIT,'complete':False}
started=time.monotonic()


def save():
    out['wall_seconds']=time.monotonic()-started
    Path('result.json.gz').write_bytes(gzip.compress(json.dumps(out,allow_nan=False).encode(),mtime=0))


def stage(name):
    out['stage']=name;save();print(name,flush=True)


def run():
    import numpy as np
    import torch
    import torch.nn.functional as F
    torch.set_num_threads(2)
    out['environment']={'python':platform.python_version(),'numpy':np.__version__,
                        'torch':torch.__version__,'cuda':torch.cuda.is_available()}
    assert sys.version_info>=(3,12)
    assert torch.cuda.is_available(),'This protocol requires an already allocated CUDA GPU.'
    stage('fetching_public_source')
    repo=Path('weightcode_source').absolute()
    subprocess.run(['git','clone','--quiet','--filter=blob:none','--no-checkout',
                    'https://github.com/Gen-Verse/WeightCode.git',str(repo)],check=True,timeout=120)
    subprocess.run(['git','-C',str(repo),'checkout','--quiet',COMMIT],check=True,timeout=120)
    actual=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    assert actual==COMMIT
    sys.path.insert(0,str(repo))
    from weightcode.baselines.instance_io import load_instance
    from weightcode.baselines.fit import seqgrad as SG,scanrefs as R
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.evalkit import scanskill as K
    from weightcode.examples.fetch import hf_files,checked_files,HF_REVISION,HF_SHA256SUMS_SHA256
    from weightcode.examples.scan import (INSTANCE_ID,SESSION_ID,PROGRAM_SHA256,
                                        CHILD_SHA256,SCAN_RAW_URL,test_rows)
    from weightcode.harness.seqskill import scan_experience
    from weightcode.models import transformer as T
    out['device']=R.configure_device('cuda')
    out['data_revision']=HF_REVISION;out['data_manifest_sha256']=HF_SHA256SUMS_SHA256
    download=Path('public_inputs')
    hf_files([f'weights/instances/{INSTANCE_ID}/',f'records/sessions/{SESSION_ID}/final/'],download/'hf')
    checked_files({p:SCAN_RAW_URL.format(commit=S.SCAN_COMMIT,path=p)for p in S.RAW_SHA256},
                  S.RAW_SHA256,download/'scan')
    inst=load_instance(download/'hf/weights/instances'/INSTANCE_ID)
    base=inst.params
    assert inst.params_sha256=='9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc'
    new,old=test_rows(download/'scan',inst.private)
    built=S.build_condition_splits(download/'scan','addprim_jump')
    check_new,check_old=built.private['V_select'],built.private['old_select']
    experience,record=scan_experience(inst)
    xe=np.concatenate([experience['x_prim'],experience['x_old']])
    ye=np.concatenate([experience['y_prim'],experience['y_old']])
    assert len(xe)==65
    held=set(S.decode(new['x']))|set(S.decode(old['x']))
    validation=set(S.decode(check_new['x']))|set(S.decode(check_old['x']))
    assert not held&validation
    assert not set(S.decode(xe))&(held|validation)
    excluded=held|validation|set(S.decode(xe))
    grammar=S.grammar_commands()
    rng=np.random.default_rng(20261214)
    commands=[]
    for primitive in (True,False):
        pool=[c for c in grammar if c not in excluded and S.has_primitive(c,'addprim_jump')==primitive]
        commands.extend(pool[int(i)]for i in rng.choice(len(pool),512,replace=False))
    xr,yr=S.encode(commands)
    assert not set(commands)&excluded and len(set(commands))==1024
    datasets={'experience65':(xe,ye),
              'rules1024_plus_experience65':(np.concatenate([xr,xe]),np.concatenate([yr,ye]))}
    out['protocol']={'data_seed':20261214,'learning_rates':[0.0001,0.001,0.01,0.1],
        'step_checkpoints':[10,30,100,300],'microbatch':128,'full_batch_token_mean':True,
        'primary_fixed':{'lr':0.001,'steps':300},'trainable_scopes':['full','program_mask_257'],
        'mask_information':'Mask positions are supplied by the published edit; values are trained from base.',
        'selection':'C old EM >= baseline old EM - 0.005, then C new EM, old EM, lower steps and lower lr; original always included',
        'test_read':'Only per-arm C choices and fixed primary checkpoints after every C choice is frozen.',
        'published_benchmark':True,'new_independent_trained_models':False,
        'grammar_examples':1024,'grammar_heldout_overlap':0,'experience_heldout_overlap':0,
        'commands_sha256':hashlib.sha256('\n'.join(commands).encode()).hexdigest(),
        'experience_sha256':record['content_sha256']}
    out['inputs']={'base_sha256':inst.params_sha256,'program_sha256':PROGRAM_SHA256,
        'test_new':len(new['x']),'test_old':len(old['x']),
        'validation_new':len(check_new['x']),'validation_old':len(check_old['x'])}
    stage('reconstructing_published_program')
    code=download/f'hf/records/sessions/{SESSION_ID}/final/centroid_meanrow_floor.py'
    assert hashlib.sha256(code.read_bytes()).hexdigest()==PROGRAM_SHA256
    spec=importlib.util.spec_from_file_location('recorded_weight_program',code)
    prog=importlib.util.module_from_spec(spec);spec.loader.exec_module(prog)
    layout=json.loads((inst.instance_dir/'model_spec.json').read_bytes())
    tic=time.monotonic()
    delta=prog.update({'params':base,'forward':inst.forward,'layout':layout},experience)
    child={k:(v.astype(np.float64)+delta.get(k,0)).astype(np.float32)for k,v in base.items()}
    out['program_seconds']=time.monotonic()-tic
    assert params_sha256(child)==CHILD_SHA256
    masks={k:(base[k]!=child[k])for k in base if np.any(base[k]!=child[k])}
    assert sum(int(m.sum())for m in masks.values())==257
    out['parity']=R.device_parity(SG.rebuild(base),base,inst.forward,xe,'cuda')
    # Verify the microbatch objective on actual examples before long fits.
    model=SG.rebuild(base).to('cuda')
    xt=torch.tensor(xe,device='cuda');yt=torch.tensor(ye,device='cuda')
    model.zero_grad(set_to_none=True);SG.token_loss(model,xt,yt).backward()
    direct_grad={n:p.grad.detach().clone()for n,p in model.named_parameters()}
    denom=int((ye!=-1).sum());model.zero_grad(set_to_none=True)
    for a in range(0,len(xe),17):
        logits=model(xt[a:a+17]);loss=F.cross_entropy(logits.reshape(-1,7),yt[a:a+17].reshape(-1),ignore_index=-1,reduction='sum')/denom
        loss.backward()
    gd=max(float((p.grad-direct_grad[n]).abs().max())for n,p in model.named_parameters())
    scale=max(float(g.abs().max())for g in direct_grad.values())
    assert gd<=2e-5*max(scale,1e-6),(gd,scale)
    out['microbatch_gradient']={'max_abs_difference':gd,'max_abs_reference':scale,'bound':2e-5*max(scale,1e-6)}
    del model,xt,yt,direct_grad;torch.cuda.empty_cache()
    baseline_c={k:K.predict(inst.forward,base,part['x'],64)for k,part in [('new',check_new),('old',check_old)]}
    compact=lambda r:{k:r[k]for k in ('new','old','gain_points','clean_points','joint_points')}
    cbase=K.scan_readout_arrays(check_new,check_old,inst.forward,base,base,64,base_pred=baseline_c)
    records=[];snapshots={}
    for dataset,(xx,yy)in datasets.items():
      for scope in ('full','program_mask_257'):
       for lr in (0.0001,0.001,0.01,0.1):
        stage(f'training:{dataset}:{scope}:{lr}')
        torch.manual_seed(20261214)
        model=SG.rebuild(base).to('cuda');named=dict(model.named_parameters())
        names=sorted(base)if scope=='full'else sorted(masks)
        for n,p in named.items():p.requires_grad_(n in names)
        gm={k:torch.tensor(m,dtype=torch.float32,device='cuda')for k,m in masks.items()}if scope!='full'else{}
        opt=torch.optim.Adam([named[k]for k in names],lr=lr,betas=(.9,.999),eps=1e-8,weight_decay=0,foreach=False)
        x=torch.tensor(xx,device='cuda');y=torch.tensor(yy,device='cuda');denom=int((yy!=-1).sum())
        training_seconds=0.;seen=0;seen_labels=0
        for step in range(1,301):
            torch.cuda.synchronize();tic=time.monotonic();opt.zero_grad(set_to_none=True);loss_total=0.
            for a in range(0,len(x),128):
                logits=model(x[a:a+128]);loss=F.cross_entropy(logits.reshape(-1,7),y[a:a+128].reshape(-1),ignore_index=-1,reduction='sum')/denom
                loss.backward();loss_total+=float(loss.detach())
            for n,m in gm.items():named[n].grad.mul_(m)
            opt.step();torch.cuda.synchronize();training_seconds+=time.monotonic()-tic
            seen+=len(x);seen_labels+=denom
            if step not in (10,30,100,300):continue
            params=T.export_seq_params(model)
            if scope!='full':
                assert all(np.array_equal(base[k][~masks[k]],params[k][~masks[k]])if k in masks else np.array_equal(base[k],params[k])for k in base)
            key=f'{dataset}:{scope}:{lr}:{step}'
            tic=time.monotonic()
            c=K.scan_readout_arrays(check_new,check_old,inst.forward,base,params,64,base_pred=baseline_c)
            rec={'key':key,'dataset':dataset,'scope':scope,'lr':lr,'steps':step,
                 'loss_before_last_update':loss_total,'training_seconds':training_seconds,
                 'training_rows_seen':seen,'training_label_tokens_seen':seen_labels,
                 'validation_seconds':time.monotonic()-tic,'validation':compact(c),
                 'changed':sum(int((base[k]!=params[k]).sum())for k in base),'params_sha256':params_sha256(params)}
            records.append(rec);snapshots[key]=params;out['candidates']=records;save()
        del model,opt,named,x,y,gm;torch.cuda.empty_cache()
    selected={};primaries={}
    for dataset in datasets:
      for scope in ('full','program_mask_257'):
        arm=dataset+':'+scope
        valid=[r for r in records if r['dataset']==dataset and r['scope']==scope and r['validation']['old']['em_child']>=cbase['old']['em_base']-.005]
        choices=valid+[{'key':'original','validation':compact(cbase),'steps':0,'lr':0}]
        selected[arm]=max(choices,key=lambda r:(r['validation']['new']['em_child'],r['validation']['old']['em_child'],-r['steps'],-r['lr']))['key']
        primaries[arm]=next(r['key']for r in records if r['dataset']==dataset and r['scope']==scope and r['lr']==.001 and r['steps']==300)
    out['C_selected']=selected;out['fixed_primary']=primaries
    out['selection_frozen_before_F']=True
    stage('frozen_test_readout')
    baseline_f={k:K.predict(inst.forward,base,part['x'],64)for k,part in [('new',new),('old',old)]}
    test_models={'original':base,'published_program':child}
    for key in set(selected.values())|set(primaries.values()):
        if key!='original':test_models[key]=snapshots[key]
    out['test']={}
    for name,params in test_models.items():
        r=K.scan_readout_arrays(new,old,inst.forward,base,params,64,base_pred=baseline_f)
        out['test'][name]=compact(r);save()
    assert params_sha256(base)==inst.params_sha256
    out['original_unchanged']=True;out['complete']=True;stage('complete')


try:
    run()
except BaseException as exc:
    out['failure']={'type':type(exc).__name__,'message':str(exc)[:1000],'traceback':traceback.format_exc()[-4000:]}
    save();print(json.dumps(out['failure']),flush=True)
    raise
