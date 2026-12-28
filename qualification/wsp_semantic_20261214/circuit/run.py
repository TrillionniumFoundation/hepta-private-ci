"""Fixed physical factor-restoration and input/option interaction diagnostics.

No training or model selection. All frozen arms and historical C/F results are
reported. Actual source scorer classes and source 32-row metadata stay bound.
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

    part=labels['part'];day=labels['day'];y=labels['y'][:,0].astype(int)
    B=(part=='B')&(y>=0);B_all=part=='B';assert B.sum()==200 and B_all.sum()==224
    masks={'B':part=='B','C':part=='C','F':part=='F','F_later':(part=='F')&(day>='2026-11-20')}
    KEYS={'A1':'model.scorer.1.A','B1':'model.scorer.1.B','A3':'model.scorer.3.A','B3':'model.scorer.3.B'}
    source=sources['original'];child=sources['fullprice'];n=int.from_bytes(source[:8],'little');start_data=8+n
    assert source[:start_data]==child[:start_data]
    header=json.loads(source[8:start_data]);arms={**sources};restorations={}
    for name,factors in [('restore_A1',['A1']),('restore_B1',['B1']),('restore_A3',['A3']),('restore_B3',['B3']),
                         ('first_layer_only',['A3','B3']),('last_layer_only',['A1','B1'])]:
        payload=bytearray(child)
        for factor in factors:
            lo,hi=header[KEYS[factor]]['data_offsets'];payload[start_data+lo:start_data+hi]=source[start_data+lo:start_data+hi]
        arms[name]=bytes(payload);restorations[name]=factors
    assert len(arms)==10
    frozen=dict(schema='hepta.wsp.circuit-ablation-frozen.v1',arm_sha256={name:SHA(raw)for name,raw in arms.items()},
        source_sha256=ADAPTERS['original'],fixed_C_winner_sha256=ADAPTERS['fullprice'],
        restores_from_original=restorations,new_F_selection=False,fit_only='same fixed B200 scalar calibration for every arm')
    frozen_raw=canonical(frozen);(out/'arms.private.json').write_bytes(frozen_raw)
    print('FROZEN_ARMS',SHA(frozen_raw),flush=True)
    def physical(raw):
        state=safe_load(raw)
        with torch.inference_mode():
            for layer,name in [(first,'scorer.1'),(last,'scorer.3')]:
                layer.A.copy_(state['model.'+name+'.A']);layer.B.copy_(state['model.'+name+'.B'])
            pre=first(z);hidden=F.gelu(pre,approximate='none');logit=last(hidden).squeeze(-1)
            return pre.numpy().copy(),hidden.numpy().copy(),logit.numpy().copy()
    def anova(x):
        x=np.asarray(x,dtype=np.float64);shape=x.shape
        if x.ndim==2:x=x[:,:,None]
        assert x.ndim==3 and x.shape[:2]==(935,7)
        grand=x[B_all].mean((0,1));row=x.mean(1,keepdims=True)-grand
        option=x[B_all].mean(0,keepdims=True)-grand
        interaction=x-grand-row-option
        records={}
        for phase,mask in masks.items():
            total=float(np.square(x[mask]-grand).sum())
            input_energy=float(7*np.square(row[mask]).sum())
            option_energy=float(mask.sum()*np.square(option).sum())
            interaction_energy=float(np.square(interaction[mask]).sum())
            cross=float(2*np.sum(option*interaction[mask]))
            error=abs(total-input_energy-option_energy-interaction_energy-cross)
            scale=max(total,1.)
            assert error/scale<1e-11
            if phase=='B':assert abs(cross)/scale<1e-11
            within=float(np.square(x[mask]-x[mask].mean(1,keepdims=True)).sum());within_scale=max(within,1e-300)
            records[phase]=dict(rows=int(mask.sum()),total_centered_energy=total,input_common_fraction=input_energy/scale,
                option_pattern_fraction=option_energy/scale,interaction_fraction=interaction_energy/scale,
                frozen_option_cross_fraction=cross/scale,identity_relative_error=error/scale,
                within_row_energy=within,option_fraction_within_row=option_energy/within_scale,
                interaction_fraction_within_row=interaction_energy/within_scale,cross_fraction_within_row=cross/within_scale,
                component_shape=list(shape[1:]))
        return records
    shared={'post_LN':anova(z.numpy())};records={};profiles={};outputs={};baseline_pre=baseline_hidden=baseline_logits=None
    parent_report=json.loads(pin(cfg['transport_result'],'31b2ba55eb7bbc622c523b6c53919cb91bde7bdd8758d9162c9e37d94fa3e1af'))
    for name,raw in arms.items():
        path=out/(name+'.safetensors');path.write_bytes(raw);actual=path.read_bytes();assert actual==raw
        pre,hidden,logits=physical(actual)
        if name=='original':
            baseline_pre,baseline_hidden,baseline_logits=pre.copy(),hidden.copy(),logits.copy()
            assert np.max(abs(logits.astype(float)-cached))<5e-5
        assert np.array_equal(pre[:,:,4:],baseline_pre[:,:,4:])
        assert np.array_equal(hidden[:,:,4:],baseline_hidden[:,:,4:])
        raw_probs=torch.softmax(torch.from_numpy(logits),dim=-1).numpy().astype(float)
        scalar=numerical_fit(raw_probs[B].tolist(),y[B],calibration)
        q=np.asarray([numerical_apply(scalar,row.tolist(),calibration)for row in raw_probs])
        raw_quality={phase:describe(raw_probs,y,mask,day)for phase,mask in masks.items()}
        cal_quality={phase:describe(q,y,mask,day)for phase,mask in masks.items()}
        if name in ADAPTERS:
            assert all(raw_quality[phase]==parent_report['models'][name+'_raw'][phase] for phase in masks)
            assert all(cal_quality[phase]==parent_report['models'][name+'_scalar'][phase] for phase in masks)
        records[name]=dict(adapter_sha256=SHA(actual),restored_factors=restorations.get(name,[]),
            raw=raw_quality,B200_scalar=cal_quality,scalar_weight=scalar['model_weight'],
            representation={'pre_GELU':anova(pre),'GELU_hidden':anova(hidden),'logits':anova(logits)},
            unchanged_764_hidden_channels_exact=True,
            changed_first4_hidden_values=int(np.count_nonzero(hidden[:,:,:4]!=baseline_hidden[:,:,:4])),
            baseline_centered_logit_max_abs=float(np.max(abs((logits-logits.mean(1,keepdims=True))-(baseline_logits-baseline_logits.mean(1,keepdims=True))))))
        profiles[name]=scalar;outputs[name+'_raw']=raw_probs;outputs[name+'_scalar']=q
        path.write_bytes(source);assert path.read_bytes()==source
    pre,hidden,logits=physical(source)
    assert np.array_equal(pre,baseline_pre)and np.array_equal(hidden,baseline_hidden)and np.array_equal(logits,baseline_logits)
    assert all(SHA(Path(cfg['models'][name]).read_bytes())==sha for name,sha in ADAPTERS.items())
    assert SHA((out/'arms.private.json').read_bytes())==SHA(frozen_raw)
    profile_raw=canonical(profiles);(out/'profiles.private.json').write_bytes(profile_raw)
    np.savez(out/'outputs.private.npz',ix=labels['ix'],**outputs)
    result=dict(schema='hepta.wsp.circuit-factor-ablation.v1',complete=True,
        source_adapter_sha256=ADAPTERS['original'],source_base_sha256=BASE,source_model_sha256=MODEL_SOURCE,
        source_transport_result_sha256='31b2ba55eb7bbc622c523b6c53919cb91bde7bdd8758d9162c9e37d94fa3e1af',
        frozen_arm_sha256=SHA(frozen_raw),profiles_private_sha256=SHA(profile_raw),private_outputs_sha256=SHA((out/'outputs.private.npz').read_bytes()),
        rows=935,actual_price_scorer_from_bound_post_LN_cache=True,fresh_encoder_rerun=False,
        original_32_profile_contract_exact=True,existing_four_quality_tables_exact=True,
        no_neural_gradient=True,no_hyperparameter_search=True,new_model_selection=False,
        C_F_are_reused_history=True,production_eligible=False,
        decomposition='B224 fixed grand/option means; per-input option mean removes common score shift; exact two-way decomposition, with cross term reported for C/F.',
        interpretation='Energy decomposition diagnoses variation, not label mutual information or a proof of market predictability.',
        shared_representations=shared,arms=records,isolated_file_restores_exact=True,
        in_memory_scorer_restore_exact=True,source_files_unchanged=True,
        seconds=time.monotonic()-start,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    raw=(json.dumps(result,indent=2,allow_nan=False)+'\n').encode();(out/'result.json').write_bytes(raw)
    print('RESULT',SHA(raw),base64.b64encode(zlib.compress(raw,9)).decode(),flush=True)

if __name__=='__main__':main()
