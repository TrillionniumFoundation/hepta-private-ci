"""Post-run diagnostics for a frozen sample-conditioned readout experiment.

The main protocol and its C choice are immutable. This script reconstructs the
same bound B matrix/SVD, verifies candidate identities, and adds descriptive
controls. It never selects a new model from F. Raw tensors and adapter images
stay in the source-host output directory.
"""
import os,sys,json,hashlib,time,types,resource
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='2',MKL_NUM_THREADS='2')
os.umask(0o077)
import numpy as np
from scipy.linalg import svd
from scipy.special import logsumexp
from scipy.sparse.linalg import cg,LinearOperator

SOURCE_SHA='d6bcc8b7b3ac30553b6487899aac2131d03b3a3f9302fc6ac1e024800d35c928'
MAIN_SHA='6e01d83deff78ce05a6f70535bcaa9ea1210d639641175f94d587fab73f2cf4e'
ALPHA=.5
CG_RTOL=5e-13
KKT_RELATIVE_LIMIT=1e-10
CG_MAXITER=8192
SHA=lambda b:hashlib.sha256(b).hexdigest()

def report(z,y,mask,day):
    valid=mask&(y>=0);v=z[valid].astype(float);yy=y[valid];dates=day[valid]
    lp=v-logsumexp(v,axis=1)[:,None];prob=np.exp(lp);pred=v.argmax(1)
    loss=-lp[np.arange(len(v)),yy];brier=((prob-np.eye(7)[yy])**2).sum(1)
    def counts(p):return np.bincount(p,minlength=7).tolist()
    def confusion(a,b):
        out=np.zeros((7,7),dtype=int);np.add.at(out,(a,b),1);return out.tolist()
    daily=[]
    for d in np.unique(dates):
        ix=dates==d
        daily.append(dict(date=str(d),n=int(ix.sum()),hits=int((pred[ix]==yy[ix]).sum()),
            nll_sum=float(loss[ix].sum()),nll_mean=float(loss[ix].mean()),
            brier_sum=float(brier[ix].sum()),brier_mean=float(brier[ix].mean()),
            true_counts=counts(yy[ix]),prediction_counts=counts(pred[ix]),
            confusion_true_rows_predicted_columns=confusion(yy[ix],pred[ix])))
    return dict(input_rows=int(mask.sum()),valid_labels=len(v),missing_labels=int((mask&(y<0)).sum()),
        hits=int((pred==yy).sum()),accuracy=float((pred==yy).mean()),
        nll_row=float(loss.mean()),nll_day=float(np.mean([d['nll_mean']for d in daily])),
        brier=float(brier.mean()),true_counts=counts(yy),prediction_counts_valid=counts(pred),
        prediction_counts_all_inputs=counts(z[mask].argmax(1)),
        confusion_true_rows_predicted_columns=confusion(yy,pred),daily=daily)

def same_metrics(found,expected):
    assert found['valid_labels']==expected['n'] and found['hits']==expected['hits']
    for name in ['nll_row','nll_day','brier']:
        assert np.isclose(found[name],expected[name],rtol=1e-11,atol=1e-12),(name,found[name],expected[name])

