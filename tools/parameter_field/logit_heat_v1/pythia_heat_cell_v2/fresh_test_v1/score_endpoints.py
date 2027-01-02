"""Full-vocabulary scoring with exact sparse F32 endpoint storage, no fitting."""
import hashlib
import math
from pathlib import Path
import time
import numpy as np
from fixed_cell import sha


def log_probabilities(z):
    z = z.astype(np.float64)
    centered = z-np.max(z,axis=1,keepdims=True)
    return centered-np.log(np.sum(np.exp(centered),axis=1,keepdims=True))


def score(parent,hidden,labels,model,directory):
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    if (parent.shape!=(64,50304) or parent.dtype.str!='<f4' or hidden.shape!=(64,128)
            or labels.shape!=(64,) or labels.dtype.kind not in 'iu'
            or np.any(labels<0) or np.any(labels>=50304)):
        raise ValueError('fixed held-out shape/dtype/label domain')
    fields = {name:[] for name in ('parent_nll','candidate_nll','kl_parent_candidate','direction',
        'nll_change','parent_argmax','candidate_argmax','max_abs_logit_change','logit_change_range')}
    hashes = {'parent':hashlib.sha256(),'candidate':hashlib.sha256()}
    files,costs = [],[]
    for start in range(0,64,8):
        end = start+8
        p = parent[start:end]
        q = p.copy()
        residual,cost = model.evaluate(hidden[start:end])
        before = time.perf_counter()
        q[:,model.columns] += residual
        cost['addition_wall_seconds'] = time.perf_counter()-before
        if q.dtype.str!='<f4' or not np.isfinite(q).all():
            raise ValueError('actual saved-F32 endpoint')
        active = q[:,model.columns].copy()
        path = directory/('active_endpoint_%02d.npy'%(start//8))
        np.save(path,active,allow_pickle=False)
        reconstructed = p.copy()
        reconstructed[:,model.columns] = np.load(path,allow_pickle=False)
        if not np.array_equal(reconstructed,q):
            raise ValueError('exact active endpoint save/readback')
        files.append({'file':path.name,'bytes':path.stat().st_size,'sha256':sha(path),'start':start,'end':end})
        hashes['parent'].update(p.tobytes())
        hashes['candidate'].update(q.tobytes())
        before = time.perf_counter()
        lp,lq = log_probabilities(p),log_probabilities(q)
        probability = np.exp(lp)
        delta = q.astype(np.float64)-p.astype(np.float64)
        ys = labels[start:end]
        parent_nll,candidate_nll = -lp[np.arange(8),ys],-lq[np.arange(8),ys]
        kl = np.sum(probability*(lp-lq),axis=1)
        direction = np.sum(probability*delta,axis=1)-delta[np.arange(8),ys]
        values = {'parent_nll':parent_nll,'candidate_nll':candidate_nll,'kl_parent_candidate':kl,
                  'direction':direction,'nll_change':candidate_nll-parent_nll,'parent_argmax':np.argmax(p,axis=1),
                  'candidate_argmax':np.argmax(q,axis=1),'max_abs_logit_change':np.max(np.abs(delta),axis=1),
                  'logit_change_range':np.max(delta,axis=1)-np.min(delta,axis=1)}
        for name,value in values.items():
            fields[name].extend(value.tolist())
        cost['full_vocabulary_metrics_wall_seconds'] = time.perf_counter()-before
        costs.append(cost)
    return summarize(fields,labels,hashes,files,costs,directory)


def summarize(fields,labels,hashes,files,costs,directory):
    row = {name:np.asarray(value,dtype='<i8' if 'argmax' in name else '<f8') for name,value in fields.items()}
    row['labels'] = labels.astype('<i8')
    row['article_index'] = np.repeat(np.arange(32,dtype='<i8'),2)
    article = row['nll_change'].reshape(32,2).mean(axis=1)
    row['article_nll_change'] = article
    np.savez(directory/'ROWS.npz',**row)
    mean = lambda values:math.fsum(float(v) for v in values)/len(values)
    summary = {'rows':64,'articles':32,'parent_correct':int(np.sum(row['parent_argmax']==labels)),
        'candidate_correct':int(np.sum(row['candidate_argmax']==labels)),
        'parent_mean_nll':mean(row['parent_nll']),'candidate_mean_nll':mean(row['candidate_nll']),
        'mean_nll_change':mean(row['nll_change']),'mean_kl_parent_candidate':mean(row['kl_parent_candidate']),
        'mean_direction':mean(row['direction']),'worst_quarter_article_cvar':mean(sorted(article,reverse=True)[:8]),
        'endpoint_identity_max_abs_error':float(np.max(np.abs(row['nll_change']-row['kl_parent_candidate']-row['direction']))),
        'argmax_changes':int(np.sum(row['parent_argmax']!=row['candidate_argmax'])),
        'minimum_row_kl_including_roundoff':float(np.min(row['kl_parent_candidate'])),
        'full_endpoint_stream_hashes':{k:v.hexdigest() for k,v in hashes.items()},
        'full_endpoint_hash_layout':'consecutive row-major raw F32, 64 by50304',
        'saved_rows_sha256':sha(directory/'ROWS.npz'),'active_endpoint_files':files,'residual_cost':costs,
        'endpoint_storage':'shared full parent raw arrays; actual F32 candidate active values, exact scatter-readback verified',
        'vocabulary':50304}
    summary['predeclared_quality_gates'] = {'mean_nll_nonincrease':summary['mean_nll_change']<=0,
        'article_cvar_nonincrease':summary['worst_quarter_article_cvar']<=0,
        'mean_kl_at_most_0_01':summary['mean_kl_parent_candidate']<=0.01}
    return summary
