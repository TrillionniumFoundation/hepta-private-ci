"""Fixed four-group AD/explicit-chain/directional checks; no optimization."""
import math
import sys
import torch
from context_common import GROUPS, NDU_PROFILE, episode, group
from context_io import all_parameters, norm, restore, same_tensor, snapshot, snapshot_equal

STEPS=(2.**-10,2.**-12)
SEEDS={'image':3311,'speech':3321}

def directions(kind,active):
    rng=torch.Generator(device='cpu').manual_seed(SEEDS[kind]);result={}
    for key in GROUPS:
        values={n:torch.randn(p.shape,dtype=torch.float64,generator=rng) for n,p in active if group(n)==key}
        size=torch.sqrt(sum(x.square().sum() for x in values.values()))
        if not bool(torch.isfinite(size)) or float(size)<=0:raise ValueError('fixed direction norm')
        result[key]={n:v/size for n,v in values.items()}
    return result

def gradients_from(result,active,evidence,explicit):
    names=[n for n,p in active]+['raw_input','actual_context']
    targets=[p for n,p in active]+[result['source'],result['context']]
    if explicit:
        y=result['y'];p=torch.full_like(y,.25);mean=(p*y).sum()
        scale=torch.sqrt(1+(p*(y-mean).square()).sum()/NDU_PROFILE.delta)
        denominator=1+NDU_PROFILE.delta*NDU_PROFILE.rho+NDU_PROFILE.delta*NDU_PROFILE.lam*torch.tanh(result['u'].detach())
        alpha=(p*(1-NDU_PROFILE.beta*(y-mean)/scale)/denominator).detach()
        evidence.explicit_chain_backward_calls+=1
        values=torch.autograd.grad((alpha*y).sum(),targets,allow_unused=True)
    else:values=torch.autograd.grad(result['u'],targets,allow_unused=True)
    return dict(zip(names,values))

def compare(ad,chain,kind,lengths):
    rows=[];groups={}
    for name,value in ad.items():
        other=chain.get(name)
        valid=(value is not None and other is not None and value.shape==other.shape
               and bool(torch.isfinite(value).all()) and bool(torch.isfinite(other).all()))
        delta=value-other if valid else None
        valid=valid and bool(torch.isfinite(delta).all())
        passed=valid and bool(torch.allclose(value,other,atol=2e-12,rtol=2e-10))
        rows.append(dict(name=name,passed=passed,finite=valid,ad_l2=norm(value) if value is not None else None,
                         chain_l2=norm(other) if other is not None else None,
                         difference_l2=norm(delta) if delta is not None else None,
                         max_abs_difference=float(delta.abs().max()) if valid else None))
        key=group(name) if name not in ('raw_input','actual_context') else name
        groups.setdefault(key,[]).append(rows[-1])
    summary={}
    for key,items in groups.items():
        summary[key]=dict(passed=all(x['passed'] for x in items),
            ad_l2=math.hypot(*(x['ad_l2'] for x in items)) if all(x['ad_l2'] is not None for x in items) else None,
            difference_l2=math.hypot(*(x['difference_l2'] for x in items)) if all(x['difference_l2'] is not None for x in items) else None,
            max_abs_difference=max(x['max_abs_difference'] for x in items) if all(x['max_abs_difference'] is not None for x in items) else None)
    padding=None
    if kind=='speech':
        mask=torch.arange(4096)[None,:]>=lengths[:,None]
        padding=all(g['raw_input'] is not None and bool((g['raw_input'][mask]==0).all()) for g in (ad,chain))
    return dict(rows=rows,groups=summary,padding_gradient_exactly_zero=padding,
                passed=all(x['passed'] for x in rows) and padding is not False,
                nonzero_groups={k:(v['ad_l2'] is not None and v['ad_l2']>0) for k,v in summary.items()})

def same_output(a,b):
    return (a['stream'].generation==b['stream'].generation and same_tensor(a['context'],b['context'])
        and same_tensor(a['output']['reconstruction'],b['output']['reconstruction']) and same_tensor(a['u'],b['u']))

