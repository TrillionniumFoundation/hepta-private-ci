"""Fresh-H PyTorch readout versus complete native scorer for two C selections."""
import ast,gzip,hashlib,io,json,os,resource,subprocess,sys,time,zlib,base64
from pathlib import Path
from types import SimpleNamespace
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',
                  CUDA_VISIBLE_DEVICES='',HIP_VISIBLE_DEVICES='')
os.umask(0o077)
import numpy as np
import torch
from torch.nn import functional as F
from safetensors.torch import load as safe_load
SHA=lambda b:hashlib.sha256(b).hexdigest()
SOURCE='d6bcc8b7b3ac30553b6487899aac2131d03b3a3f9302fc6ac1e024800d35c928'
BASE='9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204'
ADAPTER='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
SELECTION='f39494807bd4216cb5986de926b3f8d6821c65c0872d77d6dbadb88edce115f2'
FRESH_Z='bfbdbcbf64734e30e2af66bf4443e139b8c8576db5fb98b88631a513d80774e9'
BINARY='fe3d71645e9b57f53abdc4fa421d3c1bb3d3ae2c4f2fcfb148e8c58e3b3dc672'
CANDIDATES={'direct':'e877c10853c07dd75aaa77b904c0ea2dc5a820ae6451aafaa29654dfba8c4dc4',
            'CE':'37e42e43330040a590598fff9ce530e1404496fdce584e559561b9ee7a8ce273'}

def pinned(path,expected):
    b=Path(path).read_bytes();assert SHA(b)==expected;return b

def reader(source):
    assert SHA(source.encode())==SOURCE
    keep={'sha','pinned','tensor','read_base','inputs','lanes'}
    tree=ast.parse(source);nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in keep
        or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in {'BASE','ADAPTER','SETTLED'}for t in n.targets)]
    ns=dict(np=np,Path=Path,hashlib=hashlib,gzip=gzip,io=io,json=json)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'frozen_fullridge','exec'),ns)
    return SimpleNamespace(**{k:ns[k]for k in keep|{'BASE','ADAPTER','SETTLED'}})

def probabilities(z):
    v=z.astype(float)-z.max(axis=-1,keepdims=True);p=np.exp(v);return p/p.sum(axis=-1,keepdims=True)

def describe(z,y,mask,day):
    valid=mask&(y>=0);v=z[valid].astype(float);yy=y[valid];dates=day[valid]
    v-=v.max(1,keepdims=True);lse=np.log(np.exp(v).sum(1));loss=lse-v[np.arange(len(v)),yy]
    p=np.exp(v-lse[:,None]);pred=v.argmax(1);brier=np.square(p-np.eye(7)[yy]).sum(1)
    def counts(a):return np.bincount(a,minlength=7).tolist()
    def confusion(a,b):
        q=np.zeros((7,7),dtype=int);np.add.at(q,(a,b),1);return q.tolist()
    daily=[]
    for date in np.unique(dates):
        a=dates==date;daily.append(dict(date=str(date),n=int(a.sum()),hits=int((pred[a]==yy[a]).sum()),
            nll_sum=float(loss[a].sum()),nll_mean=float(loss[a].mean()),brier_sum=float(brier[a].sum()),
            brier_mean=float(brier[a].mean()),true_counts=counts(yy[a]),prediction_counts=counts(pred[a]),
            confusion_true_rows_predicted_columns=confusion(yy[a],pred[a])))
    return dict(input_rows=int(mask.sum()),valid_labels=len(v),missing_labels=int((mask&(y<0)).sum()),
        hits=int((pred==yy).sum()),nll_row=float(loss.mean()),nll_day=float(np.mean([r['nll_mean']for r in daily])),
        brier=float(brier.mean()),true_counts=counts(yy),prediction_counts_valid=counts(pred),
        prediction_counts_all_inputs=counts(z[mask].argmax(1)),
        confusion_true_rows_predicted_columns=confusion(yy,pred),daily=daily)

