"""Pinned, isolated Hepta checkpoint covariance edits; no gradients.

Common-proxy and conditional-final objectives are distinguished explicitly.
All selection uses B/C; the historically reused F is evaluated afterwards.
Private weights, individual logits and moments remain on the source host.
"""
import ast, contextlib, gzip, hashlib, io, json, os, resource, sys, time
from pathlib import Path
from types import SimpleNamespace
os.environ.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
import numpy as np
import torch
from torch.nn import functional as F

PRICE_SOURCE = '222a6f3734964458d9421add6b5778502a804acca8504474dd10e55a3217bba0'
NEW = 'f586be7740388b7a4f793a7d2ec030ec9afbadc7bbee3c996961fa7704651cd7'
NEW_RESULT_RAW = 'c29975a8ccf1e6f5ec0611f5e872d2a167d7a31c34fb390f7c7cfcf3e6a84ff8'
STRENGTHS = (.1, .3, 1., 3., 10.)
METHODS = ('zero_guard', 'old_fixed_B', 'old_free_rank', 'old_naive_svd')
KEYS = {'A1': 'model.scorer.1.A', 'B1': 'model.scorer.1.B',
        'A3': 'model.scorer.3.A', 'B3': 'model.scorer.3.B'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@contextlib.contextmanager
def isolated_copy(path, image, source):
    """Restore our disposable trial even if decoding or forward evaluation fails."""
    try:
        path.write_bytes(image)
        written=path.read_bytes()
        assert written==image
        yield written
    finally:
        path.write_bytes(source)
        assert path.read_bytes()==source


def helpers(path):
    raw = Path(path).read_bytes()
    assert sha(raw) == PRICE_SOURCE
    tree = ast.parse(raw)
    keep = {'reader', 'quality'}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in keep]
    assert len(nodes) == 2
    env = dict(ast=ast, np=np, Path=Path, hashlib=hashlib, gzip=gzip, io=io,
               json=json, SimpleNamespace=SimpleNamespace,
               READER_SHA='d6bcc8b7b3ac30553b6487899aac2131d03b3a3f9302fc6ac1e024800d35c928')
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), env)
    return env['reader'], env['quality']


def objective(w, new, old, cn, cg, s, mu):
    dn, dg = w-new, w-old
    n = float(np.sum((dn @ cn)*dn))
    g = float(np.sum((dg @ cg)*dg))
    r = float(np.sum(dg*dg))
    return dict(new=n, guard=g, displacement=r, total=n+s*g+mu*r)


def uncentered(x):
    a = np.asarray(x, dtype=float).reshape(-1, 768)
    return a.T @ a / len(a)


def factor(w, rank):
    u, v, vt = np.linalg.svd(w, full_matrices=False)
    root = np.sqrt(v[:rank])
    return u[:, :rank]*root, root[:, None]*vt[:rank]


def solve_layers(old, new, cn, cg, s, rank):
    bo, ao = old; bn, an = new
    wo, wn = bo@ao, bn@an
    mu = .001*float(np.trace(cg))/768
    assert mu > 0, 'UNAVAILABLE_ZERO_GUARD_TRACE'
    system = cn+s*cg+mu*np.eye(768)
    chol = np.linalg.cholesky(system)
    def right_solve(n):
        t = np.linalg.solve(chol, n.T).T
        return np.linalg.solve(chol.T, t.T).T, t
    num = wn@cn+wo@(s*cg+mu*np.eye(768))
    dense, target = right_solve(num)
    u, singular, vt = np.linalg.svd(target, full_matrices=False)
    root = np.sqrt(singular[:rank])
    br = u[:, :rank]*root
    ar = np.linalg.solve(chol.T, (root[:, None]*vt[:rank]).T).T
    af = np.linalg.lstsq(bn, dense, rcond=1.e-12)[0]
    az, _ = right_solve(an@cn)
    bs, ass = factor(dense, rank)
    result = dict(zero_guard=(bn.copy(), az), old_fixed_B=(bn.copy(), af),
                  old_free_rank=(br, ar), old_naive_svd=(bs, ass))
    residual = float(np.linalg.norm(dense@system-num))
    assert residual/(1.+np.linalg.norm(num)) < 1.e-9
    dense_j = objective(dense, wn, wo, cn, cg, s, mu)['total']
    info = dict(mu=mu, new_trace=float(np.trace(cn)), guard_trace=float(np.trace(cg)),
                dense_objective=dense_j, rank_floor=dense_j+float(np.sum(singular[rank:]**2)),
                tail_energy=float(np.sum(singular[rank:]**2)), normal_residual_estimate=residual,
                error_upper_from_residual_estimate=residual**2/mu, methods={})
    for name, (b, a) in result.items():
        w = b@a
        info['methods'][name] = dict(common_old_target=objective(w, wn, wo, cn, cg, s, mu),
                                    zero_target=objective(w, wn, np.zeros_like(wo), cn, cg, s, mu))
    assert info['methods']['old_free_rank']['common_old_target']['total'] <= info['methods']['old_fixed_B']['common_old_target']['total']+1.e-8*(1.+abs(dense_j))
    assert info['methods']['old_free_rank']['common_old_target']['total'] <= info['methods']['old_naive_svd']['common_old_target']['total']+1.e-8*(1.+abs(dense_j))
    if rank == 1 and wn.shape[0] == 1:
        info['scalar_fixed_free_row_max_abs'] = float(np.max(np.abs(bn@af-br@ar)))
        assert info['scalar_fixed_free_row_max_abs'] < 1.e-8
    return result, info