def run_gradients(kind,model,head,source,target,lengths,evidence):
    original=snapshot(model,head);active=[(n,p) for n,p in all_parameters(model,head) if p.requires_grad]
    if len(active)!=20 or {k:sum(1 for n,p in active if group(n)==k) for k in GROUPS}!=dict(zip(GROUPS,(2,2,12,4))):
        raise ValueError('exact twenty active tensors and four groups')
    direction=directions(kind,active)
    direction_file=evidence.save_tensors(kind+'.directions.pt',dict(directions=direction,seed=SEEDS[kind]))
    report=dict(kind=kind,passed=False,directions=direction_file,finite_differences=[],restore=None)
    evidence.live['gradients']=report
    primary=None
    try:
        ad_result=episode(kind,model,head,source,target,lengths,evidence,'AD',True)
        ad=gradients_from(ad_result,active,evidence,False)
        report['ad_artifact']=evidence.save_tensors(kind+'.AD.gradients.pt',ad)
        chain_result=episode(kind,model,head,source,target,lengths,evidence,'CHAIN',True)
        chain=gradients_from(chain_result,active,evidence,True)
        report['chain_artifact']=evidence.save_tensors(kind+'.CHAIN.gradients.pt',chain)
        report['same_primal']=same_output(ad_result,chain_result)
        report['chain']=compare(ad,chain,kind,lengths)
        if not report['same_primal'] or not report['chain']['passed']:
            raise AssertionError('AD and explicit chain complete-model discrepancy')
        if any(p.grad is not None for n,p in all_parameters(model,head)):
            raise AssertionError('qualification unexpectedly populated parameter grad buffers')
        original_values={n:p.detach().clone() for n,p in all_parameters(model,head)}
        for key in GROUPS:
            derivative=sum(float((ad[n]*v).sum()) for n,v in direction[key].items())
            if not math.isfinite(derivative):raise ArithmeticError('nonfinite predetermined directional gradient')
            for exponent,h in zip((10,12),STEPS):
                pair=dict(group=key,step=h,ad=derivative,endpoints=[],passed=False,status='STARTED')
                report['finite_differences'].append(pair)
                for sign in (1,-1):
                    endpoint_primary=None
                    try:
                        with torch.no_grad():
                            for n,p in all_parameters(model,head):
                                p.copy_(original_values[n])
                                if n in direction[key]:p.add_(direction[key][n],alpha=sign*h)
                            current=episode(kind,model,head,source,target,lengths,evidence,
                                'FD_'+key+'_h'+str(exponent)+('_plus' if sign==1 else '_minus'),False)
                        pair['endpoints'].append(dict(sign=sign,utility=float(current['u']),generation=current['stream'].generation,
                                                      artifact=current['artifact']))
                    except BaseException as error:
                        endpoint_primary=error;raise
                    finally:
                        try:restore(model,head,original)
                        except BaseException as error:
                            evidence.retention_errors.append(dict(type=type(error).__name__,error=str(error)[:512],phase='FD restore'))
                            if endpoint_primary is None:raise
                up,um=[x['utility'] for x in pair['endpoints']]
                fd=(up-um)/(2*h);difference=abs(fd-derivative)
                scale=max(abs(fd),abs(derivative))
                floor=max(64*sys.float_info.epsilon*max(1.,abs(up),abs(um)),8e-12)
                weak=abs(up-um)<=floor
                relative=difference/scale if scale else None
                good=(math.isfinite(fd) and difference<=2e-8+2e-4*scale
                      and relative is not None and relative<=.002 and not weak)
                pair.update(fd=fd,absolute_error=difference,relative_error=relative,
                    raw_utility_difference=abs(up-um),raw_signal_floor=floor,weak_signal=weak,
                    status='WEAK_SIGNAL_UNRESOLVED' if weak else 'PASS' if good else 'FAIL',passed=good)
        with torch.no_grad():
            restored=episode(kind,model,head,source,target,lengths,evidence,'RESTORE',False)
        report['restore']=dict(bitwise_primal=same_output(ad_result,restored),
                              full_parameters_flags_rng=snapshot_equal(model,head,original))
        report['passed']=(report['chain']['passed'] and all(x['passed'] for x in report['finite_differences'])
                          and all(report['restore'].values()))
        report['weak_or_zero_retained']=any(x['weak_signal'] for x in report['finite_differences'])
        if not all(report['restore'].values()):raise AssertionError('exact restoration failed')
        return report
    except BaseException as error:
        primary=error;raise
    finally:
        try:restore(model,head,original)
        except BaseException as error:
            evidence.retention_errors.append(dict(type=type(error).__name__,error=str(error)[:512],phase='gradient final restore'))
            if primary is None:raise
