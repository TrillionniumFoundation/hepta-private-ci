"""Read-only replay of the original frozen v8 price output and one fixed edit.

No optimizer, fitted calibration, model selection, source write or market action.
The full scorer is recomputed from the bound 935-row post-LN cache. The encoder
is not rerun; prior independent raw-chain verification covers 32 selected rows.
"""
import ast,base64,gzip,hashlib,io,json,os,resource,sqlite3,sys,time,zlib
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
ADAPTER='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
WINNER='f586be7740388b7a4f793a7d2ec030ec9afbadc7bbee3c996961fa7704651cd7'
META='4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9'
JOB='c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286'
JOB_SHA='22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7'
DATASET_SHA='3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9'
READER='d6bcc8b7b3ac30553b6487899aac2131d03b3a3f9302fc6ac1e024800d35c928'
MODEL_SOURCE='64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d'
PINS={
 'dataset.py':'bdc75bbfbe2b6d6ff674d36b86ddc5502f263cb5cca7ba3f01fb9cb878fea22b',
 'integrity.py':'85b038abf31b281a6972d48ac2ed96c2124353f47c17316dcdb10b331de01694',
 'resident_row_accounting.py':'4cc0bd78fcc8990e1ba61be7eb1b206fe0e7dcc2283ffa84a444c3199005cea5',
 'resident_price_baselines.py':'e6b3938326db59804fe794034c6e632c823c91788c16c51710538c8bb687d06e',
 'resident_price_calibration_v3.py':'623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96',
 'resident_price_calibration.py':'e4a83db996d36c5079691c6dc273de8097f58264f8b1b6c7f1361f49fa421bf1',
 'resident_predict.py':'5aeaf0649edc3e9064b94e250c52962a6b19cc36518365230ac58135e5bf88c7'}


def pin(path,expected):
    raw=Path(path).read_bytes();assert SHA(raw)==expected,str(path);return raw


def reader(path):
    tree=ast.parse(pin(path,READER));keep={'sha','pinned','tensor','inputs'}
    nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name in keep
        or isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id in {'BASE','ADAPTER','SETTLED'}for t in n.targets)]
    ns=dict(np=np,Path=Path,hashlib=hashlib,gzip=gzip,io=io,json=json)
    exec(compile(ast.Module(body=nodes,type_ignores=[]),'pinned_reader','exec'),ns)
    return ns


def load_base(path):
    with Path(path).open('rb')as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==BASE
        f.seek(0);n=int.from_bytes(f.read(8),'little');meta=json.loads(f.read(n));out={}
        for key,shape in [('scorer.1.weight',(768,768)),('scorer.1.bias',(768,)),
                          ('scorer.3.weight',(1,768)),('scorer.3.bias',(1,))]:
            q=meta[key];assert tuple(q['shape'])==shape;lo,hi=q['data_offsets'];f.seek(8+n+lo)
            out[key]=torch.from_numpy(np.frombuffer(f.read(hi-lo),dtype={'F16':'<f2','F32':'<f4'}[q['dtype']]).astype('float32').reshape(shape).copy())
    return out


def describe(prob,y,mask,day):
    valid=mask&(y>=0);p=prob[valid];yy=y[valid];dates=day[valid];pred=p.argmax(1)
    assert np.isfinite(p).all()and (p>0).all()and np.max(abs(p.sum(1)-1))<1e-5
    nll=-np.log(p[np.arange(len(p)),yy]);brier=np.square(p-np.eye(7)[yy]).sum(1)
    conf=np.zeros((7,7),dtype=int);np.add.at(conf,(yy,pred),1)
    daily=[]
    for d in np.unique(dates):
        a=dates==d;daily.append(dict(date=str(d),n=int(a.sum()),hits=int((pred[a]==yy[a]).sum()),
            nll_sum=float(nll[a].sum()),nll_mean=float(nll[a].mean()),brier_mean=float(brier[a].mean())))
    return dict(input_rows=int(mask.sum()),valid_labels=int(valid.sum()),missing_labels=int((mask&(y<0)).sum()),
        hits=int((pred==yy).sum()),nll_row=float(nll.mean()),nll_day=float(np.mean([x['nll_mean']for x in daily])),
        brier=float(brier.mean()),true_counts=np.bincount(yy,minlength=7).tolist(),
        prediction_counts_valid=np.bincount(pred,minlength=7).tolist(),
        prediction_counts_all_inputs=np.bincount(prob[mask].argmax(1),minlength=7).tolist(),
        confusion_true_rows_predicted_columns=conf.tolist(),daily=daily)