def main():
    tic = time.monotonic()
    torch.set_num_threads(2); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_grad_enabled(False)
    cfg = json.load(sys.stdin)
    outdir = Path(cfg['output']); outdir.mkdir(parents=True, exist_ok=True)
    reader, quality = helpers(cfg['price_source'])
    R = reader(cfg['reader'])
    source, oldh, cached, lab, blocks = R.inputs(cfg)
    incoming = R.pinned(cfg['new_adapter'], NEW)
    assert len(source) == len(incoming) == 9988
    offset = 8+int.from_bytes(source[:8], 'little')
    assert offset == 472 and source[:offset] == incoming[:offset]
    meta = json.loads(source[8:offset])
    assert source[offset:offset+264] == incoming[offset:offset+264], 'ACT changed'
    w3, b3 = R.read_base(cfg['base'])
    with Path(cfg['base']).open('rb') as f:
        n = int.from_bytes(f.read(8), 'little'); bm = json.loads(f.read(n)); base = {}
        for name, shape in [('scorer.1.weight', (768, 768)), ('scorer.1.bias', (768,))]:
            q = bm[name]; assert tuple(q['shape']) == shape
            lo, hi = q['data_offsets']; f.seek(8+n+lo)
            base[name] = np.frombuffer(f.read(hi-lo), dtype={'F16':'<f2', 'F32':'<f4'}[q['dtype']]).astype('float32').reshape(shape)
    rows=[]; zi=0; cache=Path(cfg['cache'])
    for directory, digest in [(cache, 'f4d4724c28bb2a3e4af53b7e4ff44af027df5718252a2eaaba190ff235bb53ea'),
                              (cache/'merged', '3620228dfce035b4881ad0cdd42f300d9dc8f44ab41ffd104d7e331d80cab175')]:
        panel = json.loads(gzip.decompress(R.pinned(directory/'panel1248.gz', digest)))
        for name, dig in panel['blocks']:
            assert dig == blocks[zi]; zi += 1
            with np.load(io.BytesIO(R.pinned(directory/name, dig)), allow_pickle=False) as block:
                rows.extend((int(i), z.copy()) for i, z in zip(block['ix'], block['Z'], strict=True))
    rows.sort(key=lambda v:v[0])
    assert np.array_equal(np.array([i for i, _ in rows]), lab['ix'])
    x = torch.from_numpy(np.stack([z for _, z in rows]).astype('float32')); del rows
    pre = F.linear(x, torch.from_numpy(base['scorer.1.weight']), torch.from_numpy(base['scorer.1.bias']))
    rest = F.gelu(pre[:, :, 4:], approximate='none'); del base
    wbase, bias = torch.from_numpy(w3.reshape(1, 768)), torch.tensor([b3])
    def decode(raw):
        return {k:torch.from_numpy(R.tensor(raw, v)) for k, v in KEYS.items()}
    def hidden(params, ids):
        first = F.gelu(pre[ids, :, :4]+F.linear(F.linear(x[ids], params['A1']), params['B1']), approximate='none')
        return torch.cat([first, rest[ids]], dim=-1)
    def predict(params, ids):
        h = hidden(params, ids)
        return (F.linear(h, wbase, bias)+F.linear(F.linear(h, params['A3']), params['B3'])).reshape(-1, 7).numpy()
    old, new = decode(source), decode(incoming)
    y, day, part = lab['y'][:, 0].astype(int), lab['day'], lab['part']
    B=(part=='B')&(y>=0); C=part=='C'; test=part=='F'
    assert B.sum()==200 and (C&(y>=0)).sum()==208
    bc=B|C; ids=torch.from_numpy(np.flatnonzero(bc)); bid=torch.from_numpy(np.flatnonzero(B))
    zo=np.full((935, 7), np.nan, dtype='float32'); zn=zo.copy()
    zo[bc]=predict(old, ids); zn[bc]=predict(new, ids)
    parity=float(np.abs(zo[bc].astype(float)-cached[bc]).max()); assert parity<5.e-5
    previous=json.loads(R.pinned(cfg['new_result'], NEW_RESULT_RAW))
    selected=next(q for q in previous['candidates'] if q['id']==previous['C_selected'])
    assert selected['candidate_sha256']==NEW
    for mask, name in [(B, 'B'), (C, 'C')]:
        got=quality(zn, y, mask, day); expected=selected[name]
        assert got['hits']==expected['hits'] and abs(got['nll_day']-expected['nll_day'])<1.e-10
    guard=B&(zo.argmax(1)==y); fit=B&~guard
    assert guard.sum()==8 and fit.sum()==192
    g_local=guard[B]; n_local=fit[B]
    # All seven options are retained, with each group's own normalization.
    stats={1:(uncentered(x[fit].numpy()), uncentered(x[guard].numpy())),
           3:(uncentered(oldh[fit]), uncentered(oldh[guard]))}
    oldprod={j:old['B'+str(j)].numpy().astype(float)@old['A'+str(j)].numpy().astype(float) for j in (1,3)}
    newprod={j:new['B'+str(j)].numpy().astype(float)@new['A'+str(j)].numpy().astype(float) for j in (1,3)}
    out=dict(schema='hepta.wsp.alter-checkpoint.v1', complete=False,
             source_sha256=R.ADAPTER, new_sha256=NEW, base_sha256=R.BASE,
             new_result_raw_sha256=NEW_RESULT_RAW,
             settlement_sha256=R.SETTLED, block_sha256=blocks,
             source_parity_max_abs=parity, new_BC_parity=True, effective_lora_scale=1,
             guard_rows=int(guard.sum()), new_rows=int(fit.sum()), options=7,
             group_row_weight_ratio_at_s1=24,
             B_group_sha256=sha(np.stack([lab['ix'][B], g_local.astype(int)], axis=1).astype('<i8').tobytes()),
             F_is_reused_history=True, production_eligible=False,
             numpy=np.__version__, torch=torch.__version__, methods=METHODS,
             strengths=STRENGTHS, layer_solutions=[], candidates=[],
             common_proxy_note='Source H is held fixed; it is not a candidate-dependent final-layer activation.',
             conditional_note='Each fixed first layer has its own centered moments and positive ridge; no common-statistics Pareto-path claim.')
    images={}; records=[]
    def write(params):
        image=bytearray(source)
        for k, name in KEYS.items():
            lo, hi=meta[name]['data_offsets']; v=np.asarray(params[k], dtype='<f4')
            assert v.shape==tuple(meta[name]['shape']) and np.isfinite(v).all()
            assert len(v.tobytes())==hi-lo
            image[offset+lo:offset+hi]=v.tobytes()
        assert image[:offset+264]==source[:offset+264]
        return bytes(image)
    def add(name, family, image, extra=None):
        path=outdir/'trial.safetensors'
        with isolated_copy(path,image,source) as written:
            params=decode(written)
            z=np.full((935,7),np.nan,dtype='float32'); z[bc]=predict(params, ids)
            valid=bool(np.isfinite(z[bc]).all() and np.abs(z[bc]).max()<4096)
            displacement=float(np.sqrt(sum(np.square(params['B'+str(j)].numpy().astype(float)@params['A'+str(j)].numpy().astype(float)-oldprod[j]).sum() for j in (1,3))))
            rec=dict(id=name,family=family,candidate_sha256=sha(written),admissible=valid,
                     old_displacement=displacement,guard_correct=int((z[guard].argmax(1)==y[guard]).sum()),
                     B=quality(z,y,B,day),C=quality(z,y,C,day),
                     changed_from_source=int(np.count_nonzero(np.frombuffer(written[offset:],'<f4')!=np.frombuffer(source[offset:],'<f4'))))
            rec['physical_teacher_response']={}
            for group,mask,teacher in [('new',fit,zn),('guard',guard,zo)]:
                diff=z[mask].astype(float)-teacher[mask].astype(float)
                diff-=diff.mean(1,keepdims=True)
                mse=float(np.mean(diff*diff))
                def log_prob(q):
                    q=q.astype(float)-q.max(1,keepdims=True)
                    return q-np.log(np.exp(q).sum(1,keepdims=True))
                lp,lq=log_prob(teacher[mask]),log_prob(z[mask])
                kl=float(np.mean(np.sum(np.exp(lp)*(lp-lq),axis=1)))
                upper=7*mse/4
                assert kl<=upper+1.e-10*(1+upper)
                rec['physical_teacher_response'][group]=dict(option_mse=mse,teacher_KL=kl,
                    teacher_KL_upper=upper,hard_label_CE_change_upper=float(np.sqrt(14*mse)))
            if extra:rec.update(extra)
        rec['restored_sha256']=sha(path.read_bytes()); records.append(rec);images[name]=written
        return rec
    add('original','control',source);add('new','control',incoming)
    solutions={}
    for s in STRENGTHS:
        for j, rank in ((1,2),(3,1)):
            oldpair=tuple(old[k+str(j)].numpy().astype(float) for k in ('B','A'))
            newpair=tuple(new[k+str(j)].numpy().astype(float) for k in ('B','A'))
            cn,cg=stats[j]
            result, info=solve_layers(oldpair,newpair,cn,cg,s,rank)
            solutions[(s,j)]=result
            out['layer_solutions'].append(dict(strength=s,layer=j,**info))
        for method in METHODS:
            for scope in ('both','first','final'):
                params={k:v.numpy().copy() for k,v in new.items()}
                for j in ((1,3) if scope=='both' else (1,) if scope=='first' else (3,)):
                    b,a=solutions[(s,j)][method];params['B'+str(j)]=b;params['A'+str(j)]=a
                image=write(params);physical=decode(image)
                common={}
                for j in (1,3):
                    d=physical['B'+str(j)].numpy().astype(float)@physical['A'+str(j)].numpy().astype(float)
                    cn,cg=stats[j];mu=.001*float(np.trace(cg))/768
                    common[str(j)]=objective(d,newprod[j],oldprod[j],cn,cg,s,mu)
                add(f'{method}_{scope}_s{s:g}',method,image,dict(strength=s,scope=scope,decoded_factor_common_proxy=common))
        out['candidates']=records
        (outdir/'partial.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    # Condition on each already frozen first layer and solve the real final-input proxy.
    for family in ('conditional_rank_first','conditional_new_first'):
        for s in STRENGTHS:
            params={k:v.numpy().copy() for k,v in new.items()}
            if family=='conditional_rank_first':
                b,a=solutions[(s,1)]['old_free_rank'];params['B1']=b;params['A1']=a
            preliminary=decode(write(params))
            hh=hidden(preliminary,bid).numpy().astype(float)
            hc=hh-hh.mean(1,keepdims=True)
            cn,cg=uncentered(hc[n_local]),uncentered(hc[g_local])
            mu=.001*float(np.trace(cg))/768
            assert mu>0,'UNAVAILABLE_CENTERED_ZERO_GUARD_TRACE'
            base_logits=hh@w3.astype(float)
            rn=zn[B].astype(float)-base_logits;rg=zo[B].astype(float)-base_logits
            rn-=rn.mean(1,keepdims=True);rg-=rg.mean(1,keepdims=True)
            xn,xg=hc[n_local].reshape(-1,768),hc[g_local].reshape(-1,768)
            yn,yg=rn[n_local].reshape(-1),rg[g_local].reshape(-1)
            system=cn+s*cg+mu*np.eye(768)
            numerator=yn@xn/len(xn)+s*(yg@xg/len(xg))+mu*oldprod[3][0]
            chol=np.linalg.cholesky(system)
            row=np.linalg.solve(chol.T,np.linalg.solve(chol,numerator))
            residual=float(np.linalg.norm(row@system-numerator))
            assert residual/(1.+np.linalg.norm(numerator))<1.e-9
            # Use the nonzero new scalar for ABI-preserving rank-one encoding.
            scalar=float(new['B3'][0,0]);assert abs(scalar)>1.e-12
            params['A3']=(row/scalar).reshape(1,768)
            image=write(params);physical=decode(image)
            prow=(physical['B3'].numpy().astype(float)@physical['A3'].numpy().astype(float))[0]
            def terms(r):
                n=float(np.mean((xn@r-yn)**2));g=float(np.mean((xg@r-yg)**2))
                ridge=float(np.square(r-oldprod[3][0]).sum())
                return dict(new=n,guard=g,displacement=ridge,total=n+s*g+mu*ridge)
            pr=terms(prow);opt=terms(row)
            extra=dict(strength=s,scope='both' if family=='conditional_rank_first' else 'final',
                       conditional=dict(mu=mu,centered=True,normal_residual_estimate=residual,
                           error_upper_from_residual_estimate=residual**2/mu,continuous=opt,decoded_factor_real_proxy=pr,
                           parameter_quantization_real_proxy_gap=pr['total']-opt['total'],
                           expected_rounding_gap=float((prow-row)@system@(prow-row)),
                           residual_cross_term=float(2*(prow-row)@(row@system-numerator)),
                           real_arithmetic_guard_teacher_KL_upper=7*pr['guard']/4,
                           real_arithmetic_new_teacher_KL_upper=7*pr['new']/4))
            assert abs(extra['conditional']['parameter_quantization_real_proxy_gap']-extra['conditional']['expected_rounding_gap']-extra['conditional']['residual_cross_term'])<1.e-7*(1+abs(opt['total']))
            add(f'{family}_s{s:g}',family,image,extra)
    assert len(records)==72
    def choose(pool,protect=False):
        valid=[q for q in pool if q['admissible'] and (not protect or q['guard_correct']==8)]
        return min(valid,key=lambda q:(q['C']['nll_day'],q['old_displacement'],q['id']))['id']
    selections={}
    families=METHODS+('conditional_rank_first','conditional_new_first')
    for family in ('all',)+families:
        pool=[q for q in records if family=='all' or q['family'] in ('control',family)]
        selections[family]=dict(C=choose(pool),C_guard_preserving=choose(pool,True))
    out.update(selection_frozen_before_F=True,selections=selections,candidates=records)
    # Durable selection record is committed before any candidate F forward.
    selection_body=json.dumps(out,sort_keys=True,allow_nan=False).encode()
    (outdir/'selection.json').write_bytes(selection_body)
    out['selection_sha256']=sha(selection_body)
    (outdir/'selected.safetensors').write_bytes(images[selections['all']['C']])
    (outdir/'selected_guard.safetensors').write_bytes(images[selections['all']['C_guard_preserving']])
    eval_names={'original','new'}
    for q in selections.values():eval_names.update(q.values())
    eval_names.update(f'{method}_both_s1' for method in METHODS)
    eval_names.update(f'{family}_s1' for family in families if family.startswith('conditional'))
    fi=torch.from_numpy(np.flatnonzero(test)); later=test&(day>max(day[C].tolist()))
    out['test']={}
    for name in sorted(eval_names):
        z=np.full((935,7),np.nan,dtype='float32');z[test]=predict(decode(images[name]),fi)
        finite=bool(np.isfinite(z[test]).all());within=bool(finite and np.abs(z[test]).max()<4096)
        out['test'][name]=dict(domain_valid=within,used_for_selection=False,
                              F=quality(z,y,test,day) if within else None,
                              F_later=quality(z,y,later,day) if within else None)
    counts=np.bincount(y[B],minlength=7);prob=(counts+.5)/(B.sum()+3.5)
    prior=np.broadcast_to(np.log(prob),(935,7))
    out['fixed_B_prior']={k:quality(prior,y,m,day) for k,m in [('B',B),('C',C),('F',test),('F_later',later)]}
    assert R.sha(Path(cfg['adapter']).read_bytes())==R.ADAPTER
    assert R.sha(Path(cfg['new_adapter']).read_bytes())==NEW
    out.update(complete=True,source_unchanged=True,new_unchanged=True,
               seconds=time.monotonic()-tic,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
               limitation='Conditional single-layer quadratic optima and reused-history classification only. No gradient-free creation of the trained teacher, joint nonlinear global optimum or trading adoption.')
    text=json.dumps(out,indent=2,allow_nan=False)+'\n';(outdir/'result.json').write_text(text)
    print(json.dumps(dict(complete=True,seconds=out['seconds'],selections=selections,result_sha256=sha(text.encode())),allow_nan=False),flush=True)


if __name__=='__main__':
    main()
