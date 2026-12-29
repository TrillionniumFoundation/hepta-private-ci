"""SVD geometry, analytic minimum-norm updates and executable direct controls."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
import argparse
import json
from pathlib import Path
import resource
from time import perf_counter
import numpy as np
import scipy
from scipy.linalg import svd, qr, solve_triangular

from probes import (digest,check,Q,verified_model,sha,verify,make,SIZES,LADDER,ANCHORS,N,
                    active,HERE,TOL)
from forward import FROZEN


def errors(delta,y,groups,end):
    windows=dict(anchors=(0,ANCHORS),changed=(ANCHORS,ANCHORS+8),
                 old_pairs=(ANCHORS+8,end),constrained=(0,end),
                 **groups)
    if end<ANCHORS+N:
        windows['unused_pairs']=(end,ANCHORS+N)
    out={}
    d=np.abs(delta.astype('d')-y)
    for key,(a,b) in windows.items():
        z=d[a:b]
        out[key]=dict(max=float(z.max()),mae=float(z.mean()),
                      rows_over=int(np.count_nonzero(z.max(axis=1)>TOL)),n=b-a)
    return out


def fixed(h,w):
    # Equivalent to the HIA order with an appended constant coordinate.
    if max(abs(w).max(),abs(h).max())>8:
        return None,'field_range'
    x=np.rint(h.astype('d')*Q).astype('<i8')
    a=np.rint(w.astype('d')*Q).astype('<i8')
    if int(abs(x).max())*int(abs(a).sum(axis=1).max())>=2**63:
        return None,'accumulator_bound'
    raw=x@a.T
    q=np.sign(raw)*(abs(raw)//Q)
    if abs(q).max()>8*Q:
        return None,'score_range'
    return q,None


def sparse(x):
    # Keys are exact event bytes. Values follow analytically, not from outputs.
    table={}
    base=np.zeros((3,32),'f')
    base[:,4:8]=.5
    base[:,16:20]=1
    for (t,j),(u,k) in active:
        z=base.copy()
        z[t,j]=z[u,k]=1
        table[z.tobytes()]=(j-4,2.**(t-5))
    v=np.zeros((len(x),4),'f')
    for i,row in enumerate(x):
        hit=table.get(row.tobytes())
        if hit is not None:
            a,value=hit
            v[i,a]=value
    return v


def formula(x):
    return ((x[:,0,4:8]-np.float32(.5))/16+(x[:,1,4:8]-np.float32(.5))/8)*x[:,2,24:28]


def controls(x,y,groups,parent):
    metrics={}
    for method,fn in [('no_change',lambda _:np.zeros_like(parent)),
                      ('exact_sparse',sparse),('bilinear',formula)]:
        start=perf_counter()
        delta=fn(x)
        combined=(parent+delta)-parent
        sec=perf_counter()-start
        metrics[method]=dict(extra_s=sec,raw_max=float(abs(delta-y).max()),
            fp32=errors(combined,y,groups,ANCHORS+N))
    return metrics


def dual_bound(mat,goal,qi,r,coeff):
    # Construct a dual test Z for the complete stacked system in the actual
    # affine coordinates. Use its measured residual even for the null case.
    top=solve_triangular(r,-qi.T@(mat[ANCHORS:].T@coeff),lower=False)
    z=np.vstack((top,coeff))
    gain=float(np.sum(coeff*goal))
    l1=float(abs(z).sum())
    adj=float(np.linalg.norm(mat.T@z))
    e=max(0.,(gain-160*adj)/l1)
    return dict(pairing=gain,l1=l1,adj_norm=adj,max_error_lb_budget160=e,
                tolerance_norm_lb=None if not adj else max(0.,(gain-TOL*l1)/adj))


def geometry(mtx,out,base,qi,r):
    # Preserve the 85 anchor scores by parametrizing the true complement.
    a=np.asfortranarray(mtx[ANCHORS:]@base)
    u,s,vh=svd(a,full_matrices=False,overwrite_a=True,check_finite=False)
    cutoff=32*np.finfo('d').eps*max(a.shape)*s[0]
    rank=int(np.count_nonzero(s>cutoff))
    gain=u[:,:rank].T@out
    z=(vh[:rank].T@(gain/s[:rank,None]))
    delta=(base@z).T
    full=rank==len(out)
    residual=out-u[:,:rank]@gain
    # The other m-8 pairs are also protected. A freely assignable new gain
    # vector in R^8 must map into the column space of B when zero-padded.
    missing=np.eye(len(out),8)-u[:,:rank]@u[:8,:rank].T
    independent=8-int(np.count_nonzero(np.linalg.svd(missing,compute_uv=False)>1e-9))
    # Nonzero singular values of B^+ E agree with those of S^{-1} U^T E.
    radius8=0. if independent<8 else float(1./np.linalg.svd(
        u[:8,:rank].T/s[:rank,None],compute_uv=False)[0])
    if full:
        # The sharp witness for the norm of the exact minimum-norm edit.
        witness=u[:,:rank]@(gain/s[:rank,None]**2)
    else:
        # Projection on the left nullspace gives a separating witness.
        witness=residual
    weights=s*s
    dual=dual_bound(mtx,out,qi,r,witness)
    spec=dict(rank=rank,full=full,independent_new_8=independent,
        radius_new_8_norm1=radius8,sigma_max=float(s[0]),
        sigma_min_nonzero=float(s[rank-1]),worst_radius_norm1=float(s[-1]) if full else 0.,
        rank_at_gain_1_32=int(np.count_nonzero(s>=1/32)),
        rank_at_gain_1_1024=int(np.count_nonzero(s>=1/1024)),
        stable_rank=float(weights.sum()/weights[0]),
        participation=float(weights.sum()**2/(weights@weights)),
        variance99=int(np.searchsorted(np.cumsum(weights),.99*weights.sum())+1),
        threshold=float(cutoff),residual_l2=float(np.linalg.norm(residual)),
        norm_f64=float(np.linalg.norm(delta)),max_error_f64=float(abs(mtx@delta.T-
             np.vstack((np.zeros((ANCHORS,4)),out))).max()),dual=dual)
    return delta,spec


def trial(n,h,h64,y,groups,base,qi,r,w,parent,oldq,regular,ix):
    start=perf_counter()
    end=ANCHORS+n
    delta,spec=geometry(h64[:end],y[ANCHORS:end],base,qi,r)
    candidate=(w.astype('d')+delta).astype('f')
    sec=perf_counter()-start
    norm=float(np.linalg.norm(candidate.astype('d')-w))
    start=perf_counter()
    actual=(h@candidate.T)-parent
    fp=errors(actual,y,groups,end)
    single=np.asarray([candidate@row-w@row for row in h])
    vector=errors(single,y,groups,end)
    verify_s=perf_counter()-start
    d=((regular@candidate.T)-(regular@w.T))-actual[ix]
    start=perf_counter()
    outq,reason=fixed(h,candidate)
    qerror=None if reason else errors((outq-oldq)/Q,y,groups,end)
    integer_s=perf_counter()-start
    ok=max(fp['constrained']['max'],vector['constrained']['max'])<=TOL
    qok=qerror is not None and qerror['constrained']['max']<=TOL
    row=dict(pair_constraints=n,new_nonzero=8,old_zero_rows=end-8,
       solve_s=sec,fp32_verification_s=verify_s,integer_verification_s=integer_s,
       changed_coefficients=int(np.count_nonzero(candidate!=w)),
       candidate=digest(candidate),norm_f32=norm,geometry=spec,
       fp32=fp,fp32_vector=vector,q24=qerror,q24_reject=reason,
       stored_quantization_norm=float(np.linalg.norm(candidate.astype('d')-w-delta)),
       regular_gain_diff_max=float(abs(d).max()),fp32_pass=ok,q24_pass=qok,
       pass_norm1=bool(ok and norm<=1),pass_norm160=bool(ok and norm<=160),
       both_pass_norm160=bool(ok and norm<=160 and qok))
    return row,candidate


def run(size,folder,keys_path):
    verify()
    check(sha(HERE/'FREEZE.sha256')==FROZEN,'freeze')
    start=perf_counter()
    src=folder/(size+'-forward.json')
    rec=json.loads(src.read_bytes())
    check(rec['forward']==sha(HERE/'forward.py') and rec['frozen']==FROZEN and
          rec['size']==size,'forward identity')
    x,y,groups=make()
    with np.load(keys_path,allow_pickle=False) as f:
        h=f['h']
        regular=f['regular']
    model=verified_model(size)
    check(digest(h)==rec['keys'] and digest(regular)==rec['regular_key_hash']
          and digest(model.head)==rec['head'] and digest(x)==rec['input']
          and digest(y)==rec['target'],'identity')
    w=model.head[24:28].copy()
    del model
    parent=h@w.T
    oldq,why=fixed(h,w)
    check(why is None,'parent fixed arithmetic')
    h64=h.astype('d')
    k=h64[:ANCHORS]
    ortho,upper=qr(k.T,mode='full')
    rank=int(np.linalg.matrix_rank(k))
    check(rank==ANCHORS,'anchor rank')
    base=ortho[:,rank:]
    qi=ortho[:,:rank]
    r=upper[:rank]
    info=dict(size=size,anchor_rank=rank,remaining=base.shape[1],
              anchor_sigma_min=float(np.linalg.svd(k,compute_uv=False)[-1]),
              forward_sha256=sha(src),script=sha(__file__),
              numpy=np.__version__,scipy=scipy.__version__,blas_threads=2,
              control=controls(x,y,groups,parent),parent=digest(w),rows=[])
    archive={}
    for n in LADDER:
        row,candidate=trial(n,h,h64,y,groups,base,qi,r,w,parent,oldq,
            regular,rec['regular_rows'])
        info['rows'].append(row)
        archive['diagnostic_'+str(n)]=candidate
        print(size,n,row['geometry']['rank'],round(row['norm_f32'],4),
              row['fp32']['constrained']['max'],row['q24_reject'],row['q24_pass'],
              round(row['solve_s'],2),flush=True)
    info.update(total_s=perf_counter()-start,
                peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    artifact=folder/(size+'-diagnostics.npz')
    with artifact.open('xb') as f:
        np.savez_compressed(f,**archive)
    info.update(diagnostics_sha256=sha(artifact),bytes_each=w.nbytes)
    with (folder/(size+'-capacity.json')).open('x') as f:
        json.dump(info,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=SIZES)
    p.add_argument('folder',type=Path)
    p.add_argument('keys_path',type=Path)
    args=p.parse_args()
    run(args.size,args.folder,args.keys_path)
