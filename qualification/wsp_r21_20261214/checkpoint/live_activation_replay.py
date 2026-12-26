"""Pinned old training-cache replay; no fresh evaluation or production writes.

Executed with the observed resident Python in an isolated output directory.
Exports four old training rows with the minimal head weights needed to replay
current scorer changes, excluding labels and row identifiers.
"""
from __future__ import annotations
import ast, hashlib, io, json, os, sys, time
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2',
                  CUDA_VISIBLE_DEVICES='', HIP_VISIBLE_DEVICES='', ROCR_VISIBLE_DEVICES='',
                  HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', USE_TF='0')
os.umask(0o077)
SHA = lambda b: hashlib.sha256(b).hexdigest()
PINS = {
 'upstream_common': '09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f',
 'features': '72aed869035adf187ae3e600908c6e413fd55e76f895691bcea735b2fa65e117',
 'scorer_state': 'f91d2098bfe95a2edd4f0b03bee8bb0dd5ca09ad4451f393cbea4b7930fea58d',
 'source': '94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0',
 'parent': '52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73',
 'model_source': '64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d',
 'base': '9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204',
}

def main(cfg):
    started=time.monotonic()
    import numpy as np
    import torch
    from torch import nn
    from torch.nn import functional as F
    from safetensors.torch import load as safe_load
    torch.set_num_threads(2); torch.set_num_interop_threads(1); torch.set_grad_enabled(False)
    original={}; sources={}
    for name in ('features','scorer_state','source','parent','model_source','upstream_common'):
        path=Path(cfg[name]); before=path.stat(); raw=path.read_bytes(); after=path.stat()
        assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
        assert SHA(raw)==PINS[name],name
        sources[name]=raw;original[name]=(path,after)
    parent=safe_load(sources['parent']);source=safe_load(sources['source']);head=safe_load(sources['scorer_state'])
    base_path=Path(cfg['base']);before=base_path.stat()
    with base_path.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==PINS['base']
        f.seek(0); n=int.from_bytes(f.read(8),'little'); header=json.loads(f.read(n))
        for key in ('scorer.0.weight','scorer.0.bias','scorer.1.weight','scorer.1.bias','scorer.3.weight','scorer.3.bias'):
            meta=header[key];lo,hi=meta['data_offsets'];f.seek(8+n+lo)
            val=np.frombuffer(f.read(hi-lo),dtype={'F16':'<f2','F32':'<f4'}[meta['dtype']]).astype('float32').reshape(meta['shape'])
            headkey=key.removeprefix('scorer.')
            if not key.startswith('scorer.0.'):
                headkey=headkey.replace('.weight','.base.weight').replace('.bias','.base.bias')
            assert np.array_equal(val,head[headkey].numpy()),key
    after=base_path.stat();assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
    for name in ('1.A','1.B','3.A','3.B'):
        assert torch.equal(head[name],parent['model.scorer.'+name])
    # row_index is persistent=False in the pinned class; validate the constructed buffers below.
    tree=ast.parse(sources['model_source'])
    cls=next(node for node in tree.body if isinstance(node,ast.ClassDef) and node.name=='RowLoRALinear')
    ns={'__name__':'pinned_actual_row_lora','torch':torch,'nn':nn,'F':F,'ContractError':RuntimeError}
    exec(compile(ast.Module(body=[cls],type_ignores=[]),'pinned_actual_RowLoRALinear','exec'),ns)
    upstream_tree=ast.parse(sources['upstream_common'])
    scorer_assignment=next(node for node in ast.walk(upstream_tree) if isinstance(node,ast.Assign) and any(isinstance(t,ast.Attribute) and t.attr=='scorer' for t in node.targets))
    scorer=eval(compile(ast.Expression(body=scorer_assignment.value),'pinned_laya_scorer','eval'),{'nn':nn,'d':768})
    assert len(scorer)==4 and isinstance(scorer[0],nn.LayerNorm) and scorer[0].eps==1e-5
    norm,first,gelu,last=scorer
    norm.weight.copy_(head['0.weight']);norm.bias.copy_(head['0.bias']);norm.requires_grad_(False).eval()
    Row=ns['RowLoRALinear']
    for layer,key in ((first,'1'),(last,'3')):
        layer.weight.copy_(head[key+'.base.weight']);layer.bias.copy_(head[key+'.base.bias'])
    first=Row(first,[0,1,2,3],2,20261007);last=Row(last,[0],1,20261008)
    assert first.row_index.tolist()==[0,1,2,3] and last.row_index.tolist()==[0]
    first.requires_grad_(False).eval();last.requires_grad_(False).eval()
    with np.load(io.BytesIO(sources['features']),allow_pickle=False) as archive:
        x=archive['features'].copy();known_parent=archive['parent_probs'].copy();known_source=archive['latest_probs'].copy();known_hidden=archive['parent_final_hidden'].copy()
    assert x.shape==(32,7,768) and x.dtype==np.float32
    post_ln=np.asarray([norm(torch.from_numpy(row[None]))[0].numpy().copy() for row in x])
    def forward(state):
        for layer,key in ((first,'1'),(last,'3')):
            layer.A.copy_(state['model.scorer.'+key+'.A']);layer.B.copy_(state['model.scorer.'+key+'.B'])
        pre=[];hidden=[];logits=[];prob=[]
        with torch.inference_mode():
            for row in x:
                p=first(norm(torch.from_numpy(row[None])));h=gelu(p);l=last(h)[0,:,0]
                pre.append(p[0].numpy().copy());hidden.append(h[0].numpy().copy());logits.append(l.numpy().copy());prob.append(l.softmax(-1).numpy().copy())
        return tuple(np.asarray(v) for v in (pre,hidden,logits,prob))
    pp,ph,pl,pq=forward(parent);sp,sh,sl,sq=forward(source)
    def diff(logits,prob):
        d=logits.astype(float)-sl.astype(float);cent=d-d.mean(-1,keepdims=True)
        return {'raw_logit_max_abs':float(abs(d).max()),'centered_logit_max_abs':float(abs(cent).max()),
                'probability_max_abs':float(abs(prob.astype(float)-sq.astype(float)).max()),
                'argmax_changes_vs_source':int((logits.argmax(1)!=sl.argmax(1)).sum())}
    interventions={}
    for key in ('1.A','1.B','3.A','3.B'):
        state=dict(source);state['model.scorer.'+key]=parent['model.scorer.'+key]
        _,_,l,q=forward(state);interventions[key]=diff(l,q)
    rp,rh,rl,rq=forward(source)
    rollback=all(np.array_equal(a,b) for a,b in zip((sp,sh,sl,sq),(rp,rh,rl,rq)))
    cache_parity=(np.array_equal(ph,known_hidden) and np.array_equal(pq,known_parent) and np.array_equal(sq,known_source))
    assert cache_parity, 'ACTUAL_FULL_SCORER_CACHE_PARITY_FAILED'
    out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=False,mode=0o700)
    snapshot=out/'training_snapshot_4.npz'
    np.savez_compressed(snapshot,post_ln_z=post_ln[:4],parent_hidden=ph[:4],source_hidden_first4=sh[:4,:,:4],
       base_first4_weight=head['1.base.weight'][:4].numpy(),base_first4_bias=head['1.base.bias'][:4].numpy(),
       base_output_weight=head['3.base.weight'].numpy(),base_output_bias=head['3.base.bias'].numpy(),
       parent_logits=pl[:4],source_logits=sl[:4],parent_probs=pq[:4],source_probs=sq[:4])
    unchanged=True
    for name,(path,oldstat) in original.items():
        newstat=path.stat();unchanged &= (oldstat.st_ino,oldstat.st_size,oldstat.st_mtime_ns)==(newstat.st_ino,newstat.st_size,newstat.st_mtime_ns)
        unchanged &= SHA(path.read_bytes())==PINS[name]
    result={'schema':'hepta.wsp.live-training-activation-audit.v1','observed_epoch':time.time(),
       'pins':PINS,'rows':32,'scope':'ORIGINAL_ALREADY_USED_TRAINING_ROWS_NO_HELDOUT_OR_ECONOMIC_CLAIM',
       'cache_hook_boundary':'features pre-LayerNorm; snapshot post_ln_z after pinned LayerNorm',
       'layernorm_eps':norm.eps,'layernorm_included':True,'exact_old_cache_parity':cache_parity,
       'actual_pinned_class':True,'head_base_tensors_match_live_base_exact':True,
       'saved_parent_factors_match_actual_parent_exact':True,'labels_read':False,'encoder_rerun':False,
       'source_probability_max_abs_vs_old_cache':float(abs(sq-known_source).max()),
       'parent_probability_max_abs_vs_old_cache':float(abs(pq-known_parent).max()),
       'parent_hidden_max_abs_vs_old_cache':float(abs(ph-known_hidden).max()),
       'source_vs_parent':diff(pl,pq),'source_vs_parent_unchanged_764_hidden_channels_exact':bool(np.array_equal(ph[:,:,4:],sh[:,:,4:])),
       'parent_factor_restore_interventions':interventions,'in_memory_source_rollback_exact':rollback,
       'source_files_unchanged':bool(unchanged),'snapshot_rows':4,'snapshot_includes_labels':False,
       'snapshot_bytes':snapshot.stat().st_size,'snapshot_sha256':SHA(snapshot.read_bytes()),
       'seconds':time.monotonic()-started,'torch_version':torch.__version__,'numpy_version':np.__version__,
       'device':'cpu','threads':2,'gradients':False,'production_writes':0,'broker_calls':0}
    assert rollback and unchanged
    (out/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,sort_keys=True,allow_nan=False))

if __name__=='__main__':
    main(json.loads(sys.argv[1]))
