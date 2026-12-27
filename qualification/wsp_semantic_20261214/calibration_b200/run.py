"""Four fixed checkpoints, one B200 population, original v3 calibration math.

Production calibration validators retain their 16--32-row contract unchanged.
B200 profiles use a distinct research schema; they are never deployment inputs.
No neural training, model choice, C/F fitting, source write or market action.
"""
import ast,base64,gzip,hashlib,io,json,math,os,resource,sqlite3,sys,time,zlib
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
MODEL_SOURCE='64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d'
ADAPTERS={
 'original':'94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0',
 'direct_m4_r128':'e877c10853c07dd75aaa77b904c0ea2dc5a820ae6451aafaa29654dfba8c4dc4',
 'CE_r128':'37e42e43330040a590598fff9ce530e1404496fdce584e559561b9ee7a8ce273',
 'fullprice':'f586be7740388b7a4f793a7d2ec030ec9afbadc7bbee3c996961fa7704651cd7'}
META='4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9'
SETTLED='0f24be9610e2a9d1874c5edccb56dfae4341274d631a7d6566885c47d9773f25'
JOB='c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286'
JOB_SHA='22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7'
DATASET_SHA='3d433188692b36ae93cef13192a79397f64e256a6788e0adc401b188e47452e9'
READER='d6bcc8b7b3ac30553b6487899aac2131d03b3a3f9302fc6ac1e024800d35c928'
PINS={
 'resident_training_v2.py':'4fe1f0131d75fea5b566e5a38971d785d0e3dd1dd05d99ae594e83fe86b06085',
 'dataset.py':'bdc75bbfbe2b6d6ff674d36b86ddc5502f263cb5cca7ba3f01fb9cb878fea22b',
 'integrity.py':'85b038abf31b281a6972d48ac2ed96c2124353f47c17316dcdb10b331de01694',
 'resident_row_accounting.py':'4cc0bd78fcc8990e1ba61be7eb1b206fe0e7dcc2283ffa84a444c3199005cea5',
 'resident_price_baselines.py':'e6b3938326db59804fe794034c6e632c823c91788c16c51710538c8bb687d06e',
 'resident_price_calibration_v3.py':'623e2e871644d6f68efaba91e331150da0a453b557155aec4665b21b28dd0a96',
 'resident_price_calibration.py':'e4a83db996d36c5079691c6dc273de8097f58264f8b1b6c7f1361f49fa421bf1'}
NUMERIC_FIELDS=('real_target_class_counts','train_prior_probs','mean_training_raw_probs',
                'model_weight','model_weight_max','quadratic_numerator','quadratic_denominator')
SCHEMA='hepta.wsp.research-only.B200-centered-brier.v1'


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


def numerical_fit(raw_probabilities,target,calibration):
    """Same v3 numerical recipe, without misrepresenting B200 as production data."""
    raw=np.asarray([calibration._probabilities(row)for row in raw_probabilities],dtype=float)
    target=np.asarray(target,dtype=int);n=len(target)
    assert raw.shape==(n,7)and n>0 and np.all((target>=0)&(target<7))
    counts=np.bincount(target,minlength=7);prior=(counts+1)/(n+7)
    if np.array_equal(raw,np.broadcast_to(raw[0],raw.shape)):
        mean=raw[0].copy();numerator=denominator=0.
    else:
        mean=raw.mean(axis=0);residual=raw-mean
        numerator=float((residual*(np.eye(7)[target]-prior)).sum())
        denominator=float((residual*residual).sum())
        if np.all(target==target[0]):numerator=0.
    maximum=calibration._maximum_weight(prior.tolist(),mean.tolist())
    weight=min(maximum,max(0.,numerator/denominator))if denominator>0 else 0.
    return dict(real_target_class_counts=counts.tolist(),train_prior_probs=prior.tolist(),
        mean_training_raw_probs=mean.tolist(),model_weight=weight,model_weight_max=maximum,
        quadratic_numerator=numerator,quadratic_denominator=denominator)


