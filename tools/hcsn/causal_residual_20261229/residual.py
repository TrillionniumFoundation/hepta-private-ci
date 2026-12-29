"""Strict FP32 linear controls and a four-product causal side branch."""
from challenge import (HERE,CAP,sha,check,Q,TOL,verify,frozen,make,challenges,verified_model,
                       SIZES,digest)
from capacity import formula,sparse
from precision import execute
from shadow import Readout
from native_ops import NativeProduct,Compensated
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
import json
import numpy as np
import resource
import argparse

FROZEN='08c59862c2e85ede89fbc8c263e12bfaf9c5db6b64cfe6d8a49f4a93a2ba9268'
CONDITIONS=2437


def linear(x,weight,vector):
    check(x.dtype==weight.dtype==np.float32,'FP32 only')
    if vector:
        return np.stack([weight.T@row for row in x])
    return x@weight


def raw_weights():
    # Stack three 32-channel events, then append a constant.
    a=np.zeros((97,8),'f')
    i=np.arange(4)
    a[4+i,i]=1/16
    a[36+i,i]=1/8
    a[96,i]=-3/32
    a[88+i,4+i]=1
    return a


def packed(x):
    return np.pad(x.reshape(len(x),96),((0,0),(0,1)),constant_values=1)


def initial_decoder(m):
    # Invert just the confidence and novelty coordinates via DCT orthogonality.
    return np.ascontiguousarray(m.input[:,[4,5,6,7,24,25,26,27]]*np.float32(16/m.d))


def terminal_decoder(h,x,raw):
    # Only baseline and the 84 single-pulse factors enter this solve.
    # No target products, dual multipliers, pair labels, or new cases.
    features=packed(x[:85]).astype('d')@raw.astype('d')
    return np.ascontiguousarray(np.linalg.lstsq(h[:85].astype('d'),features,rcond=None)[0].astype('f'))


def low_rank(name,x,h,m,weights,vector):
    if name=='raw':
        factors=linear(packed(x),weights,vector)
    elif name=='terminal':
        factors=linear(h,weights,vector)
    elif name=='initial':
        embedding=linear(x.reshape(-1,32),m.input.T,vector)
        recovered=linear(embedding,weights,vector).reshape(-1,3,8)
        temporal=(recovered[:,0,:4]-.5)/16+(recovered[:,1,:4]-.5)/8
        factors=np.column_stack((temporal,recovered[:,2,4:]))
    else:
        raise ValueError('path')
    check(factors.dtype==np.float32,'factors')
    return factors[:,:4]*factors[:,4:]


def apply(base,contribution,on):
    check(type(on) is bool and base.shape==contribution.shape,'branch')
    return base+contribution if on else base.copy()


def measure(y,out,spans,n):
    diff=abs(out.astype('d')-y)
    split=len(out)-192
    status=diff[:85+n]
    zero=(y[split:]==0)
    paired=out[split:split+32]-out[split+32:split+64]
    return dict(constrained=float(status.max()),old_all=float(diff[:CONDITIONS].max()),
        retained_anchor=float(diff[:85].max()),old_zero=float(diff[:CONDITIONS][y[:CONDITIONS]==0].max()),
        old_holdout=float(diff[CONDITIONS:split].max()),
        zero_peak=float(diff[split:][zero].max()),
        zero_violations=int(np.count_nonzero(diff[split:][zero]>TOL)),
        paired_peak=float(abs(paired).max()),fresh_peak=float(diff[split:].max()),
        fresh_mae=float(diff[split:].mean()),fresh_rows_over=int(np.count_nonzero(
             diff[split:].max(axis=1)>TOL)),
        group_peaks={name:float(diff[split+a:split+b].max()) for name,(a,b) in spans.items()})


def fp_trials(x,h,y,spans,parent,fn,n=2352):
    views={}
    for vector in (False,True):
        prior=parent[vector]
        t=perf_counter()
        after=fn(prior,vector,True)
        elapsed=perf_counter()-t
        off=fn(prior,vector,False)
        check(off.tobytes()==prior.tobytes(),'disabled parent')
        check(after.dtype==np.float32 and np.isfinite(after).all(),'finite FP32')
        views[vector]=(after-prior,elapsed)
    stats=[measure(y,views[v][0],spans,n) for v in (False,True)]
    gate=max(i['constrained'] for i in stats)<=TOL
    return dict(batch=stats[0],single=stats[1],joint=gate,
                joint_all=gate and max(max(i[k] for k in ('old_all','old_holdout','fresh_peak'))
                                       for i in stats)<=TOL,
                batch_s=views[False][1],single_s=views[True][1],
                route_disagreement=float(abs(views[False][0]-views[True][0]).max()),
                off_equal=True)


