"""Compare complete state, fixed-head credit, and protected memory against old evidence."""
import time
import numpy as np
from transform import ATOL,RTOL,close,fold_state,maps,split_state


def check(name,a,b,exact=False):
    a,b=np.asarray(a),np.asarray(b)
    byte_equal=a.shape==b.shape and a.dtype==b.dtype and a.tobytes()==b.tobytes()
    okay=byte_equal if exact else close(a,b)
    maximum=float(abs(a.astype(float)-b.astype(float)).max()) if a.shape==b.shape else None
    result={'key':name,'shape':list(a.shape),'byte_equal':byte_equal,'exact_required':exact,
        'maximum_absolute_error':maximum,'absolute_tolerance':0. if exact else ATOL,
        'scale_tolerance':0. if exact else RTOL,'passed':okay}
    if not okay:raise ArithmeticError('structural_comparison_failed:'+name+':'+str(maximum))
    return result


def split_checks(meta,old,new):
    began=time.perf_counter();rows=[];e,c,ef,cf,ez,cz=maps()
    for name in ('slow.value','slow.total','slow.duration','slow.previous','slow.age',
                 'memory.weights','memory.center','memory.scale','params.eta'):
        rows.append(check(name,old[name],new[name],True))
    separations=[];fd=[]
    for track in meta['tracks']:
        p=old['fast.'+track];ep=old['eligibility.'+track]
        rows.append(check('fold.fast.'+track,fold_state(new['fast.'+track]),p))
        rows.append(check('fold.eligibility.'+track,fold_state(new['eligibility.'+track]),ep))
        separation=float(abs(new['fast.'+track][:,0]-new['fast.'+track][:,1]).max());separations.append(separation)
        if separation==0:raise ArithmeticError('nontrivial_split_required')
        for axis in (0,1):
            h=2.**-10;zero=np.zeros_like(p)
            plus,_=split_state(p+h*ep[axis],zero);minus,_=split_state(p-h*ep[axis],zero)
            fd.append(check('split_jacobian.'+track+'.'+str(axis),(plus-minus)/(2*h),new['eligibility.'+track][axis]))
    old_quadratic=old['head.weights'].T@old['head.metric']@old['head.weights']
    new_quadratic=new['head.weights'].T@new['head.metric']@new['head.weights']
    rows.append(check('full_prior_quadratic',old_quadratic,new_quadratic))
    rows.append(check('metric_fold',cz@new['head.metric']@cz.T,old['head.metric']))
    rows.append(check('head_fold',ez.T@new['head.weights'],old['head.weights']))
    return {'id':meta['id'],'checks':rows,'eligibility_split_fd':fd,'fd_step':2.**-10,
        'twin_maximum_separations':separations,'minimum_original_prior_eigenvalue':float(np.linalg.eigvalsh(old['head.metric']).min()),
        'minimum_split_prior_eigenvalue':float(np.linalg.eigvalsh(new['head.metric']).min()),'seconds':time.perf_counter()-began}


def compare(models,original,reference,observed,checkpoints,stage):
    rows=[];amplification=[];cz=maps()[-1]
    for meta in models:
        prefix=meta['id']+'__';a={n[len(prefix):]:v for n,v in original.items() if n.startswith(prefix)}
        for at in checkpoints:
            pre=prefix+str(at)+'__';expected={n[len(pre):]:v for n,v in reference.items() if n.startswith(pre)}
            tangent=[]
            for track in meta['tracks']:
                tangent.append((expected['eligibility.'+track]@a['model.features']).reshape(2,4,24))
            value=tangent[0] if len(tangent)==1 else tangent[0]-tangent[1]
            expected['read.credit_feature']=np.concatenate((value,np.zeros((2,4,2))),axis=-1)
            expected['read.credit']=(expected['read.credit_feature']/a['head.scale'])@a['head.weights']*a['head.output_scale']
            projected={}
            for name,wanted in expected.items():
                got=observed[pre+name]
                if stage=='split' and name.startswith(('fast.','eligibility.')):got=fold_state(got)
                if stage=='split' and name in ('read.feature','read.credit_feature'):got=got@cz.T
                projected[name]=got
                exact=stage=='base' or name.startswith('slow.') or name in ('read.memory','read.tick')
                rows.append(check(pre+name,got,wanted,exact))
            for feature,prediction in (('read.feature','read.prediction'),('read.credit_feature','read.credit')):
                d=projected[feature]-expected[feature]
                bound=(abs(d/a['head.scale'])@abs(a['head.weights']))*abs(a['head.output_scale'])
                reapplied=(projected[feature]/a['head.scale'])@a['head.weights']*a['head.output_scale']
                amplification.append({'id':meta['id'],'at':at,'quantity':prediction,
                    'linear_feature_error_bound_max':float(bound.max()),
                    'additional_fp_reassociation_max':float(abs(projected[prediction]-reapplied).max()),
                    'actual_output_error_max':float(abs(projected[prediction]-expected[prediction]).max())})
    return {'stage':stage,'comparisons':rows,'all_passed':all(r['passed'] for r in rows),
        'all_byte_equal':all(r['byte_equal'] for r in rows),'readout_amplification':amplification}
