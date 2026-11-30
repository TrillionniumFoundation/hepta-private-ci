"""Verify the collected immutable Colab bundle and replay seed 17 CPU development scores."""
import argparse
import ast
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import zlib

import numpy as np
import torch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'independent'))
from model import Pair
from rank_reference import independent_scores

RESULT_SHA='b04ccc5b6c5f7db80d33e49a1c6abcde2541d12613a28b35d28de2423fb99da6'
SOURCE_SHA='ddf703822f18de0b4984d194b42b180020feb7af0b10f7c77622910540761c20'
VISUAL_SHA='59b204e042055d7d0946f01264ae0ed3df8c79849bc588c1ed22949060908333'
ANNOTATION_SHA='afe3b30e403dd7f228e2373023abbd60042a6e10ec6874d3652df034d289ebb9'
ARMS=('price','price_off','lif','transformer')
KEYS=('images','captions','owners')


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def bufsha(data):return hashlib.sha256(np.ascontiguousarray(data).tobytes()).hexdigest()
def read(path):return json.loads(path.read_text())


def extract_submission():
    path=HERE/'cloud_coco.py'
    assert path.stat().st_size==12698 and sha(path)==SOURCE_SHA
    first=ast.parse(path.read_text()).body[0]
    assert isinstance(first,ast.Assign) and first.targets[0].id=='DATA'
    members=json.loads(zlib.decompress(base64.b85decode(ast.literal_eval(first.value))))
    local={'inputs.py':ROOT/'inputs.py','model.py':ROOT/'model.py','binding.py':ROOT/'binding.py','fit.py':ROOT/'fit.py',
           'quotes.json':ROOT/'quotes.json','cloud_study.py':HERE/'study.py'}
    assert set(members)==set(local)|{'array_hashes.json'}
    for k,p in local.items():assert members[k].encode()==p.read_bytes(),k
    return members


def inputs(work,members,manifest):
    local_split=work/'train_dev.npz'
    td=np.load(local_split) if local_split.is_file() else None
    if td is not None:
        binding=read(work/'train_dev_binding.json')
        assert sha(local_split)==binding['train_dev_sha256']
    vs=work/'train_dev_visuals.npz'
    if not vs.is_file():vs=ROOT/'train_dev_visuals.npz'
    assert sha(vs)==VISUAL_SHA;vis=np.load(vs)
    assert set(vis.files)=={'images','image_ids'}
    if td is not None:
        assert np.array_equal(vis['images'],td['images']) and np.array_equal(vis['image_ids'],td['image_ids'])
    path=work/'captions.json'
    if path.is_file():raw=path.read_bytes()
    else:
        from inputs import annotations
        raw=annotations()
    assert hashlib.sha256(raw).hexdigest()==ANNOTATION_SHA
    full=json.loads(raw)
    ids=sorted((r['id'] for r in full['images']),key=lambda n:hashlib.sha256(('hcsn-coco-037661:'+str(n)).encode()).digest())[:2304]
    assert np.array_equal(ids,vis['image_ids'])
    index={n:i for i,n in enumerate(ids)}
    docs=sorted((index[r['image_id']],r['id'],re.findall(r"[a-z0-9]+(?:'[a-z]+)?",r['caption'].lower())[:24]) for r in full['annotations'] if r['image_id'] in index)
    freq=Counter(w for owner,_,words in docs if owner<2048 for w in words)
    vocab={w:i+2 for i,w in enumerate(sorted(freq,key=lambda w:(-freq[w],w))[:2048])}
    seq=np.zeros((len(docs),24),np.int16);own=np.zeros(len(docs),np.int64);caption_ids=[]
    for i,(owner,cid,words) in enumerate(docs):
        tokens=[vocab.get(w,1) for w in words] or [1]
        seq[i,:len(tokens)]=tokens;own[i]=owner;caption_ids.append(cid)
    if td is not None:assert np.array_equal(own,td['owners']) and np.array_equal(seq,td['captions']) and np.array_equal(caption_ids,td['caption_ids'])
    canonical={'images':vis['images'],'captions':seq,'owners':own}
    frozen=json.loads(members['array_hashes.json'])
    h={k:bufsha(a) for k,a in canonical.items()}
    assert h==frozen==manifest['hashes']
    assert set(np.unique(own))==set(range(2304)) and len(vocab)==2048
    schedule=np.empty((256,2,32),np.int64)
    rng=np.random.default_rng(17);per=[np.flatnonzero(own==i) for i in range(2048)]
    for i in range(256):
        ix=rng.choice(2048,32,replace=False);choice=[rng.choice(per[j]) for j in ix]
        schedule[i]=[ix,choice]
    assert schedule[:,0,:].max()<2048 and np.array_equal(own[schedule[:,1,:]],schedule[:,0,:])
    return canonical,dict(local_train_dev_npz_verified=td is not None,train_dev_sha256=sha(local_split) if td is not None else None,visual_source_sha256=sha(vs),annotation_member_sha256=hashlib.sha256(raw).hexdigest(),
                          array_sha256=h,shape_dtype={k:[list(a.shape),str(a.dtype)] for k,a in canonical.items()},ids_sha256=bufsha(vis['image_ids']),
                          caption_ids_sha256=bufsha(np.asarray(caption_ids,dtype=np.int64)),simulated_seed17_minibatch_ids_sha256=bufsha(schedule),
                          training_images=2048,development_images=256,training_captions=int((own<2048).sum()),
                          development_captions=int((own>=2048).sum()),annotation_images_read_before_filter=len(full['images']))


