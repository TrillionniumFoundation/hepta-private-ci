"""Replay the sealed native heads after fitting, including two untouched 512-image galleries."""
import json
from pathlib import Path
import sys
import numpy as np
import torch
from edit import HERE, SEEDS, POSITIONS, digest


@torch.inference_mode()
def evaluate(root, include_weak=False, include_ray=False):
    sys.path.insert(0,str(root/"independent/alphaedit"))
    from study import load_inputs, normalize, target_metrics, verify
    from fit import scores
    torch.set_num_threads(1)
    seal=json.loads((HERE/'fit_seal.json').read_text())
    assert digest(HERE/'heads.npz')==seal['heads_sha256']
    assert digest(HERE/'edit.py')==seal['code_sha256']
    assert digest(HERE/'PROTOCOL.md')==seal['protocol_sha256']
    if include_ray:
        assert include_weak
        rayseal=json.loads((HERE/'ray_seal.json').read_text())
        for fn,k in [('rays.py','source_sha256'),('RAY_PROTOCOL.md','protocol_sha256'),('ray_heads.npz','heads_sha256')]:assert digest(HERE/fn)==rayseal[k]
        ray=np.load(HERE/'ray_heads.npz')
    heldpaths={'original512':(root/'working/cohort.npz',2304),'additional512':(root/'working/external_512.npz',0)}
    ext=json.loads((root/'direct/external_source.json').read_text())
    assert digest(heldpaths['additional512'][0])==ext['prepared_sha']
    heads=np.load(HERE/'heads.npz')
    if include_weak:
        additional=json.loads((HERE/'weak_seal.json').read_text())
        assert digest(HERE/'weak_heads.npz')==additional['heads_sha256']
        assert digest(HERE/'RETENTION_PROTOCOL.md')==additional['protocol_sha256']
        assert digest(HERE/'protect.py')==additional['source_sha256']
        assert digest(HERE/'fit_seal.json')==additional['primary_sha256']
        weak=np.load(HERE/'weak_heads.npz')
    prior=np.load(root/'independent/alphaedit/locality-heads.npz')
    claimed=json.loads((root/'independent/alphaedit/locality.json').read_text())
    assert digest(root/'independent/alphaedit/locality-heads.npz')==claimed['heads_sha256']
    out={}
    for seed in SEEDS:
        ctx=load_inputs(seed,False)
        model=ctx['model'];layer=model.img.readout;w0=ctx['state']['img.readout.weight'].clone()
        assert digest(heldpaths['original512'][0])==ctx['seal']['binding']['cohort_sha256']
        oldtrain=layer(ctx['keys'][:2048]).double().clone()
        original_dev=ctx['base_raw'].double().clone()
        target=ctx['base_raw'][POSITIONS].norm(dim=1,keepdim=True)*ctx['text'][ctx['targets']]
        edited_keys=ctx['keys'][2048+POSITIONS]
        assert ctx['cap_ids'][ctx['targets']].tolist()==seal['target_caption_ids']
        assert ctx['ids'][POSITIONS].tolist()==seal['target_image_ids']
        held={}
        all_ids=set(np.load(root/'working/train_dev.npz')['image_ids'])
        for name,(file,lo) in heldpaths.items():
            with np.load(file) as data:
                mask=data['owners']>=lo
                owners=data['owners'][mask]-lo
                img=torch.from_numpy(data['images'][lo:].copy())
                mids=set(map(int,data['image_ids'][lo:]))
                assert len(mids)==512 and not all_ids&mids
                all_ids|=mids
                caps=torch.as_tensor(data['captions'][mask].astype(np.int64))
                txt=torch.cat([model.txt(chunk) for chunk in caps.split(64)]).numpy()
                base=torch.cat([model.img(chunk) for chunk in img.split(64)]).numpy()@txt.T
            held[name]=(img,txt,owners,base)
        seeds={}
        methods=['base','equal','rank']+(['weak'] if include_weak else [])+(['ray'] if include_ray else [])
        for method in methods:
            weight=w0 if method=='base' else torch.from_numpy((ray if method=='ray' else weak if method=='weak' else heads)[f's{seed}_{method}'])
            layer.weight.copy_(weight)
            r=layer(edited_keys)
            metrics=verify(ctx,0,target,r)
            raw=r.numpy()@ctx['text'].numpy().T
            top=raw[np.arange(8),ctx['targets']].copy()
            raw[np.arange(8),ctx['targets']]=-np.inf
            gap=top-raw.max(axis=1)
            train_drift=float(((layer(ctx['keys'][:2048]).double()-oldtrain)**2).sum(axis=1).mean())
            metrics.update(raw_score_gaps=gap.tolist(),min_cosine_gap=float((gap/r.norm(dim=1).numpy()).min()),
                           exact_write=target_metrics(r,target),train_raw_mse=train_drift)
            extra={}
            for name,(img,txt,owners,base) in held.items():
                vec=torch.cat([model.img(chunk) for chunk in img.split(64)]).numpy()
                sim=vec@txt.T
                rec=scores(vec,txt,owners)
                extra[name]=dict(images=len(img),captions=len(txt),
                                 changed_top_image_to_caption=int(np.sum(sim.argmax(1)!=base.argmax(1))),
                                 changed_top_caption_to_image=int(np.sum(sim.argmax(0)!=base.argmax(0))),
                                 i2t=rec['image_to_text'],t2i=rec['text_to_image'],
                                 bidirectional=rec['mean'].tolist())
            metrics['additional_galleries']=extra
            if method=='equal':
                metrics['old_equality_head_max_abs']=float(np.max(np.abs(weight.numpy()-prior[f's{seed}_k0'])))
                expected=claimed['rows'][str(seed)]['0']['distributional']
                metrics['prior_source_equality_training_mse']=expected['training_mse_raw']
                assert metrics['exact_write']['writes']==8
            if method in ('rank','weak','ray'):
                assert metrics['target_recall'][0]==1 and min(gap)>0
                info=seal['seeds'][str(seed)]
                ratio=gap/np.array(info['raw_margins'])
                metrics['min_realized_vs_requested_margin_ratio']=float(ratio.min())
                assert ratio.min()>.995
            seeds[method]=metrics
        out[seed]=seeds
        print(seed,[(m,seeds[m]['unedited_changed_top1'],seeds[m]['train_raw_mse']) for m in seeds],flush=True)
    (HERE/'results.json').write_text(json.dumps(dict(
        fit_seal_sha256=digest(HERE/'fit_seal.json'),eval_sha256=digest(Path(__file__)),
        evidence_sha256={k:digest(v[0]) for k,v in heldpaths.items()},seeds=out),
        indent=2,allow_nan=False)+'\n')


if __name__=='__main__':evaluate(Path(sys.argv[1]).resolve(),include_weak='--weak' in sys.argv[2:],include_ray='--ray' in sys.argv[2:])
