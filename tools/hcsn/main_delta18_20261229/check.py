"""Audit archived members and solve the confirmed numerical subproblem separately."""
from pathlib import Path
from itertools import product
import sys,json,math
import numpy as np
from scipy.optimize import brentq,minimize
from ..main_delta11_20261229.check import check
from ..main_delta13_20261229.check import read,identity
from ..main_delta16_20261229.check import inventory
HEAD="d12ee8dcb37b003bf3f100e4e1816e70f17cbf84"
BASE="1475073bd1d1262860d016f28a4cbc3aeee1d30d"
DOC=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta18_20261229"
IMG="research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/actual_rog_v1"
CTRL="experiments/multimodal_output_portfolio/conditional_ndu_control_20261229"

def images(root):
    d=root/IMG
    arc=read(d/'ARTIFACT_REVIEW.json')
    saved=read(d/'INDEPENDENT_REVIEW.json')
    rec=read(d/'RUN_RECEIPT.json')
    count=0
    for name,row in arc['public_files'].items():
        f=d/name
        if name.startswith('source/science_repo/'):
            key=name.removeprefix('source/science_repo/')
            f=root/key
            check(row==rec['source_identities']['science_repo/'+key] and
                  row['sha256']==saved['source_identities'][key],key)
            count+=1
        check(row==dict(bytes=f.stat().st_size,sha256=identity(f)),name)
    check(count==11 and len(arc['public_files'])==24 and rec['execution_passed'],"members")
    outer=read(d/'ROG_RUN_RECEIPT.json')
    check(outer['exit_code']==1 and not outer['timed_out'] and
        arc['private_reassembled_sha256']==outer['outputs']['image_state_private_results.zip']['sha256'],"outer")
    for phase,entry in rec['phase_results'].items():
        check(entry['exit_code']==0 and not entry['timed_out'],"child")
        for kind in ('stdout','stderr'):
            check(identity(d/'logs'/(phase+'.'+kind+'.log'))==entry[kind+'_sha256'],phase)
    agg=read(d/'results/AGGREGATE.json')
    check(agg['completed'] and agg['subset_sha256']==saved['subset_sha256'] and
        agg['source']['split_ranking_seed']==2951 and
        len({i['training_batch_index_sha256'] for i in agg['runs']})==1,'sampling')
    arms={}
    for arm in agg['runs']:
        k=arm['kind']
        a=saved['arms'][k]
        view=read(d/'results'/(k+'.QUALIFICATION.json'))
        check(a['test']==arm['test'] and view==a['qualification'] and all(view['gates'].values())
            and view['checkpoint_sha256']==arm['checkpoint']['sha256'] and arm['selected_step']==100,k)
        for v in arm['test'].values():
            classes=v['per_class'].values()
            check(sum(x['count'] for x in classes)==v['images']==256 and
                abs(sum(x['mse']*x['count'] for x in classes)/256-v['mse'])<2e-14 and
                abs(v['psnr_from_global_mse_db']+10*math.log10(v['mse']))<2e-13,k+' aggregate')
        pars=arm['parameters']
        check(sum(t['parameters'] for t in pars['tensors'] if t['trainable'])==pars['active_parameters'],k)
        arms[k]=dict(mse=arm['test']['normal']['mse'],active=pars['active_parameters'],
            mac=pars['dense_forward_macs_per_image'],seconds=arm['train_and_validation_seconds'])
    return dict(public_members=24,source_members=count,archive_bytes_checked=False,private_weights_rerun=False,
                packaging_exit=outer['exit_code'],children=len(rec['phase_results']),arms=arms,
                mean_image=agg['training_mean_image_baseline']['test']['mse'])

def control(root):
    here=root/CTRL
    freeze=read(here/'SOURCE_FREEZE.json')['scientific_sources']
    missing=[]
    for k,h in freeze.items():
        if (root/k).is_file():
            check(identity(root/k)==h,k)
        else:
            check(k.startswith('experiments/multimodal_output_portfolio/residual_hcsn_replay_20261229/'),k)
            missing.append(k)
    check(len(freeze)==19,'source count')
    sys.path.insert(0,str(root))
    from experiments.multimodal_output_portfolio.conditional_ndu_control_20261229 import qualify as q
    spec=read(here/'PRE_RUN_PROTOCOL.json')['qualification']
    diffs=[]
    for a in spec['scalar_alpha']:
        den=-math.expm1(-a)
        c=2*a/den
        for u,fee in product(spec['scalar_early'],[0,1e-9,.1,.8,c*(1-1e-8),c,1.2*c]):
            def grad(v):
                return c*math.exp(-a*(u+v))*(1+math.expm1(-a*(u+v))/den)-fee
            hi=1-4*u
            ref=0 if grad(0)<=0 or hi==0 else hi if grad(hi)>=0 else brentq(grad,0,hi,xtol=5e-15)
            diffs.append(abs(ref-np.clip(q.target_total(a,fee)-u,0,hi)))
    values=[]
    errors=[]
    gaps=[]
    opt=[]
    slopes=[]
    for b,d,p in product(spec['budget'],spec['deadline'],spec['price']):
        profile=q.Profile(budget=b,deadline_probability=d,service_cost=p)
        point=q.solve(profile)['summary']
        warm=q.solve(profile,warm_u=.075)['summary']
        u,v=point['u'],point['v']
        val=lambda t:q.independent_value(profile,*t)
        values.append(abs(point['value']-val((u,v))))
        errors.append(abs(warm['u']-u))
        gaps.extend([point['observed_gap'],warm['observed_gap']])
        for initial in spec['independent_initial_uv']:
            r=minimize(lambda x:-val(x),initial,method='SLSQP',bounds=[(0,.25),(0,1)],
                 constraints={'type':'ineq','fun':lambda t:1-4*t[0]-t[1]},options=dict(ftol=1e-12,maxiter=300))
            check(r.success,'SLSQP')
            opt.append(abs(r.fun+point['value']))
        ctrl=q.ConditionalController(profile)
        along=lambda x:val((x,ctrl.late_share(x)[0]))
        for x in spec['slope_early']:
            h=2e-6
            slopes.append(abs((along(x+h)-along(x-h))/(2*h)-ctrl.point(x)[2]['derivative']))
    check(len(diffs)==84 and max(diffs)<2e-12 and max(values)<1e-11 and max(errors)<2e-10
          and max(gaps)<=1e-8 and max(opt)<2e-7 and max(slopes)<2e-6,'numerical checks')
    return dict(available=len(freeze)-len(missing),missing=missing,qualification_invoked=False,
        scalar=len(diffs),scalar_error=max(diffs),contexts=len(values),max_value=max(values),max_warm=max(errors),
        max_gap=max(gaps),slsqp=len(opt),max_slsqp=max(opt),slopes=len(slopes),max_slope=max(slopes))

def run(root):
    n=inventory(root,read(DOC/"SOURCES.json"),BASE,HEAD,7,47)
    return dict(commit=HEAD,changes=47,bytes=n,images=images(root),control=control(root))

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2))