def compare_heads(size,h,w,parent,comp,y,spans,x):
    src=CAP/'results'/(size+'-capacity.json')
    old=json.loads(src.read_bytes())
    candidates=CAP/'results'/(size+'-diagnostics.npz')
    check(sha(candidates)==old['diagnostics_sha256'] and digest(w)==old['parent'],'old edits')
    rows=[]
    with np.load(candidates,allow_pickle=False) as f:
        for item in old['rows']:
            n=item['pair_constraints']
            a=f['diagnostic_'+str(n)]
            check(digest(a)==item['candidate'],'candidate')
            def merged(p,v,on):
                return linear(h,a.T,v) if on else p.copy()
            def split(p,v,on):
                return apply(p,linear(h,(a-w).T,v),on)
            def corrected(p,v,on):
                return comp.apply(h,a,w,p,v,enabled=on)
            result={k:fp_trials(x,h,y,spans,parent,fn,n)
                    for k,fn in [('merged',merged),('split',split),('compensated',corrected)]}
            # Recompute all old points with a larger batch. Report, do not
            # assume, numerical agreement with the original measured maxima.
            previous=[item[k]['constrained']['max'] for k in ('fp32','fp32_vector')]
            measured=[result['merged'][k]['constrained'] for k in ('batch','single')]
            norm=item['norm_f32']
            rows.append(dict(m=n,update_norm=norm,max_primary_diff=float(
                abs(np.array(measured)-previous).max()),passes160=[key for key,d in result.items()
                if d['joint'] and norm<=160],**result))
            print(size,n,rows[-1]['passes160'],max(result['compensated'][k]['constrained']
                                                    for k in ('batch','single')),flush=True)
    return rows


def compare_interactions(size,h,m,x,y,spans,parent,folder,readout,product):
    raw=raw_weights()
    weights=dict(raw=raw,initial=initial_decoder(m),terminal=terminal_decoder(h,x,raw))
    path=folder/(size+'-products.npz')
    with path.open('xb') as f:
        np.savez_compressed(f,**weights)
    info=dict(weights=sha(path),factor_bytes={k:v.nbytes for k,v in weights.items()},
              factor_norm={k:float(np.linalg.norm(v.astype('d'))) for k,v in weights.items()})
    for name,a in weights.items():
        def product_branch(p,v,on):
            return apply(p,low_rank(name,x,h,m,a,v),on)
        info[name]=fp_trials(x,h,y,spans,parent,product_branch)
    for name,fn in [('formula',formula),('sparse',sparse),('off',lambda x:np.zeros((len(x),4),'f'))]:
        def direct(p,v,on):
            return apply(p,fn(x),on)
        info[name]=fp_trials(x,h,y,spans,parent,direct)
    q,meta=execute(h,m.head[24:28],readout)
    check(q is not None,'Q24 parent')
    start=perf_counter()
    after=product.run(x,q,True)
    off=product.run(x,q,False)
    elapsed=perf_counter()-start
    check(np.array_equal(off,q),'Q24 off')
    info['hia']=dict(parent=meta,off_equal=True,calls=2*len(x),seconds=elapsed,
                      summary=measure(y,(after-q)/Q,spans,2352),
                      score_hash=digest(after))
    return info


def run(oldkeys,newkeys,folder):
    check(sha(HERE/'FREEZE.sha256')==FROZEN,'identity')
    frozen()
    xa,ya,_=make()
    xb,yb,spans=challenges()
    x,y=np.concatenate((xa,xb)),np.concatenate((ya,yb))
    data=folder/'challenge.json'
    record=json.loads(data.read_bytes())
    check(record['frozen']==FROZEN and record['inputs']==digest(xb) and
          record['gains']==digest(yb),'challenge')
    info=dict(frozen=FROZEN,challenge=sha(data),source=sha(__file__),
              host=sha(HERE/'native_ops.py'),numpy=np.__version__,n=len(x),
              new_zero_coordinates=int(np.count_nonzero(yb==0)),models=[])
    with TemporaryDirectory() as tmp:
        comp=Compensated(tmp)
        product=NativeProduct(tmp)
        readout=Readout(tmp)
        info.update(compensated=comp.info,product=product.info,
                   hia_head=readout.report['artifact_sha256'])
        for size,metadata in zip(SIZES,record['models'],strict=True):
            start=perf_counter()
            m=verified_model(size)
            w=m.head[24:28].copy()
            src=json.loads((CAP/'results'/(size+'-forward.json')).read_bytes())
            with np.load(oldkeys/(size+'.npz'),allow_pickle=False) as f:
                a=f['h']
            b=np.load(newkeys/(size+'.npy'),allow_pickle=False)
            check(digest(a)==src['keys'] and digest(b)==metadata['keys'] and
                  metadata['parent']==src['head']==digest(m.head),'hidden keys')
            h=np.concatenate((a,b))
            parent={v:linear(h,w.T,v) for v in (False,True)}
            item=dict(size=size,linear=compare_heads(size,h,w,parent,comp,y,spans,x),
                      products=compare_interactions(size,h,m,x,y,spans,parent,folder,readout,product))
            item.update(seconds=perf_counter()-start,peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            check(digest(m.head)==src['head'],'original mutation')
            path=folder/(size+'-residual.json')
            with path.open('x') as f:
                json.dump(item,f,indent=2,allow_nan=False)
                f.write('\n')
            info['models'].append(dict(size=size,report=sha(path)))
            print(size,item['peak_KiB'],item['seconds'],flush=True)
            del h,m,b,a,item
    with (folder/'run.json').open('x') as f:
        json.dump(info,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('oldkeys',type=Path)
    p.add_argument('newkeys',type=Path)
    p.add_argument('folder',type=Path)
    args=p.parse_args()
    run(args.oldkeys,args.newkeys,args.folder)
