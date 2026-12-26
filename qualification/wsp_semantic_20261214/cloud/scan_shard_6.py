# Public SCAN C-only shard of the unchanged 64-checkpoint protocol.
# The full public program was already replayed and its child hash checked.
# No F prediction is made in this phase.
SHARD = 6
PUBLIC_PATCH = {'base_sha256': '9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc', 'child_sha256': '6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0', 'delta_artifact_sha256': '8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005', 'patch': {'head.bias': {'child_f32_bits': [1089836560], 'indices': [3], 'shape': [7]}, 'head.weight': {'child_f32_bits': [1033287084, 1061822787, 1024113032, 3206932860, 1042207896, 1041455445, 3207476297, 987632725, 3209535922, 3195555905, 3186397884, 1068570761, 3207300127, 3208831464, 1053900661, 1057812357, 1041257110, 1063151514, 3214078329, 3194761349, 3208218292, 1047597594, 1042005027, 1051022672, 1050679021, 3199951229, 3212221320, 3195789841, 1053006545, 1049302387, 3201893692, 3206238940, 3206248776, 3211499071, 3198451932, 1052189299, 1049837906, 1039088082, 3206008195, 3202470891, 3148892368, 1069401188, 1056911784, 3199360153, 1048071227, 1065395092, 3188933024, 3210293556, 1033520736, 1054276847, 3180780654, 1049550670, 1054265552, 3192224718, 3213023933, 1061778446, 3177582988, 3199972269, 1059882974, 1020256604, 1050887867, 1063018386, 3213354627, 3204455299, 3181707998, 1057330979, 3204964133, 3178819647, 3217146913, 3210300410, 1057131828, 1047266588, 3195872754, 3205020820, 3219411605, 1043644612, 3192236665, 1053832872, 1015756489, 3201315293, 3197659102, 1067400389, 3209610648, 1052870427, 1073586011, 1066336207, 3187293499, 1055460723, 1052762493, 3204993335, 3204912004, 3214376061, 3185239698, 1058297863, 1071699712, 1027144712, 3200314993, 1059654875, 1065446172, 1052158619, 3206967085, 1040986990, 1050168640, 3207916918, 3196659187, 1043495291, 1052463792, 3215477870, 3199034809, 3206160387, 1036491142, 3196442352, 3212141300, 3199931867, 3198150681, 3146204256, 1049643793, 1069809818, 1043971368, 3209312789, 3222016584, 3192144248, 1080690198, 1068311536, 1058929196, 3204476820, 1058106424, 3197400086], 'indices': [384, 385, 386, 387, 388, 389, 390, 391, 392, 393, 394, 395, 396, 397, 398, 399, 400, 401, 402, 403, 404, 405, 406, 407, 408, 409, 410, 411, 412, 413, 414, 415, 416, 417, 418, 419, 420, 421, 422, 423, 424, 425, 426, 427, 428, 429, 430, 431, 432, 433, 434, 435, 436, 437, 438, 439, 440, 441, 442, 443, 444, 445, 446, 447, 448, 449, 450, 451, 452, 453, 454, 455, 456, 457, 458, 459, 460, 461, 462, 463, 464, 465, 466, 467, 468, 469, 470, 471, 472, 473, 474, 475, 476, 477, 478, 479, 480, 481, 482, 483, 484, 485, 486, 487, 488, 489, 490, 491, 492, 493, 494, 495, 496, 497, 498, 499, 500, 501, 502, 503, 504, 505, 506, 507, 508, 509, 510, 511], 'shape': [7, 128]}, 'tok_emb.weight': {'child_f32_bits': [1027407595, 1022598082, 1019357381, 999663523, 3177563005, 3164312740, 3148573063, 3167748662, 1014084317, 1035855270, 3162635873, 3156189408, 3176888033, 1034119279, 1023004316, 3169881776, 3175439102, 1022886453, 1027887868, 1040517196, 1028105078, 3180672482, 1005411592, 1023168523, 1020258308, 3156999938, 3153589201, 3163297032, 1033340493, 1009659985, 1029686170, 3177757241, 1025660366, 1020945261, 3177350583, 1013244120, 1027034596, 1025856379, 3186935336, 3127686315, 3174839589, 3163968961, 1027066405, 1030218480, 3178026430, 3167641438, 1022496881, 3178207504, 1003285098, 3157748633, 1036993090, 1027086754, 1027045258, 1012137142, 1015208986, 3179715824, 1019586639, 1025558010, 1030912876, 3178253860, 1011173938, 1030612255, 1010803034, 3184296136, 1028152951, 3158361776, 3163940970, 3170862089, 3144580824, 1038002161, 1026394192, 3179719967, 3162411444, 3170238477, 1032848860, 3182762735, 3171183742, 1020192525, 3183512869, 3168045283, 3128579428, 3180321409, 963079616, 3181555995, 3167213387, 3160597268, 1015736864, 1034358785, 1009943065, 3185103278, 1007772493, 1028134286, 1034733760, 1004539073, 3164071124, 3185459696, 3175582535, 3169318937, 3140256867, 1011190553, 1018459507, 3170314396, 1021363654, 3169611996, 1016207380, 1012289849, 1017834214, 992094320, 1030716133, 1007479710, 3160849457, 3162191300, 1011261712, 1021172310, 3168248174, 3162622371, 3171419808, 3168052607, 3174547071, 1011326146, 983876841, 1025322673, 1010248597, 1032930164, 3171065419, 1033600309, 3162850446, 3181355442], 'indices': [896, 897, 898, 899, 900, 901, 902, 903, 904, 905, 906, 907, 908, 909, 910, 911, 912, 913, 914, 915, 916, 917, 918, 919, 920, 921, 922, 923, 924, 925, 926, 927, 928, 929, 930, 931, 932, 933, 934, 935, 936, 937, 938, 939, 940, 941, 942, 943, 944, 945, 946, 947, 948, 949, 950, 951, 952, 953, 954, 955, 956, 957, 958, 959, 960, 961, 962, 963, 964, 965, 966, 967, 968, 969, 970, 971, 972, 973, 974, 975, 976, 977, 978, 979, 980, 981, 982, 983, 984, 985, 986, 987, 988, 989, 990, 991, 992, 993, 994, 995, 996, 997, 998, 999, 1000, 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008, 1009, 1010, 1011, 1012, 1013, 1014, 1015, 1016, 1017, 1018, 1019, 1020, 1021, 1022, 1023], 'shape': [17, 128]}}, 'program_sha256': 'b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320', 'schema': 'weightcode.public-scan-patch.v1', 'scope': 'Public WeightCode published program output, not Hepta weights', 'source_commit': '297c24db4b63c09a78d3552ac5f90865eaf95c9a'}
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
out={'schema':'hepta.wsp.scan-gradient-shard.v1','source_commit':COMMIT,'complete':False}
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
        del model,opt,named,x,y,gm;torch.cuda.empty_cache()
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
