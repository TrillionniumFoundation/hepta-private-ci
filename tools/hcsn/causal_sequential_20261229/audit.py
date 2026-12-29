"""Independent dual solve and direct field replay. No HIA compiler needed with a key cache."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from contexts import HERE,N,RADIUS,TOL,ARTIFACTS,cases,offsets,split,supplied,check,digest
from protected import edit


def peak(x):
    return float(np.max(abs(x),initial=0.))


def bound(head,keys,goals):
    return max(peak(keys.astype(float)@head.astype(float).T-goals),
               peak(keys@head.T-goals),peak(np.stack([head@h for h in keys])-goals))


def dual(stored,old,shift,h,n,trace,columns,minimum):
    """Independent constraints in dual space. The penalty strengths come from the trace."""
    field=old.copy()
    requests=h['edits'].astype(float)
    kb=h['keep'].astype(float)
    x=h['background'].astype(float)
    target=requests@old.astype(float).T+shift
    accepted=[]
    worst_need=worst_update=0.
    first_global=None
    for i in range(N):
        k=np.vstack((kb,requests[accepted]))
        row=requests[i]
        rhs=target[i]-field.astype(float)@row
        residual=row-k.T@np.linalg.solve(k@k.T,k@row)
        need=float(np.linalg.norm(rhs)/np.linalg.norm(residual))
        pos=bool(trace[i,columns['admitted']])
        worst_need=max(worst_need,abs(need-trace[i,columns['minimum']]))
        check(pos==(need<=RADIUS),'independent radius admission')
        if not pos:
            continue
        # Full dual system for the actual constrained direction at the selected penalty.
        a=np.vstack((k,row))
        g=trace[i,columns['gamma']]
        transformed=a if not g else a-((a@x.T)@np.linalg.solve(
                            x@x.T+(len(x)/g)*np.eye(len(x)),x))
        z=np.linalg.solve(a@transformed.T,np.eye(len(a))[:,-1])
        direction=transformed.T@z
        check(abs(direction@row-1)<1e-7 and peak(k@direction)<1e-7,'dual direction')
        change=rhs[:,None]*direction
        proposal=(field.astype(float)+change).astype('f')
        actual=float(np.linalg.norm(proposal.astype(float)-field))
        worst_update=max(worst_update,abs(actual-trace[i,columns['step_norm']]))
        field=proposal
        if first_global is None and np.linalg.norm(field.astype(float)-old)>1:
            first_global=i+1
        accepted.append(i)
    check(len(accepted)==n,'accepted size')
    merged=np.vstack((h['keep'],h['edits'][accepted]))
    expected=np.vstack((kb@old.astype(float).T,target[accepted]))
    final_error=bound(stored,merged,expected)
    check(final_error<=TOL,'final deployed targets')
    comparison=peak(stored-field)
    check(worst_need<1e-3 and worst_update<1e-3 and comparison<2e-4,'dual replay mismatch')
    result=dict(replayed_admissions=N,worst_required_norm_difference=worst_need,
                worst_step_size_difference=worst_update,coefficient_max_difference=comparison,
                stored_error=final_error,first_cumulative_norm_above_one=first_global)
    if minimum:
        reference,stats=edit(old,h['edits'][accepted],target[accepted],h['keep'],max_norm=100)
        result.update(joint_svd_coefficient_error=peak(reference-stored),
                      joint_svd_minimum_norm=stats['ideal_norm'])
        check(result['joint_svd_coefficient_error']<2e-5,'SVD comparison')
    return result


def features(group,x,h):
    if group=='hidden_field':
        return h
    if group=='frame_table':
        return {k:v[:,-1] for k,v in x.items()}
    if group=='raw_field':
        return {k:np.column_stack((v.reshape(len(v),-1),np.ones(len(v),'f'))) for k,v in x.items()}
    return {k:v.reshape(len(v),-1) for k,v in x.items()}


def direct(centres,radii,left,keys):
    """Reference response without forming Gram distances or using the implementation."""
    out=np.zeros((len(keys),8))
    if not len(radii):
        table={k.tobytes():v for k,v in zip(centres,left,strict=True)}
        check(len(table)==len(left),'dictionary collisions')
        for i,b in enumerate(keys):
            out[i]=table.get(b.tobytes(),np.zeros(8))
        return out
    z=keys.astype(float)
    active=np.zeros(len(keys),bool)
    for c,r,v in zip(centres.astype(float),radii,left.astype(float),strict=True):
        d=np.linalg.norm(z-c,axis=1)
        use=d<r
        check(not np.any(use&active),'overlapping balls')
        active|=use
        factor=(1-(d[use]/r)**2)**2
        out[use]=((z[use]@c)*factor)[:,None]*v
    return out


def local(group,store,ids,x,y,h,report):
    z=features(group,x,h)
    centres=z['edits'][ids]
    r=store[group+'_radii']
    left=store[group+'_left']
    if len(r):
        check(len(r)==len(ids) and (r>0).all() and digest(centres)==report['centres_sha256'],
              'centres')
        for i,row in enumerate(centres.astype(float)):
            other=np.concatenate((np.delete(centres,i,axis=0),z['keep']))
            d=np.linalg.norm(other.astype(float)-row,axis=1)
            expected=min(np.linalg.norm(row)/16,.49*d.min())
            check(abs(r[i]-expected)<1e-9,'direct radius')
    error=peak(direct(centres,r,left,centres)-y[ids])
    check(error<1e-6 and not direct(centres,r,left,z['keep']).any(),'field anchor')
    result=dict(target_error=error)
    for k in ('far','collision','near'):
        raw=direct(centres,r,left,z[k])
        if k=='near':
            diff=abs(raw[ids]-y[ids])
            v=diff[y[ids]!=0].mean()
            ref=report['path'][-1]['near']['changed_entry_mae']
        else:
            v=abs(raw).mean()
            ref=report['path'][-1][k]['mae']
        check(abs(v-ref)<1e-6,'independent field drift')
        result[k]=float(v)
    return result


def audit(size,destination,cache):
    path=destination/(size+'.npz')
    info=json.loads((destination/(size+'.json')).read_bytes())
    check(sha256(path.read_bytes()).hexdigest()==info['artifact_sha256'],'weights mismatch')
    check(info['profile']==size and info['base']['archive']==ARTIFACTS[size],'profile')
    for filename,expected in info['local'].items():
        check(sha256((HERE/filename).read_bytes()).hexdigest()==expected,'changed source')
    x=split(cases())
    y=offsets()
    old=supplied(size).head[20:28]
    checks=dict(profile=size,cache_verified=bool(cache),artifact_sha256=info['artifact_sha256'],methods={})
    cols={v:i for i,v in enumerate(info['trace_fields'])}
    h=None
    if cache:
        with np.load(cache/(size+'.npz'),allow_pickle=False) as pack:
            hidden=pack['h']
            check(digest(hidden)==info['base']['keys'],'frozen keys')
            h=split(hidden)
    with np.load(path,allow_pickle=False) as store:
        check(np.array_equal(old,store['original']) and np.array_equal(y,store['offsets']),'parent')
        for name,r in info['methods'].items():
            ids=store[name+'_ids']
            rows=store[name+'_trace']
            status=store[name+'_status']
            ok=status=='ok'
            check(np.array_equal(np.flatnonzero(ok),ids) and len(ids)==r['accepted']
                  and len(rows)==N and np.isfinite(rows).all() and np.array_equal(ok,rows[:,cols['admitted']]),
                  'trace index')
            check(max(rows[ok,cols['step_norm']])<=RADIUS and
                  all(max(rows[ok,cols[k]])<=TOL for k in ('new','old','anchor')),'guards')
            result={}
            if name in ('minimum','background'):
                if cache:
                    result=dual(store[name+'_weights'],old,y,h,len(ids),rows,cols,name=='minimum')
            elif cache or name!='hidden_field':
                result=local(name,store,ids,x,y,h,r)
            checks['methods'][name]=dict(admissions=len(ids),**result)
    return checks


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory',type=Path)
    ap.add_argument('--cache',type=Path)
    ap.add_argument('--sizes',nargs='+',default=list(ARTIFACTS))
    args=ap.parse_args()
    print(json.dumps({s:audit(s,args.directory,args.cache) for s in args.sizes},
                     indent=2,sort_keys=True,allow_nan=False))