def main():
    began=time.monotonic();request=json.load(sys.stdin);cfg=request['cfg']
    available=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])*1024
    assert available>=3*1024**3,'HOST_MEMORY_GATE'
    torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.set_grad_enabled(False)
    out=Path(request['output']);out.mkdir(parents=True,exist_ok=False,mode=0o700)
    protocol=request['protocol'];protocol_bytes=json.dumps(protocol,sort_keys=True,separators=(',',':')).encode()
    (out/'protocol.json').write_bytes(protocol_bytes)
    R=reader(request['frozen_source']);source,H,cached,labels,blocks=R.inputs(cfg)
    w,bias=R.read_base(cfg['base']);assert SHA(source)==ADAPTER
    selection=json.loads(pinned(Path(request['chain'])/'selection/selection.json',SELECTION))
    original_result=Path(request['chain'])/'result'
    zbytes=pinned(original_result/'fresh_z.f32',FRESH_Z);(out/'fresh_z.f32').write_bytes(zbytes)
    binary=pinned(original_result/'native_forward',BINARY);(out/'native_forward').write_bytes(binary);(out/'native_forward').chmod(0o500)
    indices=np.searchsorted(labels['ix'],[r['slot']for r in selection['rows']])
    assert np.array_equal(labels['ix'][indices],[r['slot']for r in selection['rows']])
    fresh=[]
    for i in range(32):
        with np.load(original_result/f'row_{i:02}.npz',allow_pickle=False)as a:fresh.append(a['baseline_H'][0].copy())
    fresh=np.asarray(fresh,dtype='float32');assert fresh.shape==(32,7,768)
    assert np.array_equal(fresh,H[indices])
    weight=torch.from_numpy(w.reshape(1,768));bias_t=torch.tensor([bias]);index=torch.tensor([0])
    def pytorch_readout(adapter_bytes):
        values=safe_load(adapter_bytes);A=values['model.scorer.3.A'];B=values['model.scorer.3.B']
        answer=[]
        for h in fresh:
            x=torch.from_numpy(h[None])
            with torch.inference_mode():
                v=F.linear(x,weight,bias_t).index_add(-1,index,F.linear(F.linear(x,A),B))
            answer.append(v[0,:,0].numpy().copy())
        return np.asarray(answer,dtype='float32')
    baseline=pytorch_readout(source);assert np.array_equal(baseline,cached[indices])
    result=dict(schema='hepta.wsp.fullridge-fresh32.v1',rows=32,selection_sha256=SELECTION,
        base_sha256=BASE,adapter_sha256=ADAPTER,fresh_z_sha256=FRESH_Z,native_binary_sha256=BINARY,
        frozen_reader_source_sha256=SOURCE,protocol_canonical_sha256=SHA(protocol_bytes),
        coverage=selection['coverage'],baseline_fresh_H_matches_bound_cache=True,
        baseline_PyTorch_last_layer_exact_cached=True,native_frontend_implemented=False,
        encoder_rerun_in_this_supplement=False,candidates={},CE_descriptor={})
    original_A=R.tensor(source,'model.scorer.3.A').reshape(-1).astype(float)
    scalar=float(R.tensor(source,'model.scorer.3.B')[0,0])
    old_effective=w.astype(float)+scalar*original_A
    for name,digest in CANDIDATES.items():
        image=pinned(request['candidates'][name],digest)
        assert image[:6912]==source[:6912] and image[9984:]==source[9984:]
        path=out/(name+'.safetensors');path.write_bytes(image)
        expected=pytorch_readout(image);private=dict(expected=expected)
        payload=dict(base=cfg['base'],base_sha256=BASE,adapter=str(path),adapter_sha256=digest,
                     input=str(out/'fresh_z.f32'),input_sha256=FRESH_Z)
        run=subprocess.run([str(out/'native_forward')],input=json.dumps(payload).encode(),capture_output=True,timeout=120)
        (out/(name+'_native.stdout')).write_bytes(run.stdout);(out/(name+'_native.stderr')).write_bytes(run.stderr)
        a=R.tensor(image,'model.scorer.3.A').reshape(-1).astype(float);norm=float(np.linalg.norm(scalar*(a-original_A)))
        row=dict(adapter_sha256=digest,effective_delta_norm=norm,
            effective_delta_relative_original_row=norm/float(np.linalg.norm(old_effective)),
            PyTorch_logit_min=float(expected.min()),PyTorch_logit_max=float(expected.max()),
            native_exit_code=run.returncode,native_existing_guard_accepted=run.returncode==0)
        assert norm<=128
        if run.returncode==0:
            response=json.loads(run.stdout);actual=np.asarray(response['logits'],dtype=float)
            assert actual.shape==(32,7) and np.isfinite(actual).all()
            expected64=expected.astype(float);difference=actual-expected64
            centered=difference-difference.mean(1,keepdims=True);ep=probabilities(expected64);ap=probabilities(actual)
            eps=np.max(abs(centered),axis=1);order=np.sort(expected64,axis=1);margin=order[:,-1]-order[:,-2]
            row.update(raw_max_abs=float(np.max(abs(difference))),raw_mean_abs=float(np.mean(abs(difference))),
                centered_max_abs=float(np.max(abs(centered))),centered_mean_abs=float(np.mean(abs(centered))),
                common_shift_max_abs=float(np.max(abs(difference.mean(1)))),
                probability_max_abs=float(np.max(abs(ep-ap))),probability_l1_max=float(np.max(np.sum(abs(ep-ap),axis=1))),
                argmax_disagreements=int((actual.argmax(1)!=expected64.argmax(1)).sum()),
                rows_with_margin_greater_than_2_centered_error=int((margin>2*eps).sum()),
                minimum_PyTorch_top2_margin=float(margin.min()))
            private['actual']=actual
        else:
            row['native_error_sha256']=SHA(run.stdout+run.stderr)
        np.savez(out/(name+'_private.npz'),**private)
        result['candidates'][name]=row
    ce_bytes=Path(request['ce_result_path']).read_bytes();ce=json.loads(ce_bytes)
    assert ce==request['ce_public_result']
    selected=next(r for r in ce['candidates']if r['id']==ce['C_selected'])
    assert selected['candidate_sha256']==CANDIDATES['CE']
    ce_image=pinned(request['candidates']['CE'],CANDIDATES['CE'])
    ce_A=R.tensor(ce_image,'model.scorer.3.A').reshape(-1)
    all_logits=((R.lanes(H,w)+bias).astype('float32')+R.lanes(H,ce_A)*np.float32(scalar)).reshape(935,7)
    y=labels['y'][:,0].astype(int);day=labels['day'];part=labels['part']
    masks=dict(B=(part=='B')&(y>=0),C=part=='C',F=part=='F')
    shared=np.intersect1d(np.unique(day[masks['C']]),np.unique(day[masks['F']]))
    masks['F_later']=masks['F']&~np.isin(day,shared)
    result['CE_descriptor']=dict(C_selected=ce['C_selected'],private_result_sha256=SHA(ce_bytes),
        public_result_sha256=request['ce_public_result_sha256'],shared_C_F_dates=[str(d)for d in shared],
        no_new_model_selection=True,models={p:describe(all_logits,y,mask,day)for p,mask in masks.items()})
    for phase in ['B','C','F']:
        observed=result['CE_descriptor']['models'][phase]
        reference=ce['test'][ce['C_selected']]if phase=='F'else selected[phase]
        assert observed['valid_labels']==reference['n']and observed['hits']==reference['hits']
        for key in ['nll_row','nll_day','brier']:
            assert np.isclose(observed[key],reference[key],rtol=1e-11,atol=1e-12)
    assert SHA(Path(cfg['adapter']).read_bytes())==ADAPTER
    for name,digest in CANDIDATES.items():assert SHA(Path(request['candidates'][name]).read_bytes())==digest
    result.update(source_files_unchanged=True,complete=True,seconds=time.monotonic()-began,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        interpretation='Observed parity on predeclared fresh-H/Z rows and descriptive CE diagnostics; no economic or unseen-test evidence.')
    raw=(json.dumps(result,indent=2,allow_nan=False)+'\n').encode();(out/'result.json').write_bytes(raw)
    print('RESULT',SHA(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)

if __name__=='__main__':main()