def numerical_apply(profile,raw_probabilities,calibration):
    """Same probability arithmetic; caller owns the distinct research contract."""
    raw=calibration._probabilities(raw_probabilities);weight=profile['model_weight']
    if weight==0:return profile['train_prior_probs'][:]
    values=[prior-weight*mean+weight*value for prior,mean,value in
        zip(profile['train_prior_probs'],profile['mean_training_raw_probs'],raw)]
    total=sum(values)
    assert all(math.isfinite(v)and v>=0 for v in values)and abs(total-1)<=1e-5
    return [v/total for v in values]


def finite(x):return float(x)if np.isfinite(x)else None


def describe(prob,y,mask,day):
    valid=mask&(y>=0);p=prob[valid];yy=y[valid];dates=day[valid];pred=p.argmax(1)
    assert np.isfinite(p).all()and (p>=0).all()and np.max(abs(p.sum(1)-1))<1e-5
    with np.errstate(divide='ignore'):nll=-np.log(p[np.arange(len(p)),yy])
    brier=np.square(p-np.eye(7)[yy]).sum(1)
    conf=np.zeros((7,7),dtype=int);np.add.at(conf,(yy,pred),1);daily=[]
    for d in np.unique(dates):
        a=dates==d;daily.append(dict(date=str(d),n=int(a.sum()),hits=int((pred[a]==yy[a]).sum()),
            nll_sum=finite(nll[a].sum()),nll_mean=finite(nll[a].mean()),
            nll_infinite_count=int(np.isinf(nll[a]).sum()),brier_mean=float(brier[a].mean())))
    return dict(input_rows=int(mask.sum()),valid_labels=int(valid.sum()),missing_labels=int((mask&(y<0)).sum()),
        hits=int((pred==yy).sum()),nll_row=finite(nll.mean()),
        nll_day=finite(np.mean([nll[dates==d].mean()for d in np.unique(dates)])),
        nll_infinite_count=int(np.isinf(nll).sum()),brier=float(brier.mean()),
        true_counts=np.bincount(yy,minlength=7).tolist(),prediction_counts_valid=np.bincount(pred,minlength=7).tolist(),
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
    from laya_cell.resident_row_accounting import row_id,MIN_TRAINING_ROWS,MAX_TRAINING_ROWS
    from laya_cell import resident_price_calibration as dispatch
    from laya_cell import resident_price_calibration_v3 as calibration
    assert (MIN_TRAINING_ROWS,MAX_TRAINING_ROWS)==(16,32)
    metadata=json.loads(pin(Path(cfg['adapter']).parent/'candidate.json',META))
    assert validate_candidate_artifact(Path(cfg['adapter']).parent)==metadata
    old=calibration.validate(metadata['price_calibration'])
    assert old['adapter_sha256']==ADAPTERS['original']
    db=sqlite3.connect('file:'+str(Path(cfg['control'])/'scheduler.sqlite')+'?mode=ro',uri=True,timeout=5)
    db.execute('PRAGMA query_only=ON')
    status,cid,payload=db.execute('SELECT status,candidate_id,payload FROM jobs WHERE id=?',(JOB,)).fetchone();db.close()
    assert status=='COMPLETED'and cid==metadata['candidate_id']and SHA(payload.encode())==JOB_SHA
    job=json.loads(payload);dataset=json.loads(pin(job['dataset'],DATASET_SHA))
    train=dispatch.training_rows_for_job(job)
    receipts=metadata['final_price_raw_forward_receipts']
    assert len(train)==len(receipts)==32
    assert [row_id(r)for r in train]==[r['training_row_id']for r in receipts]
    assert [r['target_class']for r in train]==[r['target_class']for r in receipts]
    assert all(all(row[key]==rec[key]for key in ('anchor_ms','outcome_available_at_ms'))
        for row,rec in zip(train,receipts))
    raw32=[r['raw_probs']for r in receipts]
    production_refit=calibration.fit(train,raw32,cutoff_ms=old['training_cutoff_ms'],
        parent_id=old['parent_id'],adapter_sha256=old['adapter_sha256'],price_baselines=metadata['price_baselines'])
    assert production_refit==old,'ORIGINAL_32_PRODUCTION_FIT_CHANGED'
    replica=numerical_fit(raw32,[r['target_class']for r in train],calibration)
    assert all(replica[k]==old[k]for k in NUMERIC_FIELDS),'ORIGINAL_32_NUMERICS_CHANGED'
    assert all(numerical_apply(replica,r,calibration)==dispatch.apply(old,r)for r in raw32)
    formula_check_seconds=time.monotonic()-start
    R=reader(cfg['reader']);original,H,cached,labels,blocks=R['inputs'](cfg);del H
    assert R['SETTLED']==SETTLED and SHA(original)==ADAPTERS['original']
    assert set(cfg['models'])==set(ADAPTERS)
    sources={name:pin(cfg['models'][name],sha)for name,sha in ADAPTERS.items()}
    assert sources['original']==original
    rows=[];cache=Path(cfg['cache']);blockindex=0
    for root,sha in [(cache,'f4d4724c28bb2a3e4af53b7e4ff44af027df5718252a2eaaba190ff235bb53ea'),
                     (cache/'merged','3620228dfce035b4881ad0cdd42f300d9dc8f44ab41ffd104d7e331d80cab175')]:
        panel=json.loads(gzip.decompress(pin(root/'panel1248.gz',sha)))
        for name,dig in panel['blocks']:
            assert dig==blocks[blockindex];blockindex+=1
            with np.load(io.BytesIO(pin(root/name,dig)),allow_pickle=False)as a:
                rows.extend((int(i),z.copy())for i,z in zip(a['ix'],a['Z'],strict=True))
    rows.sort(key=lambda r:r[0]);assert np.array_equal([i for i,_ in rows],labels['ix'])
    z=torch.from_numpy(np.stack([v for _,v in rows]).astype('float32'));del rows
    assert z.shape==(935,7,768)
    tree=ast.parse(pin(pkg/'model.py',MODEL_SOURCE))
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
    logits={name:forward(raw)for name,raw in sources.items()}
    assert all(np.isfinite(v).all()and np.max(abs(v))<4096 for v in logits.values())
    parity=float(np.max(abs(logits['original'].astype(float)-cached)));assert parity<5e-5
    assert np.array_equal(logits['original'].argmax(1),cached.argmax(1))
    raw_probs={name:torch.softmax(torch.from_numpy(v),dim=-1).numpy().astype(float)for name,v in logits.items()}
    part=labels['part'];B=(part=='B')&(labels['y'][:,0]>=0)
    yB=labels['y'][B,0].astype(int);ixB=labels['ix'][B].astype(int)
    assert B.sum()==200 and np.bincount(yB,minlength=7).tolist()==[0,17,52,79,35,17,0]
    b_ids=digest(ixB.tolist());b_labels=digest([dict(ix=int(i),label=int(y))for i,y in zip(ixB,yB)])
    b_dates=labels['day'][B];profiles={};statistics={};fit_start=time.monotonic()
    for name,prob in raw_probs.items():
        nums=numerical_fit(prob[B].tolist(),yB,calibration)
        profile=dict(schema=SCHEMA,adapter_sha256=ADAPTERS[name],base_sha256=BASE,
            algorithm_source_sha256=PINS['resident_price_calibration_v3.py'],laplace_pseudocount=1,
            fit_partition='B',fit_rows=200,fit_row_ids_digest=b_ids,fit_labels_digest=b_labels,
            raw_B_receipt_digest=digest([dict(ix=int(i),raw_probs=p.tolist())for i,p in zip(ixB,prob[B])]),
            settlement_sha256=SETTLED,cache_block_sha256=blocks,
            population_is_production_compatible=False,production_eligible=False,
            C_or_F_used_in_fit=False,additional_neural_training=False,**nums)
        profile['profile_id']=digest(profile);profiles[name]=profile
        lam=nums['model_weight'];den=nums['quadratic_denominator'];num=nums['quadratic_numerator']
        fitted=np.asarray([numerical_apply(profile,p.tolist(),calibration)for p in prob[B]])
        prior=np.asarray(nums['train_prior_probs']);target=np.eye(7)[yB]
        before=float(np.square(prior-target).sum(1).mean());after=float(np.square(fitted-target).sum(1).mean())
        polynomial=before-2*lam*num/len(yB)+lam*lam*den/len(yB)
        assert abs(polynomial-after)<1e-12 and after<=before+1e-12
        grad=2*(lam*den-num)/len(yB);maximum=nums['model_weight_max']
        active='zero_variance'if den==0 else 'lower'if lam==0 else 'upper'if lam==maximum else 'interior'
        violation=(max(0.,-grad)if lam==0 else max(0.,grad)if lam==maximum else abs(grad))
        assert violation<1e-12
        statistics[name]=dict(model_weight=lam,model_weight_max=maximum,quadratic_numerator=num,
            quadratic_denominator=den,active_bound=active,KKT_violation=violation,
            B_brier_prior=before,B_brier_calibrated=after,B_brier_polynomial=polynomial,
            B_calibrated_mean_max_abs_from_prior=float(np.max(abs(fitted.mean(0)-prior))),
            profile_id=profile['profile_id'],profile_canonical_sha256=SHA(canonical(profile)),
            B_raw_receipt_digest=profile['raw_B_receipt_digest'],old_profile_adapter_binding_valid=name=='original')
    fit_seconds=time.monotonic()-fit_start
    frozen_profiles=canonical(profiles);(out/'research_profiles.private.json').write_bytes(frozen_profiles)
    frozen_profiles_sha=SHA(frozen_profiles)
    previous=cfg.get('previous_frozen_profiles')
    if previous:
        assert pin(previous['path'],previous['sha256'])==frozen_profiles,'FROZEN_PROFILES_CHANGED_ON_REPORT_REPLAY'
    print('FROZEN_B200_PROFILES',json.dumps(dict(sha256=frozen_profiles_sha,models=list(profiles),
        rows=200,C_F_labels_used_for_fit=False)),flush=True)
    # Every profile and all models are fixed on disk before any C/F quality use.
    y=labels['y'][:,0].astype(int);day=labels['day'];outputs={};private={}
    for name,prob in raw_probs.items():
        outputs[name+'_raw']=prob
        outputs[name+'_old_frozen']=np.asarray([dispatch.apply(old,p.tolist())for p in prob])
        outputs[name+'_B200_calibrated']=np.asarray([numerical_apply(profiles[name],p.tolist(),calibration)for p in prob])
        private[name+'_logits']=logits[name];private[name+'_raw_probs']=prob
        private[name+'_old_frozen']=outputs[name+'_old_frozen'];private[name+'_B200_calibrated']=outputs[name+'_B200_calibrated']
    counts=np.bincount(yB,minlength=7)
    for alpha,name in [(1.,'B_Laplace1_prior'),(.5,'B_Jeffreys05_prior')]:
        outputs[name]=np.broadcast_to((counts+alpha)/(len(yB)+7*alpha),(935,7)).copy()
    outputs['original_training_prior']=np.broadcast_to(np.asarray(old['train_prior_probs']),(935,7)).copy()
    assert np.array_equal(forward(original),logits['original'])
    assert SHA((out/'research_profiles.private.json').read_bytes())==frozen_profiles_sha
    assert all(SHA(Path(cfg['models'][name]).read_bytes())==sha for name,sha in ADAPTERS.items())
    for name,sha in PINS.items():pin(pkg/name,sha)
    models={name:{phase:describe(prob,y,part==phase,day)for phase in ['C','F']}for name,prob in outputs.items()}
    paired={}
    for name in ADAPTERS:
        paired[name]={}
        for phase in ['C','F']:
            new=models[name+'_B200_calibrated'][phase]
            oldmetrics=models[name+'_old_frozen'][phase]
            prior=models['B_Laplace1_prior'][phase]
            assert [v['date']for v in new['daily']]==[v['date']for v in prior['daily']]
            paired[name][phase]=dict(
                versus_B_Laplace1=[dict(date=a['date'],n=a['n'],nll_delta=None if a['nll_mean']is None else a['nll_mean']-b['nll_mean'],
                    brier_delta=a['brier_mean']-b['brier_mean'],hit_delta=a['hits']-b['hits'])for a,b in zip(new['daily'],prior['daily'])],
                versus_old_frozen=[dict(date=a['date'],n=a['n'],nll_delta=None if a['nll_mean']is None or b['nll_mean']is None else a['nll_mean']-b['nll_mean'],
                    brier_delta=a['brier_mean']-b['brier_mean'],hit_delta=a['hits']-b['hits'])for a,b in zip(new['daily'],oldmetrics['daily'])])
    result=dict(schema='hepta.wsp.B200-calibration-ablation.v1',complete=True,rows=935,
        base_sha256=BASE,adapter_sha256=ADAPTERS,model_source_sha256=MODEL_SOURCE,reader_source_sha256=READER,
        settlement_sha256=SETTLED,cache_block_sha256=blocks,candidate_metadata_sha256=META,
        calibration_source_sha256=PINS,original_profile_id=old['profile_id'],original_profile_canonical_sha256=SHA(canonical(old)),
        original_model_weight=old['model_weight'],original_production_refit_exact=True,
        original_32_numerical_fields_exact=list(NUMERIC_FIELDS),original_32_apply_exact=True,
        original_training_dataset_sha256=DATASET_SHA,original_job_payload_sha256=JOB_SHA,
        original_training_rows=32,production_population_limits_unchanged=[MIN_TRAINING_ROWS,MAX_TRAINING_ROWS],
        B_rows=200,B_counts=counts.tolist(),B_row_ids_digest=b_ids,B_labels_digest=b_labels,
        B_date_range=[str(min(b_dates)),str(max(b_dates))],B_profile_schema=SCHEMA,
        research_profiles_file_sha256=frozen_profiles_sha,profiles_frozen_before_C_F_evaluation=True,
        previous_failed_report_profiles_exact=bool(previous),
        fixed_models_no_new_selection=True,C_F_is_reused_history=True,C_F_used_for_fit=False,
        neural_training_performed=False,production_profile_modified=False,production_eligible=False,
        refit_population_note='B200 research profiles are outside the original 16--32-row production contract. No validator or schema was relaxed.',
        old_profile_note='Old original94a profile applied unchanged to other adapters is an identity-incompatible counterfactual, not a deployable artifact.',
        checkpoint_forward_scope='Pinned actual full price scorer from 935 cached post-LN states; no new encoder or ACT execution.',
        baseline_cached_max_abs=parity,baseline_cached_argmax_disagreements=0,
        full935_encoder_fresh=False,prior_independent_raw_chain_rows=32,
        calibration_statistics=statistics,models=models,paired_daily_differences=paired,
        raw_probability_precision='PyTorch float32 softmax converted to float64 lists; sum-normalized only for calibration.',
        calibration_precision='Python float64 with original v3 probability and maximum helpers; no clipping or probability floor.',
        source_files_unchanged=True,in_memory_original_scorer_restore_exact=True,
        formula_check_seconds=formula_check_seconds,B_fit_and_checks_seconds=fit_seconds,
        seconds=time.monotonic()-start,python_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    np.savez(out/'private_outputs.npz',ix=labels['ix'],**private)
    raw=(json.dumps(result,indent=2,allow_nan=False)+'\n').encode();(out/'result.json').write_bytes(raw)
    print('RESULT',SHA(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)


if __name__=='__main__':main()
