"""Independent full archived-input forward, edited forward and rollback audit.

All input text, tokens, activations and per-row outputs remain in output_dir.
The printed result contains aggregate errors and provenance only.
"""
import os,sys,json,hashlib,io,time,resource,subprocess,shutil
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='2',
    HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',USE_TF='0',TOKENIZERS_PARALLELISM='false')
os.umask(0o077)
SHA=lambda b:hashlib.sha256(b).hexdigest()
PACK=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def available():return int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])*1024
def file_sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def pin(p,h):
    b=p.read_bytes();assert SHA(b)==h,p.name;return b

def main():
    cfg=json.load(sys.stdin);begin=time.monotonic();minimum_available=available();assert minimum_available>=4*1024**3
    source=Path(cfg['selection']);selection_raw=(source/'selection.json').read_bytes();selection=json.loads(selection_raw)
    assert SHA(selection_raw)==cfg['selection_sha']
    protocol=json.loads(Path(cfg['protocol']).read_bytes());assert file_sha(Path(cfg['protocol']))==selection['protocol_sha']
    release=Path(cfg['release']);expected={'dataset.py':'bdc75bbfbe2b6d6ff674d36b86ddc5502f263cb5cca7ba3f01fb9cb878fea22b',
        'model.py':'64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d',
        'resident_model.py':'5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb'}
    for name,h in expected.items():assert file_sha(release/'laya_cell'/name)==h
    sys.path.insert(0,str(release))
    import numpy as np
    import torch
    import transformers,laya.common as common
    from safetensors.torch import load
    from laya_cell.dataset import encode_rows,question
    from laya_cell.model import load_verified_laya
    from laya_cell.resident_model import ResidentDecisionCell
    torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.set_grad_enabled(False)
    assert file_sha(Path(common.__file__))=='09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f'
    base=Path(cfg['base']);original_file=Path(cfg['adapter']);edited_file=Path(cfg['candidate'])
    assert file_sha(base)==selection['base_sha']
    original_bytes=pin(original_file,selection['adapter_sha']);edited_bytes=pin(edited_file,selection['candidate_sha'])
    assert len(original_bytes)==len(edited_bytes)==9988
    assert original_bytes[:6912]==edited_bytes[:6912]and original_bytes[9984:]==edited_bytes[9984:]
    original=load(original_bytes);edited=load(edited_bytes)
    original_words=np.frombuffer(original_bytes[6912:9984],'<u4');edited_words=np.frombuffer(edited_bytes[6912:9984],'<u4')
    changed_words=int(np.count_nonzero(original_words!=edited_words));assert changed_words>0
    reference=np.load(io.BytesIO(pin(source/'reference.npz',selection['reference_sha'])),allow_pickle=False)
    assert np.array_equal(reference['ix'],np.array([r['slot']for r in selection['rows']]))
    out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=False,mode=0o700)
    binary_raw=Path(cfg['native_binary']).read_bytes();binary=out/'native_forward';binary.write_bytes(binary_raw);binary.chmod(0o500)
    (out/'original.safetensors').write_bytes(original_bytes);(out/'candidate.safetensors').write_bytes(edited_bytes)
    manifest=json.loads((base.parent/'base-manifest.json').read_bytes())
    model,tokenizer,base_id=load_verified_laya(base.parent,manifest,enforce_gpu=False)
    cell=ResidentDecisionCell(model,base_id);cell.restore_parent(original);cell.eval();cell.assert_frozen()
    assert set(cell.trainable_state())==set(original)==set(edited)
    load_seconds=time.monotonic()-begin
    print('LOADED',round(load_seconds,3),'seconds',flush=True)
    assert available()>=2*1024**3
    current={};hooks=[]
    def record(name,extract=lambda x:x):
        def hook(module,args,value):current[name]=extract(value).detach().cpu().clone().numpy()
        return hook
    hooks.append(model.encoder.register_forward_hook(record('encoder',lambda x:x.last_hidden_state)))
    # Hooks on both extra decision layers match R16's explicit fastpath guard.
    for i,layer in enumerate(model.head.layers):hooks.append(layer.register_forward_hook(record(f'head{i}')))
    def before_norm(module,args):current['pre_norm']=args[0].detach().cpu().clone().numpy()
    hooks.append(model.scorer[0].register_forward_pre_hook(before_norm))
    for i,name in enumerate(['Z','linear1','H']):hooks.append(model.scorer[i].register_forward_hook(record(name)))
    def forward(batch):
        nonlocal current
        current={}
        with torch.inference_mode():price,act=cell(**batch)
        result={k:v for k,v in current.items()}
        result['price']=price.detach().cpu().numpy().copy();result['act']=act.detach().cpu().numpy().copy()
        assert all(np.isfinite(v).all()for v in result.values())
        return result
    def maximum(a,b):
        assert a.shape==b.shape
        return float(np.max(np.abs(a.astype(np.float64)-b.astype(np.float64))))
    cache_errors={k:0. for k in ['Z','S','H','price','act']};cache_exact={k:0 for k in cache_errors}
    invariant_errors={k:0. for k in ['encoder','head0','head1','pre_norm','Z','linear1','H']}
    private=[];Z=[];baseline=[];candidate=[];lengths=[];token_matches=0;rollback_count=0;forward_seconds=[]
    batches=[]
    for i,row in enumerate(selection['rows']):
        minimum_available=min(minimum_available,available());assert minimum_available>=2*1024**3
        batch=encode_rows(tokenizer,[{'state':row['state'],'question':question(300)}])
        token_digest=SHA(PACK({k:v.tolist()for k,v in batch.items()}));assert token_digest==row['token_batch_sha'];token_matches+=1
        lengths.append(int(batch['input_ids'].shape[1]));batches.append(batch)
        cell.restore_trainable(original);t=time.monotonic();base_result=forward(batch);forward_seconds.append(time.monotonic()-t)
        old={'Z':reference['Z'][i][None],'S':reference['S'][i][None],'H':reference['H'][i][None],
             'price':reference['output'][i,:7][None],'act':reference['output'][i,7:][None]}
        value={'Z':base_result['Z'],'S':base_result['linear1'][...,:4],'H':base_result['H'],
               'price':base_result['price'],'act':base_result['act']}
        error={}
        for name in cache_errors:
            error[name]=maximum(value[name],old[name]);cache_errors[name]=max(cache_errors[name],error[name])
            cache_exact[name]+=int(np.array_equal(value[name],old[name]))
        cell.restore_trainable(edited);t=time.monotonic();edit_result=forward(batch);forward_seconds.append(time.monotonic()-t)
        invariance={}
        for name in invariant_errors:
            invariance[name]=maximum(base_result[name],edit_result[name]);invariant_errors[name]=max(invariant_errors[name],invariance[name])
        cell.restore_trainable(original)
        assert all(torch.equal(value,original[name])for name,value in cell.trainable_state().items());rollback_count+=1
        with torch.inference_mode():restored=model.scorer(torch.from_numpy(base_result['pre_norm']))
        assert np.array_equal(restored.squeeze(-1).numpy(),base_result['price'])
        Z.append(base_result['Z'][0]);baseline.append(np.r_[base_result['price'][0],base_result['act'][0]])
        candidate.append(np.r_[edit_result['price'][0],edit_result['act'][0]])
        np.savez(out/f'row_{i:02}.npz',**{f'baseline_{k}':v for k,v in base_result.items()},
                 **{f'candidate_{k}':v for k,v in edit_result.items()},**{f'token_{k}':v.numpy()for k,v in batch.items()})
        private.append(dict(slot=row['slot'],phase=row['phase'],date=row['date'],cache_errors=error,
            upstream_invariance=invariance,token_sha=token_digest))
        if (i+1)%8==0:print('FORWARDED',i+1,'of',len(selection['rows']),round(time.monotonic()-begin,3),flush=True)
        del base_result,edit_result,current
        current={}
    baseline=np.array(baseline,dtype='<f4');candidate=np.array(candidate,dtype='<f4');Z=np.array(Z,dtype='<f4')
    payload=Z.tobytes();input_file=out/'fresh_z.f32';input_file.write_bytes(payload)
    native_reports={};native_raw={}
    for name,adapter_path,adapter_hash,expected_logits in [
        ('baseline',out/'original.safetensors',selection['adapter_sha'],baseline[:,:7]),
        ('candidate',out/'candidate.safetensors',selection['candidate_sha'],candidate[:,:7])]:
        request=dict(base=str(base),base_sha256=selection['base_sha'],adapter=str(adapter_path),adapter_sha256=adapter_hash,
            input=str(input_file),input_sha256=SHA(payload))
        call=subprocess.run([str(binary)],input=json.dumps(request).encode(),capture_output=True,check=True,timeout=120)
        response=json.loads(call.stdout);logits=np.asarray(response['logits'],dtype=np.float64)
        assert logits.shape==expected_logits.shape==(32,7)
        native_raw[name]=response;(out/f'native_{name}.json').write_bytes(call.stdout)
        native_reports[name]=dict(max_abs=maximum(logits,expected_logits),mean_abs=float(np.mean(abs(logits-expected_logits))),
            argmax_disagreements=int(np.count_nonzero(logits.argmax(-1)!=expected_logits.argmax(-1))))
        assert native_reports[name]['max_abs']<=1.e-4
    full_rollback_errors=[]
    cell.restore_trainable(original)
    for i in [0,31]:
        replay=forward(batches[i]);v=np.r_[replay['price'][0],replay['act'][0]]
        full_rollback_errors.append(maximum(v,baseline[i]));assert np.array_equal(v,baseline[i])
    cell.assert_frozen()
    assert file_sha(base)==selection['base_sha']and file_sha(original_file)==selection['adapter_sha']and file_sha(edited_file)==selection['candidate_sha']
    assert file_sha(binary)==SHA(binary_raw)
    for h in hooks:h.remove()
    (out/'row_diagnostics.json').write_bytes(PACK(private))
    np.savez(out/'outputs.npz',ix=reference['ix'],baseline=baseline,candidate=candidate)
    result=dict(schema='hepta.wsp.raw-chain-parity.v1',source_npz_sha256=selection['source_sha'],selection_sha256=SHA(selection_raw),
        protocol_sha256=selection['protocol_sha'],coverage=selection['coverage'],rows=32,
        base_sha256=selection['base_sha'],base_id=base_id,adapter_sha256=selection['adapter_sha'],candidate_sha256=selection['candidate_sha'],
        candidate_changed_f32_words=changed_words,candidate_role='predeclared maximum-radius direct edit, parity only',
        source_bindings=dict(release_modules=expected,laya_common_sha256=file_sha(Path(common.__file__)),
            tokenizer_sha256=file_sha(base.parent/'tokenizer/tokenizer.json'),tokenizer_config_sha256=file_sha(base.parent/'tokenizer/tokenizer_config.json'),
            encoder_config_sha256=file_sha(base.parent/'encoder/config.json'),native_binary_sha256=SHA(binary_raw)),
        token_digest_matches=token_matches,sequence_length_min=min(lengths),sequence_length_max=max(lengths),
        cache_layer_max_abs=cache_errors,cache_layer_exact_rows=cache_exact,edited_upstream_max_abs=invariant_errors,
        native_scorer=native_reports,native_frontend_implemented=False,fresh_z_sha256=SHA(payload),
        source_files_unchanged=True,frozen_tensors_unchanged=True,in_memory_rollbacks=rollback_count,
        full_rollback_forward_max_abs=max(full_rollback_errors),
        candidate_changed_price_rows=int(np.count_nonzero(np.any(baseline[:,:7]!=candidate[:,:7],axis=1))),
        candidate_price_max_abs_change=maximum(baseline[:,:7],candidate[:,:7]),
        compute=dict(device='cpu',threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),
            torch=torch.__version__,transformers=transformers.__version__,load_seconds=load_seconds,
            forward_seconds=float(sum(forward_seconds)),total_seconds=time.monotonic()-begin,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,minimum_host_available_bytes=minimum_available),
        interpretation='fresh end-to-end PyTorch and native scorer parity, not a native encoder implementation or evidence of economic improvement')
    assert max(cache_errors.values())<=1.e-5
    assert max(invariant_errors.values())==0
    (out/'result.json').write_bytes(PACK(result));print('RESULT',json.dumps(result,separators=(',',':')),flush=True)

if __name__=='__main__':main()