def main():
    start=time.monotonic();cfg=json.load(sys.stdin)
    available=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])*1024
    assert available>=3*1024**3,'HOST_MEMORY_GATE'
    torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.set_grad_enabled(False)
    torch.use_deterministic_algorithms(True)
    out=Path(cfg['output']);out.mkdir(parents=True,exist_ok=False,mode=0o700)
    release=Path(cfg['release']);pkg=release/'laya_cell'
    for name,sha in PINS.items():pin(pkg/name,sha)
    sys.path.insert(0,str(release))
    from laya_cell.integrity import canonical,digest,validate_candidate_artifact
    from laya_cell.dataset import rows_for_training
    from laya_cell.resident_row_accounting import row_id
    from laya_cell import resident_price_calibration as dispatch
    from laya_cell import resident_price_calibration_v3 as calibration
    metadata=json.loads(pin(Path(cfg['adapter']).parent/'candidate.json',META))
    assert validate_candidate_artifact(Path(cfg['adapter']).parent)==metadata
    profile=calibration.validate(metadata['price_calibration'])
    assert profile['adapter_sha256']==ADAPTER and metadata['price_output_profile']==calibration.OUTPUT
    db=sqlite3.connect('file:'+str(Path(cfg['control'])/'scheduler.sqlite')+'?mode=ro',uri=True,timeout=5)
    db.execute('PRAGMA query_only=ON')
    status,cid,payload=db.execute('SELECT status,candidate_id,payload FROM jobs WHERE id=?',(JOB,)).fetchone();db.close()
    assert status=='COMPLETED'and cid==metadata['candidate_id']and SHA(payload.encode())==JOB_SHA
    job=json.loads(payload);dataset=json.loads(pin(job['dataset'],DATASET_SHA))
    assert job['dataset_sha256']==DATASET_SHA==metadata['dataset_file_sha256']
    assert digest(dataset)==metadata['dataset_id']
    train,_=rows_for_training(dataset,job['window']);wanted=set(job['training_row_ids'])
    train=[r for r in train if row_id(r)in wanted]
    receipts=metadata['final_price_raw_forward_receipts']
    assert len(train)==len(receipts)==32
    assert [row_id(r)for r in train]==[r['training_row_id']for r in receipts]
    assert [r['target_class']for r in train]==[r['target_class']for r in receipts]
    assert digest(sorted(wanted))==profile['training_row_ids_digest']
    assert digest([{'row_id':row_id(row),'raw_probs':rec['raw_probs']}for row,rec in zip(train,receipts)])==profile['raw_probability_receipt_digest']
    traw=np.asarray([calibration._probabilities(r['raw_probs'])for r in receipts])
    assert np.array_equal(traw.mean(0),profile['mean_training_raw_probs'])
    counts=np.bincount([r['target_class']for r in train],minlength=7)
    assert counts.tolist()==profile['real_target_class_counts']
    assert profile['training_cutoff_ms']==metadata['trained_until_ms']==job['window']['training_end_ms']
    for rec in receipts:assert dispatch.apply(profile,rec['raw_probs'])==calibration.apply(profile,rec['raw_probs'])
    R=reader(cfg['reader']);original,H,cached,labels,blocks=R['inputs'](cfg)
    edited=pin(cfg['winner'],WINNER);assert SHA(original)==ADAPTER
    rows=[];cache=Path(cfg['cache']);blockindex=0
    for root,sha in [(cache,'f4d4724c28bb2a3e4af53b7e4ff44af027df5718252a2eaaba190ff235bb53ea'),
                     (cache/'merged','3620228dfce035b4881ad0cdd42f300d9dc8f44ab41ffd104d7e331d80cab175')]:
        panel=json.loads(gzip.decompress(pin(root/'panel1248.gz',sha)))
        assert panel['meta']['adapter']==ADAPTER
        for name,dig in panel['blocks']:
            assert dig==blocks[blockindex];blockindex+=1
            with np.load(io.BytesIO(pin(root/name,dig)),allow_pickle=False)as a:
                rows.extend((int(i),z.copy())for i,z in zip(a['ix'],a['Z'],strict=True))
    rows.sort(key=lambda r:r[0]);assert np.array_equal([i for i,_ in rows],labels['ix'])
    z=torch.from_numpy(np.stack([v for _,v in rows]).astype('float32'));del rows,H
    assert z.shape==(935,7,768)
    source=pin(pkg/'model.py',MODEL_SOURCE);tree=ast.parse(source)
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef)and n.name=='RowLoRALinear')
    ns=dict(__name__='pinned_row_lora',torch=torch,nn=nn,F=F,ContractError=RuntimeError)
    exec(compile(ast.Module(body=[cls],type_ignores=[]),'pinned_RowLoRALinear','exec'),ns)
    Row=ns['RowLoRALinear'];base=load_base(cfg['base'])
    first=nn.Linear(768,768,dtype=torch.float32);last=nn.Linear(768,1,dtype=torch.float32)
    with torch.no_grad():
        for layer,name in [(first,'scorer.1'),(last,'scorer.3')]:
            layer.weight.copy_(base[name+'.weight']);layer.bias.copy_(base[name+'.bias'])
    first=Row(first,[0,1,2,3],2,20261007).eval();last=Row(last,[0],1,20261008).eval()
    def forward(raw):
        state=safe_load(raw)
        with torch.inference_mode():
            for layer,name in [(first,'scorer.1'),(last,'scorer.3')]:
                layer.A.copy_(state['model.'+name+'.A']);layer.B.copy_(state['model.'+name+'.B'])
            return last(F.gelu(first(z),approximate='none')).squeeze(-1).numpy().copy()
    raw0=forward(original);raw1=forward(edited)
    parity=float(np.max(abs(raw0.astype(float)-cached)));assert parity<5e-5
    assert not np.any(raw0.argmax(1)!=cached.argmax(1))
    assert np.isfinite(raw1).all()and np.max(abs(raw1))<4096
    models={};private={}
    for name,logits in [('original',raw0),('fixed_fullprice',raw1)]:
        raw_probs=torch.softmax(torch.from_numpy(logits),dim=-1).numpy().astype(float)
        calibrated=np.asarray([dispatch.apply(profile,p.tolist())for p in raw_probs])
        models[name+'_raw']=raw_probs;models[name+'_frozen_v8']=calibrated
        private[name+'_logits']=logits;private[name+'_raw_probs']=raw_probs;private[name+'_calibrated']=calibrated
    models['original_training_prior']=np.broadcast_to(np.asarray(profile['train_prior_probs']),(935,7)).copy()
    y=labels['y'][:,0].astype(int);part=labels['part'];day=labels['day'];B=(part=='B')&(y>=0)
    countsB=np.bincount(y[B],minlength=7);assert countsB.tolist()==[0,17,52,79,35,17,0]
    models['fixed_B_Jeffreys_prior']=np.broadcast_to((countsB+.5)/(B.sum()+3.5),(935,7)).copy()
    oldraw=models['original_raw']
    assert int((oldraw[B].argmax(1)==0).sum())==119
    assert np.array_equal(forward(original),raw0)
    source_prefixes=dataset.get('source_prefixes',[])
    source_summary=[dict(schema=s.get('schema','raw-prefix'),commitment_sha256=digest(s),keys=sorted(s))for s in source_prefixes]
    runtime_pins=job.get('runtime_sha256',{})
    runtime_matches={name:{'job_keys':[k for k in runtime_pins if k.endswith('/laya_cell/'+name)],
                          'matching':[k for k,v in runtime_pins.items()if k.endswith('/laya_cell/'+name)and v==sha]}
                     for name,sha in PINS.items()}
    result=dict(schema='hepta.wsp.frozen-v8-contract-replay.v1',complete=True,rows=935,
        base_sha256=BASE,model_source_sha256=MODEL_SOURCE,reader_source_sha256=READER,
        settlement_sha256=R['SETTLED'],cache_block_sha256=blocks,
        source_adapter_sha256=ADAPTER,fixed_fullprice_sha256=WINNER,candidate_metadata_sha256=META,
        candidate_id=metadata['candidate_id'],calibration_profile_id=profile['profile_id'],
        calibration_object_canonical_sha256=SHA(canonical(profile)),calibration_source_sha256=PINS,
        training_dataset_sha256=DATASET_SHA,training_dataset_id=metadata['dataset_id'],job_payload_sha256=JOB_SHA,
        training_row_ids_digest=profile['training_row_ids_digest'],raw_probability_receipt_digest=profile['raw_probability_receipt_digest'],
        training_source_prefixes=source_summary,source_prefix_contents_reverified=False,
        recorded_job_runtime_directory=job.get('runtime_directory'),recorded_runtime_source_matches=runtime_matches,
        original_training_rows=32,original_training_class_counts=counts.tolist(),
        original_training_anchor_range_ms=[min(r['anchor_ms']for r in train),max(r['anchor_ms']for r in train)],
        training_cutoff_ms=profile['training_cutoff_ms'],original_dataset_label_replay_matches=True,
        original_training_raw_mean_replay_exact=True,original_raw_receipt_digest_matches=True,
        frozen_model_weight=profile['model_weight'],frozen_model_weight_max=profile['model_weight_max'],
        formula='Normalize(prior - weight * original_training_raw_mean + weight * Normalize(raw_softmax))',
        prior_pseudocount=1,clipping=False,refit_performed=False,new_F_selection=False,
        original_artifact_calibration_binding_valid=True,
        fixed_fullprice_calibration_binding_valid=profile['adapter_sha256']==WINNER,
        fixed_fullprice_interpretation='Requested unchanged-calibrator counterfactual. New adapter is not bound by the old calibration profile and is not deployment-admitted.',
        checkpoint_forward_scope='Actual pinned full price scorer from bound post-LN Z; no encoder rerun or ACT-output recomputation.',
        full935_encoder_fresh=False,prior_raw_chain_rows=32,baseline_cached_max_abs=parity,
        baseline_cached_argmax_disagreements=0,baseline_B_class0_predictions=119,
        models={name:{phase:describe(p,y,part==phase,day)for phase in ['C','F']}for name,p in models.items()},
        source_unchanged=SHA(Path(cfg['adapter']).read_bytes())==ADAPTER and SHA(Path(cfg['winner']).read_bytes())==WINNER,
        in_memory_original_scorer_restore_exact=True,production_eligible=False,
        seconds=time.monotonic()-start,python_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    assert result['source_unchanged']
    np.savez(out/'private_outputs.npz',ix=labels['ix'],**private)
    raw=(json.dumps(result,indent=2,allow_nan=False)+'\n').encode();(out/'result.json').write_bytes(raw)
    print('RESULT',SHA(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)


if __name__=='__main__':main()
