"""Actual pinned PyTorch price-scorer classes versus native for one frozen C winner."""
import ast,base64,hashlib,io,json,os,resource,subprocess,sys,time,zlib
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',
                  CUDA_VISIBLE_DEVICES='',HIP_VISIBLE_DEVICES='')
os.umask(0o077)
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from safetensors.torch import load as safe_load
SHA=lambda b:hashlib.sha256(b).hexdigest()
BASE='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
ORIGINAL='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
CANDIDATE='f586be7740388b7a4f793a7d2ec030ec9afbadc7bbee3c996961fa7704651cd7'
MODEL_SOURCE='64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d'
BINARY='fe3d71645e9b57f53abdc4fa421d3c1bb3d3ae2c4f2fcfb148e8c58e3b3dc672'
SELECTION='f39494807bd4216cb5986de926b3f8d6821c65c0872d77d6dbadb88edce115f2'
Z_SHA='bfbdbcbf64734e30e2af66bf4443e139b8c8576db5fb98b88631a513d80774e9'
KEYS={'A1':'model.scorer.1.A','B1':'model.scorer.1.B','A3':'model.scorer.3.A','B3':'model.scorer.3.B'}
def pin(path,sha):
    raw=Path(path).read_bytes();assert SHA(raw)==sha;return raw
def load_base(path):
    with Path(path).open('rb')as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==BASE
        f.seek(0);n=int.from_bytes(f.read(8),'little');meta=json.loads(f.read(n));out={}
        for key,shape in [('scorer.1.weight',(768,768)),('scorer.1.bias',(768,)),('scorer.3.weight',(1,768)),('scorer.3.bias',(1,))]:
            q=meta[key];assert tuple(q['shape'])==shape;lo,hi=q['data_offsets'];f.seek(8+n+lo)
            out[key]=torch.from_numpy(np.frombuffer(f.read(hi-lo),dtype={'F16':'<f2','F32':'<f4'}[q['dtype']]).astype('float32').reshape(shape).copy())
        return out
def probs(z):
    q=z.astype(float)-z.max(axis=-1,keepdims=True);q=np.exp(q);return q/q.sum(-1,keepdims=True)
def difference(actual,reference):
    a=actual.astype(float);b=reference.astype(float);d=a-b;centered=d-d.mean(1,keepdims=True)
    epsilon=np.max(abs(centered),axis=1);ordered=np.sort(b,axis=1);margin=ordered[:,-1]-ordered[:,-2]
    pa,pb=probs(a),probs(b)
    return dict(raw_max_abs=float(np.max(abs(d))),raw_mean_abs=float(np.mean(abs(d))),
        centered_max_abs=float(np.max(abs(centered))),centered_mean_abs=float(np.mean(abs(centered))),
        common_shift_max_abs=float(np.max(abs(d.mean(1)))),probability_max_abs=float(np.max(abs(pa-pb))),
        probability_l1_max=float(np.max(np.sum(abs(pa-pb),axis=1))),
        argmax_disagreements=int((a.argmax(1)!=b.argmax(1)).sum()),
        rows_with_margin_greater_than_2_centered_error=int((margin>2*epsilon).sum()),
        minimum_reference_top2_margin=float(margin.min()))
