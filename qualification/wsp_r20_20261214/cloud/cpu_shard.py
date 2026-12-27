"""Public SCAN CPU comparison. Independent of all cloud receipts.

Use a new directory per shard with cpu_shard.py, public_child.json.
Run python -B cpu_shard.py SHARD PUBLIC_INPUTS_ROOT [--bench].
C only. Public input command IDs from F are excluded from training.
"""
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
SHARD=int(sys.argv[1])
PUBLIC_PATCH=json.loads(Path(__file__).with_name('public_child.json').read_bytes())
import traceback

os.environ.update(OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',
                  CUBLAS_WORKSPACE_CONFIG=':4096:8',HF_HUB_DISABLE_TELEMETRY='1')
COMMIT='297c24db4b63c09a78d3552ac5f90865eaf95c9a'
out={'schema':'hepta.wsp.scan-cpu-independent.v1','source_commit':COMMIT,'complete':False}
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
                        'torch':torch.__version__,'gpu_visible':torch.cuda.is_available()}
    assert sys.version_info>=(3,12)
    assert SHARD in (2,3,4,5,6,7)
    assert not torch.cuda.is_available()
    torch.use_deterministic_algorithms(True)
    stage('checking_pinned_public_cache')
    download=Path(sys.argv[2]).resolve()
    repo=download/'source'
    assert json.loads((download/'BYTE_RECOVERY_RESULT_V2.json').read_bytes())['upstream_commit']==COMMIT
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
    out['device']=R.configure_device('cpu')
    out['data_revision']=HF_REVISION;out['data_manifest_sha256']=HF_SHA256SUMS_SHA256
    for name, expected in S.RAW_SHA256.items():
        assert hashlib.sha256((download/'scan'/name).read_bytes()).hexdigest()==expected
    assert hashlib.sha256((download/'hf/records/sessions'/SESSION_ID/'final/centroid_meanrow_floor.py').read_bytes()).hexdigest()==PROGRAM_SHA256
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
    assert out['protocol']['commands_sha256']=='7535031780ca556b4596db563bac9022ffd5d8e35ea9171af06634c543888bc4'
    assert out['protocol']['experience_sha256']=='9806cdd3425e394089f2083f147c6a3957e97e54fac2923dee346838f3504255'
    out['script_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    out['official_cloud_receipt']=False
    out['threads']=torch.get_num_threads()
    stage('loading_previously_verified_public_program_output')
    assert PUBLIC_PATCH['base_sha256']==inst.params_sha256
    assert PUBLIC_PATCH['child_sha256']==CHILD_SHA256
    assert PUBLIC_PATCH['program_sha256']==PROGRAM_SHA256
    child={k:v.copy()for k,v in base.items()}
    for k,p in PUBLIC_PATCH['patch'].items():
        assert list(child[k].shape)==p['shape']
        child[k].reshape(-1)[p['indices']]=np.array(p['child_f32_bits'],dtype=np.uint32).view(np.float32)
    assert params_sha256(child)==CHILD_SHA256
    masks={k:(base[k]!=child[k])for k in base if np.any(base[k]!=child[k])}
    assert sum(int(m.sum())for m in masks.values())==257
    out['program_output']={'replayed_in_prior_job':True,'replayed_in_this_job':False,
        'child_sha256':CHILD_SHA256,'delta_artifact_sha256':PUBLIC_PATCH['delta_artifact_sha256']}
    out['shard']={'index':SHARD,'count':8,'phase':'C-only','F_predictions_evaluated':False,
        'dataset':list(datasets)[SHARD//4],
        'scope':('full','program_mask_257')[(SHARD//2)%2],
        'learning_rates':((0.0001,0.001),(0.01,0.1))[SHARD%2]}
    out['parity']=R.device_parity(SG.rebuild(base),base,inst.forward,xe,'cpu')
    # Verify the microbatch objective on actual examples before long fits.
    model=SG.rebuild(base).to('cpu')
    xt=torch.tensor(xe,device='cpu');yt=torch.tensor(ye,device='cpu')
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
    del model,xt,yt,direct_grad
    if '--bench' in sys.argv:
        xx,yy=datasets[out['shard']['dataset']]
        model=SG.rebuild(base).to('cpu')
        named=dict(model.named_parameters())
        names=sorted(base) if out['shard']['scope']=='full' else sorted(masks)
        for n,p in named.items():p.requires_grad_(n in names)
        start=time.monotonic()
        for a in range(0,len(xx),128):
            logits=model(torch.tensor(xx[a:a+128])); loss=F.cross_entropy(logits.reshape(-1,7),torch.tensor(yy[a:a+128].reshape(-1)),ignore_index=-1,reduction='sum')/int((yy!=-1).sum())
            loss.backward()
        print('step_probe_s',time.monotonic()-start,out['microbatch_gradient'],flush=True)
        return
    baseline_c={k:K.predict(inst.forward,base,part['x'],64)for k,part in [('new',check_new),('old',check_old)]}
    compact=lambda r:{k:r[k]for k in ('new','old','gain_points','clean_points','joint_points')}
    # Exactly the same compact metrics, reusing already computed baseline predictions.
    cbase={k:K.part_summary(part['y'],baseline_c[k],baseline_c[k])
           for k,part in [('new',check_new),('old',check_old)]}
    cbase.update(gain_points=0.,clean_points=0.,joint_points=0.)
    out['baseline_validation']=cbase
    out['baseline_prediction_sha256']={k:hashlib.sha256(np.ascontiguousarray(v,dtype='<i8').tobytes()).hexdigest()for k,v in baseline_c.items()}
    records=[];snapshots={}
    for dataset,(xx,yy)in datasets.items():
      if dataset!=out['shard']['dataset']:continue
      for scope in ('full','program_mask_257'):
       if scope!=out['shard']['scope']:continue
       for lr in out['shard']['learning_rates']:
        stage(f'training:{dataset}:{scope}:{lr}')
        torch.manual_seed(20261214)
        model=SG.rebuild(base).to('cpu');named=dict(model.named_parameters())
        names=sorted(base)if scope=='full'else sorted(masks)
        for n,p in named.items():p.requires_grad_(n in names)
        gm={k:torch.tensor(m,dtype=torch.float32,device='cpu')for k,m in masks.items()}if scope!='full'else{}
        opt=torch.optim.Adam([named[k]for k in names],lr=lr,betas=(.9,.999),eps=1e-8,weight_decay=0,foreach=False)
        x=torch.tensor(xx,device='cpu');y=torch.tensor(yy,device='cpu');denom=int((yy!=-1).sum())
        training_seconds=0.;seen=0;seen_labels=0
        for step in range(1,301):
            tic=time.monotonic();opt.zero_grad(set_to_none=True);loss_total=0.
            for a in range(0,len(x),128):
                logits=model(x[a:a+128]);loss=F.cross_entropy(logits.reshape(-1,7),y[a:a+128].reshape(-1),ignore_index=-1,reduction='sum')/denom
                loss.backward();loss_total+=float(loss.detach())
            for n,m in gm.items():named[n].grad.mul_(m)
            opt.step();training_seconds+=time.monotonic()-tic
            seen+=len(x);seen_labels+=denom
            if step not in (10,30,100,300):continue
            params=T.export_seq_params(model)
            if scope!='full':
                assert all(np.array_equal(base[k][~masks[k]],params[k][~masks[k]])if k in masks else np.array_equal(base[k],params[k])for k in base)
            key=f'{dataset}:{scope}:{lr}:{step}'
            tic=time.monotonic()
            cpred={k:K.predict(inst.forward,params,part['x'],64)for k,part in [('new',check_new),('old',check_old)]}
            c={k:K.part_summary(part['y'],baseline_c[k],cpred[k])for k,part in [('new',check_new),('old',check_old)]}
            c['gain_points']=100*c['new']['delta'];c['clean_points']=100*c['old']['delta'];c['joint_points']=c['gain_points']+c['clean_points']
            rec={'key':key,'dataset':dataset,'scope':scope,'lr':lr,'steps':step,
                 'loss_before_last_update':loss_total,'training_seconds':training_seconds,
                 'training_rows_seen':seen,'training_label_tokens_seen':seen_labels,
                 'validation_seconds':time.monotonic()-tic,'validation':compact(c),
                 'changed':sum(int((base[k]!=params[k]).sum())for k in base),'params_sha256':params_sha256(params),
                 'validation_prediction_sha256':{k:hashlib.sha256(np.ascontiguousarray(v,dtype='<i8').tobytes()).hexdigest()for k,v in cpred.items()}}
            records.append(rec);snapshots[key]=params;out['candidates']=records;save()
            print('C',key,c['new']['fixed'],round(c['old']['em_child']*1000),round(training_seconds,2),flush=True)
        del model,opt,named,x,y,gm
    # Select local maximum with precisely the original C ordering. The global
    # maximum is computed only after all eight declared shards are collected.
    valid=[r for r in records if r['validation']['old']['em_child']>=cbase['old']['em_base']-.005]
    original={'key':'original','validation':compact(cbase),'steps':0,'lr':0}
    chosen=max(valid+[original],key=lambda r:(r['validation']['new']['em_child'],r['validation']['old']['em_child'],-r['steps'],-r['lr']))['key']
    primaries=[r['key']for r in records if r['lr']==.001 and r['steps']==300]
    keep=sorted((set(primaries)|{chosen})-{'original'})
    packed={};meta={}
    for i,key in enumerate(keep):
        prefix=f'p{i}::';params=snapshots[key]
        meta[key]={'prefix':prefix,'params_sha256':params_sha256(params)}
        for name,value in params.items():packed[prefix+name]=value
    np.savez_compressed('params.npz',**packed)
    out['parameter_artifact']={'sha256':hashlib.sha256(Path('params.npz').read_bytes()).hexdigest(),
        'bytes':Path('params.npz').stat().st_size,'models':meta,
        'public_benchmark_only':True}
    out['local_C_selected']=chosen;out['fixed_primary']=primaries
    assert len(records)==8
    assert params_sha256(base)==inst.params_sha256
    out['original_unchanged']=True;out['complete']=True
    out['full_study_complete']=False;stage('complete_C_only_shard')


try:
    run()
except BaseException as exc:
    out['failure']={'type':type(exc).__name__,'message':str(exc)[:1000],'traceback':traceback.format_exc()[-4000:]}
    save();print(json.dumps(out['failure']),flush=True)
    raise