def main():
    started=time.monotonic();request=json.load(sys.stdin);cfg=request['cfg']
    assert SHA(request['frozen_source'].encode())==SOURCE_SHA
    source_module=types.ModuleType('fullridge_frozen')
    exec(compile(request['frozen_source'],'frozen_fullridge_run.py','exec'),source_module.__dict__)
    m=source_module
    main_bytes=(Path(cfg['output'])/'result.json').read_bytes();assert SHA(main_bytes)==MAIN_SHA
    main_result=json.loads(main_bytes);assert main_result['complete'] and main_result['selection_frozen_before_F']
    output=Path(request['output']);output.mkdir(parents=True,exist_ok=False,mode=0o700)
    private_dir=output/'candidates';private_dir.mkdir(mode=0o700)
    source,h,cached,labels,blocks=m.inputs(cfg);assert blocks==main_result['block_sha256']
    w,bias=m.read_base(cfg['base'])
    olda=m.tensor(source,'model.scorer.3.A').reshape(-1).astype(float)
    scalar=float(m.tensor(source,'model.scorer.3.B')[0,0])
    offset=8+int.from_bytes(source[:8],'little')
    meta=json.loads(source[8:offset]);offset+=meta['model.scorer.3.A']['data_offsets'][0]
    assert offset==6912
    fixed=(m.lanes(h,w)+bias).astype('float32')
    forward=lambda a:(fixed+m.lanes(h,a)*np.float32(scalar)).reshape(935,7)
    original=forward(olda);y=labels['y'][:,0].astype(int);part=labels['part'];day=labels['day']
    B=(part=='B')&(y>=0);C=part=='C';F=part=='F';assert B.sum()==200
    shared_dates=np.intersect1d(np.unique(day[C]),np.unique(day[F]))
    masks=dict(B=B,C=C,F=F,F_later=F&~np.isin(day,shared_dates))
    candidate_records={r['id']:r for r in main_result['candidates']}
    baseline=dict(id='original',C=main_result['baseline']['C'],radius=0.,margin=0.)
    selected=min([baseline]+main_result['candidates'],key=lambda r:(r['C']['nll_day'],r['radius'],r['margin']))['id']
    assert selected==main_result['C_selected']
    evaluation_ids=sorted(set([selected,'m1_r2','m4_r2'])-{'original'})
    assert evaluation_ids==sorted(main_result['gradient'])
    active=h[B].astype(float);X3=active-active.mean(1,keepdims=True);X=X3.reshape(-1,768)
    tic=time.monotonic();u,s,vt=svd(X,full_matrices=False,check_finite=True,lapack_driver='gesdd')
    rank=int((s>np.finfo(float).eps*max(X.shape)*s[0]).sum());u,s,vt=u[:,:rank],s[:rank],vt[:rank]
    svd_seconds=time.monotonic()-tic
    old_s=np.array(main_result['singular_values'])
    assert rank==main_result['design_rank'] and old_s.shape==s.shape
    assert np.allclose(s,old_s,rtol=1e-12,atol=1e-13)
    original_effective=w.astype(float)+scalar*olda;original_norm=float(np.linalg.norm(original_effective))
    assert original_norm>0
    state_fraction=float(np.linalg.norm(X3-X3.mean(0))/np.linalg.norm(X3))
    assert np.isclose(state_fraction,main_result['state_centered_energy_fraction'],atol=1e-14)
    result=dict(schema='hepta.wsp.fullridge-derived.v1',main_source_sha256=SOURCE_SHA,main_result_sha256=MAIN_SHA,
        C_selected_unchanged=selected,no_new_F_selection=True,archive_is_retrospective=True,
        source_adapter_sha256=m.ADAPTER,base_sha256=m.BASE,source_npz_sha256=m.SETTLED,
        original_effective_row_norm=original_norm,original_lora_row_norm=float(np.linalg.norm(scalar*olda)),
        effective_norm_definition='Euclidean norm of W32 + B32*A32 evaluated in F64; physical forward retains unmerged F32 factors.',
        shared_C_F_dates=[str(d)for d in shared_dates],
        F_rows_excluded_from_later=int((F&np.isin(day,shared_dates)).sum()),
        svd=dict(rebuilt_from_same_B_only_inputs=True,main_did_not_save_factors=True,
            rank=rank,shape=list(X.shape),reconstruction_seconds=svd_seconds,
            singular_value_max_abs=float(np.max(abs(s-old_s))),
            exact_singular_spectrum=bool(np.array_equal(s,old_s)),
            within_state_variation_norm_fraction=state_fraction,
            within_state_variation_energy_fraction=state_fraction**2,
            zero_columns=int(np.all(X==0,axis=0).sum())),
        lower_bounds={},direct={},pgd4096={},converged_normal_equations={},models={},candidate_identities={})
    result['models']['original']={p:report(original,y,mask,day)for p,mask in masks.items()}
    same_metrics(result['models']['original']['B'],main_result['baseline']['B'])
    same_metrics(result['models']['original']['C'],main_result['baseline']['C'])
    same_metrics(result['models']['original']['F'],main_result['test']['original'])
    counts=np.bincount(y[B],minlength=7);prior=(counts+ALPHA)/(len(y[B])+7*ALPHA)
    prior_z=np.broadcast_to(np.log(prior),(935,7))
    result['jeffreys_prior']=dict(alpha=ALPHA,B_counts=counts.tolist(),probabilities=prior.tolist(),
        mode=int(prior.argmax()),fit_uses='B labels only; alpha fixed before these diagnostics; no C/F tuning')
    result['models']['jeffreys_prior']={p:report(prior_z,y,mask,day)for p,mask in masks.items()}
    targets={};coordinates={};deltas={};arrays={};private_identities={}
    def image_for(a):
        image=bytearray(source);image[offset:offset+3072]=np.asarray(a,dtype='<f4').tobytes()
        assert image[:offset]==source[:offset] and image[offset+3072:]==source[offset+3072:]
        return bytes(image)
    def identity(key,a,persist):
        image=image_for(a);effective=scalar*(a.astype(float)-olda)
        item=dict(sha256=SHA(image),changed_f32_words=int((a.astype(float)!=olda).sum()),
            effective_delta_norm=float(np.linalg.norm(effective)),
            effective_delta_relative_original_row=float(np.linalg.norm(effective))/original_norm,
            resulting_effective_row_norm=float(np.linalg.norm(w.astype(float)+scalar*a.astype(float))))
        if persist:
            path=private_dir/(key+'.safetensors');path.write_bytes(image);assert SHA(path.read_bytes())==item['sha256']
            private_identities[key]=dict(path=str(path),**item)
        return item,effective
    def decomposition(delta,target):
        residual=(X@delta-target).reshape(-1,7);mean=residual.mean(0);between=200*float(mean@mean)
        within=float(np.square(residual-mean).sum());full=float(np.square(residual).sum())
        assert abs(full-between-within)<=1e-10*max(1.,full)
        return dict(total_sse=full,class_mean_sse=between,within_class_state_sse=within,
                    identity_abs_error=abs(full-between-within))
    for margin in m.MARGINS:
        target=(margin*(np.eye(7)[y[B]]-1/7)-(original[B]-original[B].mean(1,keepdims=True))).ravel()
        projected=u@(u.T@target);unrepresentable=target-projected
        sse=float(unrepresentable@unrepresentable);total=float(target@target)
        targets[margin]=target
        lower=dict(target_sse=total,unconstrained_minimum_sse=sse,
            unconstrained_minimum_mse=sse/len(target),unrepresentable_fraction=sse/total,
            target_F32_centering_common_mode_sse=float(7*np.square(target.reshape(-1,7).mean(1)).sum()),
            projection_orthogonality_norm=float(np.linalg.norm(X.T@unrepresentable)),
            baseline_decomposition=decomposition(np.zeros(768),target))
        result['lower_bounds'][f'm{margin:g}']=lower
        coef=s*(u.T@target)
        for radius in m.RADII:
            key=f'm{margin:g}_r{radius:g}';record=candidate_records[key];lam=record['ridge']
            coord=coef/(s*s+lam);delta=vt.T@coord
            a=(olda+delta/scalar).astype('<f4')
            ident,actual=identity('direct_'+key,a,key in evaluation_ids)
            assert ident['sha256']==record['candidate_sha256'],key
            assert ident['effective_delta_norm']<=radius,key
            assert np.isclose(ident['effective_delta_norm'],record['effective_norm'],rtol=1e-12,atol=1e-12)
            z=forward(a);fit=float(np.square(X@delta-target).mean())
            assert np.isclose(fit,record['fit_loss'],rtol=1e-11,atol=1e-12)
            coordinates[key]=coord;deltas[key]=delta;arrays[key]=a
            d=dict(identity=ident,radius=radius,nominal_slack=radius-ident['effective_delta_norm'],
                continuous_mse=fit,F32_effective_linear_mse=float(np.square(X@actual-target).mean()),
                delta_rounding_error_norm=float(np.linalg.norm(actual-delta)),
                lower_bound_mse=lower['unconstrained_minimum_mse'],
                radius_pass=True,main_candidate_sha_match=True)
            assert d['F32_effective_linear_mse']>=lower['unconstrained_minimum_mse']-1e-9
            if key in evaluation_ids:
                d['decomposition']=decomposition(actual,target)
                result['models']['direct_'+key]={p:report(z,y,mask,day)for p,mask in masks.items()}
                same_metrics(result['models']['direct_'+key]['C'],record['C'])
                same_metrics(result['models']['direct_'+key]['F'],main_result['test'][key])
            result['direct'][key]=d
            result['candidate_identities']['direct_'+key]=ident
    if selected!='original':
        selected_bytes=(Path(cfg['output'])/'selected_classification_only.safetensors').read_bytes()
        assert SHA(selected_bytes)==main_result['selected_adapter_sha256']==candidate_records[selected]['candidate_sha256']
        assert selected_bytes==image_for(arrays[selected])
        result['selected_saved_adapter_sha256']=SHA(selected_bytes)
    for key in evaluation_ids:
        record=candidate_records[key];margin=record['margin'];radius=record['radius'];target=targets[margin]
        coef=s*(u.T@target);v=np.zeros_like(coef);alpha=1.;momentum=v.copy();L=s[0]**2
        tic=time.monotonic()
        for _ in range(4096):
            nv=momentum-(s*s*momentum-coef)/L
            nv*=min(1.,radius*(1-1e-5)/max(float(np.linalg.norm(nv)),1e-300))
            na=(1+np.sqrt(1+4*alpha*alpha))/2;momentum=nv+(alpha-1)/na*(nv-v);v=nv;alpha=na
        delta=vt.T@v;a=(olda+delta/scalar).astype('<f4');pgd_seconds=time.monotonic()-tic
        ident,actual=identity('pgd4096_'+key,a,True);old=main_result['gradient'][key]
        assert ident['effective_delta_norm']<=radius,key
        assert np.isclose(ident['effective_delta_norm'],old['effective_norm'],rtol=1e-12,atol=1e-12)
        fit=float(np.square(X@delta-target).mean())
        assert np.isclose(fit,old['fit_loss'],rtol=1e-11,atol=1e-12)
        z=forward(a);result['models']['pgd4096_'+key]={p:report(z,y,mask,day)for p,mask in masks.items()}
        same_metrics(result['models']['pgd4096_'+key]['C'],old['C'])
        same_metrics(result['models']['pgd4096_'+key]['F'],old['F'])
        result['pgd4096'][key]=dict(identity=ident,radius=radius,radius_pass=True,
            nominal_slack=radius-ident['effective_delta_norm'],continuous_mse=fit,
            F32_effective_linear_mse=float(np.square(X@actual-target).mean()),
            reconstructed_seconds=pgd_seconds,main_report_norm_matched=True)
        result['candidate_identities']['pgd4096_'+key]=ident
    tic=time.monotonic();gram=X.T@X;gram_seconds=time.monotonic()-tic
    result['cg_protocol']=dict(initialization='exact zero in original 768 coordinates; no analytic solution warm start',
        matrix='X.T X + lambda I',preconditioner='Jacobi diagonal only',rtol=CG_RTOL,
        KKT_relative_limit=KKT_RELATIVE_LIMIT,max_iterations=CG_MAXITER,
        dual_lambda='Already frozen secular multiplier shared from each corresponding direct candidate.',
        interpretation='Numerical verification of the same regularized normal equation; not an independently selected conventional training baseline.',
        shared_gram_seconds=gram_seconds,analytic_svd_not_used_as_cg_coordinates=True)
    for key in evaluation_ids:
        record=candidate_records[key];margin=record['margin'];radius=record['radius'];lam=record['ridge']
        assert lam>0
        target=targets[margin];rhs=X.T@target;rhs_norm=float(np.linalg.norm(rhs));iterations=[0]
        def count(_):iterations[0]+=1
        operator=LinearOperator((768,768),matvec=lambda x:gram@x+lam*x,dtype=float)
        diagonal=np.diag(gram)+lam
        preconditioner=LinearOperator((768,768),matvec=lambda x:x/diagonal,dtype=float)
        tic=time.monotonic()
        delta,info=cg(operator,rhs,x0=np.zeros(768),M=preconditioner,rtol=CG_RTOL,atol=0.,
                      maxiter=CG_MAXITER,callback=count)
        solve_seconds=time.monotonic()-tic
        kkt=X.T@(X@delta-target)+lam*delta;kkt_norm=float(np.linalg.norm(kkt))
        relative=kkt_norm/max(1.,rhs_norm)
        assert info==0 and relative<=KKT_RELATIVE_LIMIT,(key,info,relative)
        a=(olda+delta/scalar).astype('<f4');ident,actual=identity('converged_cg_'+key,a,True)
        assert ident['effective_delta_norm']<=radius,(key,ident)
        z=forward(a);direct_z=forward(arrays[key])
        result['models']['converged_cg_'+key]={p:report(z,y,mask,day)for p,mask in masks.items()}
        regularized_loss=.5*float(np.square(X@delta-target).sum())+.5*lam*float(delta@delta)
        direct_delta=deltas[key]
        regularized_direct=.5*float(np.square(X@direct_delta-target).sum())+.5*lam*float(direct_delta@direct_delta)
        result['converged_normal_equations'][key]=dict(identity=ident,radius=radius,radius_pass=True,
            iterations=iterations[0],info=int(info),seconds=solve_seconds,dual_lambda=lam,
            kkt_norm=kkt_norm,rhs_norm=rhs_norm,kkt_relative=relative,
            regularized_suboptimality_upper_bound=kkt_norm*kkt_norm/(2*lam),
            distance_to_exact_normal_equation_solution_upper_bound=kkt_norm/lam,
            continuous_mse=float(np.square(X@delta-target).mean()),
            F32_effective_linear_mse=float(np.square(X@actual-target).mean()),
            continuous_delta_difference_from_direct=float(np.linalg.norm(delta-direct_delta)),
            F32_delta_difference_from_direct=float(np.linalg.norm(actual-scalar*(arrays[key].astype(float)-olda))),
            regularized_loss_difference_from_direct=regularized_loss-regularized_direct,
            F32_logit_max_abs_difference=float(np.max(abs(z.astype(float)-direct_z))),
            F32_argmax_disagreements=int(np.count_nonzero(z.argmax(1)!=direct_z.argmax(1))))
        result['candidate_identities']['converged_cg_'+key]=ident
    (output/'candidate_identity.private.json').write_text(json.dumps(private_identities,indent=2)+'\n')
    assert SHA(Path(cfg['adapter']).read_bytes())==m.ADAPTER
    result.update(source_adapter_unchanged=True,seconds=time.monotonic()-started,
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,complete=True)
    (output/'derived_result.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,allow_nan=False),flush=True)

if __name__=='__main__':main()