@torch.inference_mode()
def score(data,work,arm,sealed,bank):
    net=Pair(arm,2048,read(ROOT/'quotes.json')).eval()
    raw=work/f'{arm}-17'/'selected.pt'
    assert sealed['selected_sha256']==bank['selected'][f'{arm}-17']['raw_weights_sha256']
    tmp={**bank['weights'][f'{arm}-17'],**{k:bank['shared'][k] for k in dict(net.named_buffers())}}
    if raw.is_file():
        assert sha(raw)==sealed['selected_sha256']
        state=torch.load(raw,map_location='cpu',weights_only=True)
        assert set(state)==set(tmp) and all(torch.equal(state[k],tmp[k]) for k in state)
    net.load_state_dict(tmp)
    mask=data['owners']>=2048
    img=torch.from_numpy(data['images'][2048:]);cap=torch.from_numpy(data['captions'][mask].astype(np.int64))
    ia=torch.cat([net.img(x) for x in img.split(64)]).numpy();tx=torch.cat([net.txt(x) for x in cap.split(64)]).numpy()
    metrics,per=independent_scores(ia,tx,data['owners'][mask]-2048)
    moments=2*sum(1 for p in net.parameters() if p.requires_grad)
    return metrics,moments


def verify(work):
    res=HERE/'colab_result.json'
    assert sha(res)==RESULT_SHA;g=read(res)
    receipt=read(HERE/'receipt.json')
    assert receipt['collection_state']=='COLLECTED' and receipt['compute_succeeded']
    assert receipt['provider']=='colab' and receipt['request_key']=='hcsn-037661-coco-seed17-fixed-visuals'
    assert receipt['manifest']['result.json']=={'sha256':RESULT_SHA,'size':res.stat().st_size}
    assert receipt['run']['code_sha256']==SOURCE_SHA and receipt['run']['submit_attempts']==1
    assert receipt['provider_terminal_state']=='succeeded' and receipt['run']['cloud_execution_stopped']
    assert receipt['allocation']['accelerator']=='T4' and receipt['release']['phase']=='released'
    assert receipt['release']['confirmed']=='confirmed' and not receipt['output']['missing']
    assert receipt['archived_collection_pty']['completed'] and receipt['archived_collection_pty']['status']==0

    assert g['actual_device']=='Tesla T4' and g['capability']==[7,5] and g['cuda']=='13.0' and g['torch']=='2.14.1+cu130'
    m=extract_submission();canonical,identity=inputs(work,m,g)
    assert set(g['rows'])==set(ARMS)
    seal=read(ROOT/'training_seal.json');bank=torch.load(ROOT/'checkpoints.pt',weights_only=True,map_location='cpu')
    out={}
    for arm in ARMS:
        gpu=g['rows'][arm];cpu=seal[f'{arm}-17']
        local_seal=work/f'{arm}-17'/'seal.json'
        if local_seal.is_file():assert cpu==read(local_seal)
        assert gpu['seed']==cpu['seed']==17 and gpu['steps']==cpu['steps']==256 and gpu['batch']==cpu['batch']==32
        assert gpu['optimizer_seconds']==gpu['points'][-1]['optimizer_seconds'] and gpu['model_init_fit_dev_seconds']>=gpu['optimizer_seconds']
        assert [p['step'] for p in gpu['points']]==[p['step'] for p in cpu['curves']]==[64,128,256]
        both=[gpu['points'],cpu['curves']]
        for curve in both:
            assert np.all(np.diff([p['optimizer_seconds'] for p in curve])>0)
            for pt in curve:
                dev=pt['dev']
                for k,arr in dev.items():
                    v=np.asarray(arr);assert v.shape==(3,) and np.all(np.isfinite(v)) and np.all((v>=0)&(v<=1)) and np.all(np.diff(v)>=0)
                assert np.max(np.abs(np.array(dev['mean'])-(np.array(dev['image_to_text'])+dev['text_to_image'])/2.))<1e-12
        selected=[max(curve,key=lambda x:x['dev']['mean'][1]) for curve in both]
        assert gpu['selected']==selected[0]['step'] and cpu['selected']==selected[1]['step']
        ref,moments=score(canonical,work,arm,cpu,bank)
        assert gpu['cuda_adam_moment_tensors']==moments and gpu['peak_cuda_bytes']>0
        cpu_err=max(np.max(abs(ref[k]-selected[1]['dev'][k])) for k in ref)
        cuda_err=max(np.max(abs(ref[k]-selected[0]['dev'][k])) for k in ref)
        assert cpu_err<1e-12 and cuda_err<1e-12
        all_err=max(np.max(abs(np.asarray(a['dev'][k])-b['dev'][k])) for a,b in zip(*both) for k in a['dev'])
        err_loss=max(abs(a['mean_loss']-b['avg_train_loss']) for a,b in zip(*both))
        assert all_err<1e-12 and np.isfinite(err_loss)
        out[arm]=dict(cpu_weight_sha256=cpu['selected_sha256'],gpu_selected=gpu['selected'],cpu_selected=cpu['selected'],
                      gpu_dev_r5_curve=[p['dev']['mean'][1] for p in gpu['points']],
                      gpu_optimizer_s=gpu['optimizer_seconds'],cpu_optimizer_s=cpu['optimizer_seconds'],
                      gpu_pairs_per_optimizer_s=8192/gpu['optimizer_seconds'],cpu_pairs_per_optimizer_s=8192/cpu['optimizer_seconds'],
                      gpu_optimizer_throughput_over_cpu=cpu['optimizer_seconds']/gpu['optimizer_seconds'],
                      gpu_model_init_fit_dev_s=gpu['model_init_fit_dev_seconds'],cpu_fit_dev_s=cpu['fit_plus_development_seconds'],
                      cpu_cold_to_seal_s=cpu['cold_process_to_seal_seconds'],gpu_adam_tensors=moments,gpu_peak_allocated_bytes=gpu['peak_cuda_bytes'],
                      cpu_checkpoint_replay_error=float(cpu_err),gpu_report_vs_cpu_replay_error=float(cuda_err),
                      all_twelve_curve_metric_rows_gpu_cpu_error=float(all_err),max_abs_block_mean_loss_gpu_cpu=err_loss)
    result=dict(artifact_bytes=res.stat().st_size,artifact_sha256=sha(res),submitted_source_bytes=(HERE/'cloud_coco.py').stat().st_size,
                submitted_source_sha256=sha(HERE/'cloud_coco.py'),bundled_module_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in m.items()},
                dimensions_and_input_identity=identity,GPU={k:g[k] for k in ('actual_device','capability','torch','cuda')},comparison=out,
                local_cpu_training_seal_sha256=sha(ROOT/'training_seal.json'),local_checkpoint_bank_sha256=sha(ROOT/'checkpoints.pt'),
                gpu_weights_or_dev_embeddings_returned=False,gpu_test_scores_returned=False)
    (HERE/'verification.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('verified',g['actual_device'],{k:round(v['gpu_pairs_per_optimizer_s'],2) for k,v in out.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--working',type=Path,default=ROOT/'working');a=p.parse_args()
    torch.set_num_threads(1);verify(a.working)