def main():
    started=time.monotonic();cfg=json.load(sys.stdin)
    available=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])*1024
    assert available>=3*1024**3,'HOST_MEMORY_GATE'
    torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.set_grad_enabled(False)
    out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=False,mode=0o700)
    original_bytes=pin(cfg['adapter'],ORIGINAL);candidate_bytes=pin(cfg['candidate'],CANDIDATE)
    old_state=safe_load(original_bytes);new_state=safe_load(candidate_bytes)
    assert set(old_state)==set(new_state)
    n=int.from_bytes(original_bytes[:8],'little');header_end=8+n
    assert original_bytes[:header_end]==candidate_bytes[:header_end]
    meta=json.loads(original_bytes[8:header_end]);allowed=np.zeros(len(original_bytes),dtype=bool)
    for key in KEYS.values():
        lo,hi=meta[key]['data_offsets'];allowed[header_end+lo:header_end+hi]=True
    assert np.array_equal(np.frombuffer(original_bytes,'u1')[~allowed],np.frombuffer(candidate_bytes,'u1')[~allowed])
    assert all(torch.equal(old_state[k],new_state[k])for k in old_state if k not in KEYS.values())
    changed={k:int((old_state[v]!=new_state[v]).sum())for k,v in KEYS.items()}
    assert sum(changed.values())==2221 and sum(old_state[v].numel()for v in KEYS.values())==2313
    model_raw=pin(cfg['model_source'],MODEL_SOURCE);tree=ast.parse(model_raw)
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef)and n.name=='RowLoRALinear')
    # Execute the pinned class unchanged, without loading the encoder or training worker.
    namespace=dict(__name__='pinned_row_lora',torch=torch,nn=nn,F=F,ContractError=RuntimeError)
    exec(compile(ast.Module(body=[cls],type_ignores=[]),'pinned_model_RowLoRALinear','exec'),namespace)
    Row=namespace['RowLoRALinear'];base=load_base(cfg['base'])
    first=nn.Linear(768,768,dtype=torch.float32);last=nn.Linear(768,1,dtype=torch.float32)
    with torch.no_grad():
        for layer,prefix in [(first,'scorer.1'),(last,'scorer.3')]:
            layer.weight.copy_(base[prefix+'.weight']);layer.bias.copy_(base[prefix+'.bias'])
    first=Row(first,[0,1,2,3],2,20261007);last=Row(last,[0],1,20261008)
    first.requires_grad_(False).eval();last.requires_grad_(False).eval()
    def install(state):
        with torch.no_grad():
            for layer,name in [(first,'scorer.1'),(last,'scorer.3')]:
                layer.A.copy_(state['model.'+name+'.A']);layer.B.copy_(state['model.'+name+'.B'])
    chain=Path(cfg['chain']);selection=json.loads(pin(chain/'selection/selection.json',SELECTION))
    raw_z=pin(chain/'result/fresh_z.f32',Z_SHA);z=np.frombuffer(raw_z,dtype='<f4').reshape(32,7,768).copy()
    saved_h=[];saved_pre=[];saved_logits=[]
    for i in range(32):
        with np.load(chain/'result'/f'row_{i:02}.npz',allow_pickle=False)as row:
            saved_h.append(row['baseline_H'][0].copy());saved_pre.append(row['baseline_linear1'][0].copy())
            saved_logits.append(row['baseline_price'][0].copy())
    saved_h=np.asarray(saved_h);saved_pre=np.asarray(saved_pre);saved_logits=np.asarray(saved_logits)
    def forward(state):
        install(state);pre=[];hidden=[];logits=[]
        with torch.inference_mode():
            for row in z:
                p=first(torch.from_numpy(row[None]));h=F.gelu(p,approximate='none');v=last(h)
                pre.append(p[0].numpy().copy());hidden.append(h[0].numpy().copy());logits.append(v[0,:,0].numpy().copy())
        return np.asarray(pre),np.asarray(hidden),np.asarray(logits)
    p0,h0,l0=forward(old_state)
    assert np.array_equal(p0,saved_pre)and np.array_equal(h0,saved_h)and np.array_equal(l0,saved_logits)
    p1,h1,l1=forward(new_state)
    assert np.array_equal(p0[:,:,4:],p1[:,:,4:])and np.array_equal(h0[:,:,4:],h1[:,:,4:])
    result=dict(schema='hepta.wsp.full-price-lora-physical.v1',candidate_sha256=CANDIDATE,
        source_adapter_sha256=ORIGINAL,base_sha256=BASE,model_source_sha256=MODEL_SOURCE,
        selection_sha256=SELECTION,fresh_z_sha256=Z_SHA,native_binary_sha256=BINARY,
        rows=32,coverage=selection['coverage'],candidate_choice='Previously frozen C winner lr0.01_reg0_s1000',
        new_F_selection=False,actual_pinned_PyTorch_class=True,encoder_rerun=False,ACT_output_recomputed=False,
        ACT_parameter_bytes_unchanged=True,all_nonprice_bytes_unchanged=True,
        baseline_pre_GELU_H_logits_exact_fresh_cache=True,changed_F32_values_by_factor=changed,
        trainable_parameter_count=2313,unchanged_764_pre_and_GELU_channels_exact=True,
        first4_pre_max_abs_by_channel=np.max(abs(p1[:,:,:4].astype(float)-p0[:,:,:4]),axis=(0,1)).tolist(),
        first4_GELU_max_abs_by_channel=np.max(abs(h1[:,:,:4].astype(float)-h0[:,:,:4]),axis=(0,1)).tolist(),
        first4_GELU_changed_count_by_channel=np.count_nonzero(h1[:,:,:4]!=h0[:,:,:4],axis=(0,1)).tolist(),
        output_B3_changed=not torch.equal(old_state[KEYS['B3']],new_state[KEYS['B3']]),
        output_B3_nonzero=abs(float(new_state[KEYS['B3']][0,0]))>1e-12,
        output_B3_sign_changed=bool(torch.sign(old_state[KEYS['B3']][0,0])!=torch.sign(new_state[KEYS['B3']][0,0])),
        candidate_logit_min=float(l1.min()),candidate_logit_max=float(l1.max()),factor_restore_interventions={})
    for name,key in KEYS.items():
        intervention=dict(new_state);intervention[key]=old_state[key]
        _,_,value=forward(intervention)
        result['factor_restore_interventions'][name]=difference(value,l1)
    install(old_state)
    assert torch.equal(first.A,old_state[KEYS['A1']])and torch.equal(first.B,old_state[KEYS['B1']])
    assert torch.equal(last.A,old_state[KEYS['A3']])and torch.equal(last.B,old_state[KEYS['B3']])
    _,_,restored=forward(old_state);assert np.array_equal(restored,l0)
    (out/'candidate.safetensors').write_bytes(candidate_bytes)
    (out/'fresh_z.f32').write_bytes(raw_z)
    binary=pin(chain/'result/native_forward',BINARY);(out/'native_forward').write_bytes(binary);(out/'native_forward').chmod(0o500)
    req=dict(base=cfg['base'],base_sha256=BASE,adapter=str(out/'candidate.safetensors'),adapter_sha256=CANDIDATE,
             input=str(out/'fresh_z.f32'),input_sha256=Z_SHA)
    run=subprocess.run([str(out/'native_forward')],input=json.dumps(req).encode(),capture_output=True,timeout=120)
    (out/'native.stdout').write_bytes(run.stdout);(out/'native.stderr').write_bytes(run.stderr)
    result['native_exit_code']=run.returncode;result['native_existing_guard_accepted']=run.returncode==0
    if run.returncode==0:
        native=np.asarray(json.loads(run.stdout)['logits'],dtype=float)
        assert native.shape==(32,7)and np.isfinite(native).all()
        result['native_comparison']=difference(native,l1)
    else:result['native_error_sha256']=SHA(run.stdout+run.stderr)
    np.savez(out/'private_activations.npz',z=z,baseline_pre=p0,candidate_pre=p1,baseline_H=h0,candidate_H=h1,
             baseline_logits=l0,candidate_logits=l1)
    rollback_file=out/'rollback_probe.safetensors';rollback_file.write_bytes(candidate_bytes)
    assert SHA(rollback_file.read_bytes())==CANDIDATE
    rollback_file.write_bytes(original_bytes);assert rollback_file.read_bytes()==original_bytes
    assert SHA(Path(cfg['adapter']).read_bytes())==ORIGINAL and SHA(Path(cfg['candidate']).read_bytes())==CANDIDATE
    with Path(cfg['base']).open('rb')as f:assert hashlib.file_digest(f,'sha256').hexdigest()==BASE
    result.update(in_memory_factor_restore_exact=True,full_price_scorer_restore_exact=True,
        isolated_byte_rollback_exact=True,source_files_unchanged=True,complete=True,
        seconds=time.monotonic()-started,python_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        scope='Observed full price-scorer parity and fixed factor wiring interventions on 32 prior raw-chain rows; no labels, encoder rerun, quality selection or economic-gain claim.')
    raw=(json.dumps(result,indent=2,allow_nan=False)+'\n').encode();(out/'result.json').write_bytes(raw)
    print('RESULT',SHA(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)
if __name__=='__main__':main()

