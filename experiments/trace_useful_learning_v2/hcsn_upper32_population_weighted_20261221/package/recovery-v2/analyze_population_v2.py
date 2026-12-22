#!/usr/bin/env python3
"""Frozen saved-population analysis; never calls native/model/solver code."""
import time
WALL_START, CPU_START = time.perf_counter(), time.process_time()
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import traceback
for _thread_variable in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_thread_variable]='1'
import numpy as np

ROOT = Path(__file__).resolve().parent
INPUT_ROOT = Path('/workspace/scratch/d01ae8c518bc')
OBS = INPUT_ROOT / 'upper32-population-observation-round0-v1'
OLD = INPUT_ROOT / 'upper32-residual-propagation-v1'
IMPROVED = INPUT_ROOT / 'upper32-improved-propagation-v1'
OUT = ROOT / 'execution-v2'
ID = 'upper32-population-weighted-readback-round0-d01ae8c518bc-v2'
VARIANTS = ['mass_linear', 'spatial_linear', 'spatial_state_cap']
ATOL, RTOL = 1e-10, 2e-12
DT, H, DIFFUSION, MU = .0125, .05, .03125, -.5
LOW, HIGH, RESET, RHO = -.45, -.05, .2, 1.5
SPAN = HIGH - LOW
CV, CB = DT / H, 3 / (2 * H)
METRICS = ['coarse_column', 'mass_weighted', 'spatial_reset_exact', 'forcing_velocity_l1',
    'forcing_reset_l1', 'forcing_signed_l1', 'forcing_mass_defect_abs', 'forcing_operator_error_l1',
    'actual_population_error_l1', 'signed_reconstruction_l1', 'velocity_reconstruction_l1',
    'reset_reconstruction_l1', 'reconstruction_error_l1', 'nu_l1', 'transported_previous_l1',
    'forcing_norm_cumulative', 'nu_norm_cumulative', 'mass_bound_cumulative',
    'spatial_bound_cumulative', 'coarse_mass_factor_cumulative']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jread(path):
    return json.loads(path.read_text())


def jwrite(path, obj):
    with path.open('x') as f:
        json.dump(obj, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')


def csvread(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def summarize(values):
    values = np.asarray(values, dtype=np.float64).ravel()
    if not values.size:
        return {'count': 0}
    if not np.all(np.isfinite(values)):
        raise ValueError('nonfinite summary')
    return dict(count=int(values.size), min=float(values.min()), median=float(np.median(values)),
                mean=float(values.mean()), p95=float(np.quantile(values, .95)), max=float(values.max()))


def ratio_summary(numerator, denominator):
    a, b = np.broadcast_arrays(np.asarray(numerator), np.asarray(denominator))
    valid = b > 0
    return dict(defined=summarize(a[valid] / b[valid]), zero_denominator_count=int(np.count_nonzero(~valid)),
                zero_denominator_nonzero_numerator_count=int(np.count_nonzero((~valid) & (a != 0))),
                undefined_representation='null; not counted as zero or one')


def norm1(vector):
    return np.sum(np.abs(vector), axis=-1)


def deposition(boundary):
    """Explicit B3 coefficients at saved b, not a native law call."""
    coordinate = (RESET - boundary) / H - .5
    base = np.floor(coordinate).astype(np.int64)
    t = coordinate - base
    weights = np.stack(((1-t)**3/6, (3*t**3-6*t**2+4)/6,
                        (-3*t**3+3*t**2+3*t+1)/6, t**3/6), axis=-1)
    indices = base[...,None] - 1 + np.arange(4)
    if np.any((indices < 0) | (indices >= 40)):
        raise ValueError('deposition outside original active grid')
    out = np.zeros(boundary.shape+(40,))
    np.put_along_axis(out,indices,weights,axis=-1)
    out /= np.sum(out,axis=-1)[...,None]
    return out


def transition_action(vectors, velocity, deposit):
    """Analytic 48-state transfer on signed vectors; no native law is called.

    Source-column and reset/top-return order follow the source. Binary64 is
    not an exactly linear map; independent residuals remain in the output.
    """
    right = DIFFUSION/(H*H)+(MU-velocity)/(2*H)
    left = DIFFUSION/(H*H)-(MU-velocity)/(2*H)
    kill = 2*DIFFUSION/(H*H)
    out = np.zeros_like(vectors)
    for j in range(40):
        mass = vectors[...,j]
        outgoing = (right if j<39 else kill)+(left if j>0 else kill)
        out[...,j] += mass*(1-DT*outgoing)
        if j<39: out[...,j+1] += DT*right*mass
        if j>0: out[...,j-1] += DT*left*mass
        else: out[...,47] = DT*kill*mass
    out[...,:40] += vectors[...,40,None]*deposit
    out[...,40:47] = vectors[...,41:48]
    out[...,39] += DT*kill*vectors[...,39]
    return out


def main():
    if sys.argv[1:] != ['--run-frozen-once']:
        print('Prepared only. Use --run-frozen-once after protocol review.')
        return 2
    wall0,cpu0 = WALL_START,CPU_START
    output_stat = os.statvfs(ROOT)
    output_available_bytes = output_stat.f_bavail * output_stat.f_frsize
    if output_available_bytes < 512 * 1024**2:
        raise RuntimeError('output filesystem has less than 512 MiB available')
    OUT.mkdir(exist_ok=False)
    np.seterr(over='raise',invalid='raise',divide='raise')
    affinity_before = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{affinity_before[0]})
    limits=[]
    for key,requested in [(resource.RLIMIT_AS,2*1024**3),(resource.RLIMIT_CPU,120),(resource.RLIMIT_FSIZE,128*1024**2)]:
        previous=resource.getrlimit(key)
        cap=requested if previous[1]==resource.RLIM_INFINITY else min(requested,previous[1])
        resource.setrlimit(key,(cap,cap))
        limits.append(dict(key=key,previous=list(previous),actual=list(resource.getrlimit(key))))
    checks,failures,errors,candidates,examples=[],[],[],[],[]
    counts=dict(native_model_forwards=0,native_law_calls=0,phase_observation_calls=0,
        target_solves=0,regression_solves=0,training_updates=0,body_vjp=0,body_jvp=0,
        cloud_requests=0,ce_evaluations=0,fixed_head_rows=0,softmax_rows=0,
        reference_deposition_points=0,candidate_deposition_points=0,
        analytic_transition_vector_cell_updates=0,saved_residual_values_read=0,
        new_residual_values_computed=0,majorant_cell_updates=0,candidates_complete=0)

    def check(name,okay,**detail):
        row=dict(name=name,passed=bool(okay),**detail);checks.append(row)
        if not okay:failures.append(row)

    def require(name,okay,**detail):
        check(name,okay,**detail)
        if not okay:raise ValueError(name)

    def close(name,a,b,atol=ATOL,rtol=RTOL):
        a,b=np.asarray(a),np.asarray(b)
        require('shape:'+name,a.shape==b.shape,actual_shape=list(a.shape),expected_shape=list(b.shape))
        difference=np.abs(a-b)
        check(name,np.all(np.isfinite(a)) and np.all(np.isfinite(b)) and
              np.all(difference<=atol+rtol*np.maximum(np.abs(a),np.abs(b))),
              max_abs=float(difference.max()) if difference.size else 0.,atol=atol,rtol=rtol)

    def leq(name,left,right):
        left,right=np.broadcast_arrays(left,right)
        check(name,np.all(np.isfinite(left)) and np.all(np.isfinite(right)) and
              np.all(left-right<=ATOL+RTOL*np.maximum(np.abs(left),np.abs(right))),
              max_excess=float(np.max(left-right)),atol=ATOL,rtol=RTOL)

    environment=dict(platform=platform.platform(),python=sys.version,numpy=np.__version__,
        affinity_before=affinity_before,affinity_actual=sorted(os.sched_getaffinity(0)),limits=limits,
        output_available_bytes=output_available_bytes)
    jwrite(OUT/'START.json',dict(experiment_id=ID,environment=environment,model_calls=0))
    try:
        def wall_timeout(_number,_frame):
            raise TimeoutError('fixed 120-second analysis wall budget reached')
        signal.signal(signal.SIGALRM,wall_timeout)
        signal.alarm(120)
        freeze=jread(ROOT/'FREEZE.json')
        for item in freeze['files']+freeze['inputs']:
            p=Path(item['path']) if item.get('absolute') else ROOT/item['path']
            require('pin:'+item['path'],p.is_file() and not p.is_symlink() and
                    p.stat().st_size==item['bytes'] and digest(p)==item['sha256'])
        observed_result=jread(OBS/'execution-v1/RESULT.json')
        parity=jread(OBS/'execution-v1/OBSERVATION_PARITY.json')
        native=jread(OBS/'execution-v1/native/NATIVE_RESULT.json')
        require('observation_complete',observed_result['status']=='observed_and_parity_passed' and
                observed_result['scientific_retries']==0 and parity['status']=='parity_passed' and
                not parity['failures'] and native['candidate_forward_completed']==256 and native['lower_bit_mismatches']==0)
        for row in parity['checks']:
            if row['name'] in ['original_forced_design','original_saved_forced_drive','old_actual_feature_error']:
                require('observed_bitwise:'+row['name'],row['detail']['bit_equal_elements']==row['detail']['elements'])
        with np.load(OLD/'execution-v1/trajectories/round_00.npz',allow_pickle=False) as z:saved={k:z[k] for k in z.files}
        with np.load(IMPROVED/'execution-v1/trajectories/round_00.npz',allow_pickle=False) as z:improved={k:z[k] for k in z.files}
        constants=jread(IMPROVED/'execution-v1/CONSTANTS.json')
        require('fixed_candidates',np.array_equal(saved['candidate_ids'],np.arange(8)) and np.array_equal(improved['candidate_ids'],np.arange(8)))
        require('fixed_samples',np.array_equal(saved['samples'],[(37*j+17)%1000 for j in range(32)]))
        require('old_saved_schema',saved['installed_theta'].shape==(8,4,8) and saved['residual'].shape==(8,32,80,4))
        counts['saved_residual_values_read']=int(saved['residual'].size)
        actual_effective=np.zeros((8,4,8))
        for row in csvread(OBS/'execution-v1/native/effective.csv'):
            i=int(row['candidate'])
            if i>=0:actual_effective[i,int(row['upper']),int(row['column'])]=float(row['value'])
        require('actual_installed_theta_bitwise',np.array_equal(actual_effective.view(np.uint64),saved['installed_theta'].view(np.uint64)))
        parameters=np.fromfile(OBS/'inputs/original/direct_search/INITIAL.f64le',dtype='<f8')
        weights,bias=parameters[76:156].reshape(8,10),parameters[156:166]
        pair_abs=np.abs(weights[:,:,None]-weights[:,None,:])
        labels=saved['labels']
        logits=saved['forced_features']@weights+bias
        exponential=np.exp(logits-logits.max(axis=1)[:,None])
        probability=exponential/exponential.sum(axis=1)[:,None]
        error=probability.copy();error[np.arange(32),labels]-=1.
        gradient=error@weights.T
        counts['fixed_head_rows']=counts['softmax_rows']=32
        LC,LP=constants['L_C_unchanged'],constants['L_P_new']
        KC,KP=constants['call_oscillation_half'],constants['risk_oscillation_half']
        require('fixed_analytic_domain',constants['physics']['span']==SPAN and
                constants['population_one_step_multiplier']==1. and not constants['minorization_used_numerically'] and KC==KP==.5)

        def stream(name,kind):
            shape=(32,81,4,56) if kind=='state' else (32,80,4,6)
            p=OBS/f'execution-v1/native/{name}-{kind}.f64le'
            require('stream_size:'+name+':'+kind,p.stat().st_size==8*math.prod(shape))
            x=np.memmap(p,dtype='<f8',mode='r',shape=shape)
            require('stream_finite:'+name+':'+kind,np.all(np.isfinite(x)))
            return x

        reference=stream('reference-upper','state')
        reference_step=stream('reference-upper','step')
        pref=reference[...,1:49]
        require('reference_population_nonnegative',np.min(pref)>=0)
        require('reference_escape_zero',np.all(reference[...,49]==0))
        require('reference_domain',np.all((reference[...,0]>=LOW)&(reference[...,0]<=HIGH)))
        active=pref[:,:-1,:,:40]
        release=pref[:,:-1,:,40]
        active_mass=reference[:,:-1,:,50]
        h_active=np.empty_like(active)
        h_active[...,0]=active[...,0]+active[...,1]
        h_active[...,1:39]=active[...,2:40]-active[...,:38]
        h_active[...,39]=-(active[...,38]+active[...,39])
        gamma=DT/(2*H)*norm1(h_active)
        leq('reference_gamma_mass',gamma,CV*active_mass)
        reference_dep=deposition(reference[:,1:,:,0])
        counts['reference_deposition_points']=32*80*4
        reference_prediction=np.empty((32,80,4,48))
        for t in range(80):
            reference_prediction[:,t]=transition_action(pref[:,t],reference_step[:,t,:,1],reference_dep[:,t])
            counts['analytic_transition_vector_cell_updates']+=32*4
        reference_operator_error=norm1(reference_prediction-pref[:,1:])
        close('reference_native_operator',reference_prediction,pref[:,1:])
        observed_reference_mass=reference[...,53]
        traces=np.zeros((8,3,32,81,4,2))
        signed=np.zeros((8,32,81,4,48))
        split_final=np.zeros((8,2,32,4,48))
        metrics=np.zeros((8,32,80,4,len(METRICS)))
        features=np.zeros((8,3,32,8))
        uppers=np.zeros((8,3,32));gaps=np.zeros_like(uppers)
        cap_flags=np.zeros((8,32,80,4,2),dtype=np.uint8)
        bound_coefficients=np.zeros((8,4,8))
        observed_candidate_mass_max=[]
        np.savez_compressed(OUT/'REFERENCE_COEFFICIENTS.npz',gamma=gamma,active_mass=active_mass,age0=release,
                            operator_error_l1=reference_operator_error)

        def bound_upper(feature_bound):
            linear=np.sum(np.abs(gradient)*feature_bound,axis=1)
            ranges=np.einsum('nj,jkl->nkl',feature_bound,pair_abs,optimize=False).max(axis=(1,2))
            quadratic=linear+ranges*ranges/8.
            global_linear=np.array([np.max(np.sum(np.abs(weights-weights[:,label,None])*
                                                feature_bound[n,:,None],axis=0)) for n,label in enumerate(labels)])
            return np.minimum(quadratic,global_linear)
        for candidate in range(8):
            current=stream(f'candidate-{candidate:02}-upper','state')
            current_step=stream(f'candidate-{candidate:02}-upper','step')
            pcurrent=current[...,1:49]
            require(f'candidate_nonnegative:{candidate}',np.min(pcurrent)>=0)
            require(f'candidate_escape_zero:{candidate}',np.all(current[...,49]==0))
            require(f'candidate_domain:{candidate}',np.all((current[...,0]>=LOW)&(current[...,0]<=HIGH)) and
                    np.max(np.abs(current_step[...,1]))<=RHO*SPAN+2e-14)
            require(f'candidate_initial:{candidate}',np.array_equal(pcurrent[:,0].view(np.uint64),pref[:,0].view(np.uint64)))
            observed_candidate_mass_max.append(float(np.max(np.abs(current[...,53]-1))))
            dep=deposition(current[:,1:,:,0])
            counts['candidate_deposition_points']+=32*80*4
            x=np.zeros((32,4,48));xv=x.copy();xb=x.copy()
            sums=np.zeros((32,4,5))
            theta=saved['installed_theta'][candidate]
            A=2*np.abs(theta[:,1])/SPAN+theta[:,6]*LC+theta[:,7]*LP
            G=theta[:,6]*KC+theta[:,7]*KP
            alpha=1-DT*RHO+DT*RHO*SPAN*A/4
            lam,eta=DT*RHO*SPAN*G/4,DT*RHO*SPAN/4
            av,gv,ev=RHO*(1+SPAN*A/4),RHO*SPAN*G/4,RHO*SPAN/4
            bound_coefficients[candidate]=np.stack((A,G,alpha,lam,np.full(4,eta),av,gv,np.full(4,ev)),axis=-1)
            for t in range(80):
                dv=current_step[:,t,:,1]-reference_step[:,t,:,1]
                db=current[:,t+1,:,0]-reference[:,t+1,:,0]
                fv=np.zeros((32,4,48));fb=np.zeros_like(fv)
                fv[...,:40]=DT/(2*H)*dv[...,None]*h_active[:,t]
                fb[...,:40]=release[:,t,:,None]*(dep[:,t]-reference_dep[:,t])
                f=fv+fb
                actual_old=pcurrent[:,t]-pref[:,t]
                actual_next=pcurrent[:,t+1]-pref[:,t+1]
                y=transition_action(np.stack((x,xv,xb,actual_old,pref[:,t])),current_step[:,t,:,1],dep[:,t])
                counts['analytic_transition_vector_cell_updates']+=5*32*4
                x,xv,xb=y[0]+f,y[1]+fv,y[2]+fb
                signed[candidate,:,t+1]=x
                nu=actual_next-(y[3]+f)
                f_operator_error=norm1((y[4]-reference_prediction[:,t])-f)
                coarse=np.maximum(CV*np.abs(dv),CB*np.abs(db))
                mass=CV*active_mass[:,t]*np.abs(dv)+CB*release[:,t]*np.abs(db)
                spatial=gamma[:,t]*np.abs(dv)+release[:,t]*norm1(dep[:,t]-reference_dep[:,t])
                fnorm,nunorm=norm1(f),norm1(nu)
                sums+=np.stack((fnorm,nunorm,mass,spatial,coarse*(active_mass[:,t]+release[:,t])),axis=-1)
                metrics[candidate,:,t]=np.stack((coarse,mass,spatial,norm1(fv),norm1(fb),fnorm,
                    np.abs(np.sum(f,axis=-1)),f_operator_error,norm1(actual_next),norm1(x),norm1(xv),norm1(xb),
                    norm1(actual_next-x),nunorm,norm1(y[0]),sums[...,0],sums[...,1],sums[...,2],sums[...,3],sums[...,4]),axis=-1)
                leq(f'B3_L1:{candidate}:{t}',norm1(dep[:,t]-reference_dep[:,t]),np.minimum(2,CB*np.abs(db)))
                leq(f'forcing_order1:{candidate}:{t}',fnorm,spatial)
                leq(f'forcing_order2:{candidate}:{t}',spatial,mass)
                leq(f'forcing_mass_factor:{candidate}:{t}',mass,coarse*(active_mass[:,t]+release[:,t]))
                close(f'forcing_identity:{candidate}:{t}',y[4]-reference_prediction[:,t],f)
                close(f'split_identity:{candidate}:{t}',x,xv+xb)
                close(f'signed_vs_native:{candidate}:{t}',x,actual_next)
                leq(f'signed_norm_accumulated:{candidate}:{t}',norm1(x),sums[...,0])
                leq(f'native_norm_with_observed_nu:{candidate}:{t}',norm1(actual_next),sums[...,0]+sums[...,1])
                abs_r=np.abs(saved['residual'][candidate,:,t])
                for variant in range(3):
                    B,E=traces[candidate,variant,:,t,:,0],traces[candidate,variant,:,t,:,1]
                    braw=alpha*B+lam*E+eta*abs_r
                    vraw=av*B+gv*E+ev*abs_r
                    coefficient=CV*active_mass[:,t] if variant==0 else gamma[:,t]
                    if variant==2:
                        bnext=np.minimum(SPAN,braw)
                        velocity_bound=np.minimum(2*RHO*SPAN,vraw)
                        eraw=E+coefficient*velocity_bound+release[:,t]*np.minimum(2,CB*bnext)
                        enext=np.minimum(2,eraw)
                        cap_flags[candidate,:,t,:,0]=braw>=SPAN
                        cap_flags[candidate,:,t,:,1]=eraw>=2
                    else:
                        bnext=braw;enext=E+coefficient*vraw+CB*release[:,t]*bnext
                    traces[candidate,variant,:,t+1,:,0]=bnext
                    traces[candidate,variant,:,t+1,:,1]=enext
                    counts['majorant_cell_updates']+=32*4
            split_final[candidate,0],split_final[candidate,1]=xv,xb
            features[candidate]=np.concatenate((2/SPAN*traces[candidate,:,:,1:,:,0].mean(axis=2),
                                               2/SPAN*traces[candidate,:,:,-1,:,0]),axis=-1)
            leq(f'new_order_linear:{candidate}',traces[candidate,1],traces[candidate,0])
            leq(f'new_order_cap:{candidate}',traces[candidate,2],traces[candidate,1])
            leq(f'old_improved_linear:{candidate}',traces[candidate,0],improved['new_bounds'][candidate,0])
            leq(f'old_improved_cap:{candidate}',traces[candidate,2],improved['new_bounds'][candidate,2])
            summaries={}
            for variant,name in enumerate(VARIANTS):
                leq(f'actual_feature_error:{candidate}:{name}',np.abs(saved['actual_feature_error'][candidate]),features[candidate,variant])
                uppers[candidate,variant]=bound_upper(features[candidate,variant])
                gaps[candidate,variant]=saved['budget']-uppers[candidate,variant]
                summaries[name]=dict(feature_bound_inf=summarize(features[candidate,variant].max(axis=-1)),
                    mean_U=float(uppers[candidate,variant].mean()),mean_gap=float(gaps[candidate,variant].mean()),
                    batch_sufficient=bool(gaps[candidate,variant].mean()>1e-10),
                    batch_exceeds_additional_margin=bool(gaps[candidate,variant].mean()>2e-10),
                    individual_sufficient=int(np.count_nonzero(gaps[candidate,variant]>1e-10)))
            m=metrics[candidate]
            candidates.append(dict(candidate=candidate,majorants=summaries,
                final_actual_population_l1=summarize(m[:,-1,:,8]),max_reconstruction_error_l1=float(m[...,12].max()),
                max_nu_l1=float(m[...,13].max()),within_step_cancellation=ratio_summary(m[...,5],m[...,3]+m[...,4]),
                final_history_cancellation=ratio_summary(m[:,-1,:,9],m[:,-1,:,15]),
                final_channel_cancellation=ratio_summary(m[:,-1,:,9],m[:,-1,:,10]+m[:,-1,:,11]),
                mass_to_coarse=ratio_summary(m[...,1],m[...,0]),spatial_to_mass=ratio_summary(m[...,2],m[...,1])))
            for n in range(32):
                examples.append(dict(candidate=candidate,position=n,sample=int(saved['samples'][n]),label=int(labels[n]),
                    variants={name:dict(U=float(uppers[candidate,v,n]),gap=float(gaps[candidate,v,n]),
                        feature_bound=features[candidate,v,n].tolist(),sufficient=bool(gaps[candidate,v,n]>1e-10)) for v,name in enumerate(VARIANTS)},
                    final_population_l1=m[n,-1,:,8].tolist(),final_signed_l1=m[n,-1,:,9].tolist(),
                    final_forcing_norm_sum=m[n,-1,:,15].tolist(),max_nu_l1=float(m[n,...,13].max())))
            # Persist each complete candidate before advancing to the next one.
            np.savez_compressed(OUT/f'candidate_{candidate:02}.npz',candidate_id=np.array(candidate),
                samples=saved['samples'],labels=labels,metric_names=np.array(METRICS),metrics=m,
                signed_reconstruction=signed[candidate],final_split_reconstruction=split_final[candidate],
                majorants=traces[candidate],feature_bounds=features[candidate],upper_U=uppers[candidate],
                gap=gaps[candidate],cap_flags=cap_flags[candidate],bound_coefficients=bound_coefficients[candidate])
            counts['candidates_complete']+=1
            print(json.dumps(dict(candidate_complete=candidate)),flush=True)
        summary=dict(
            path_conditioned=dict(mass_to_unit_column=ratio_summary(metrics[...,1],metrics[...,0]),
                spatial_to_mass=ratio_summary(metrics[...,2],metrics[...,1]),
                signed_forcing_to_split=ratio_summary(metrics[...,5],metrics[...,3]+metrics[...,4]),
                final_signed_to_accumulated_forcing=ratio_summary(metrics[:,:,-1,:,9],metrics[:,:,-1,:,15]),
                final_signed_to_channels=ratio_summary(metrics[:,:,-1,:,9],metrics[:,:,-1,:,10]+metrics[:,:,-1,:,11]),
                max_reconstruction_error_l1=float(metrics[...,12].max()),max_nu_l1=float(metrics[...,13].max()),
                max_forcing_operator_error_l1=float(metrics[...,7].max()),max_forcing_mass_defect=float(metrics[...,6].max()),
                final_actual_population_l1=summarize(metrics[:,:,-1,:,8])),
            reference=dict(active_mass=summarize(active_mass),age0=summarize(release),gamma=summarize(gamma),
                max_native_mass_defect=float(np.max(np.abs(observed_reference_mass-1))),
                max_analytic_operator_discrepancy_l1=float(reference_operator_error.max())),
            majorants={name:dict(batch_sufficient=sum(c['majorants'][name]['batch_sufficient'] for c in candidates),
                individual_sufficient=int(np.count_nonzero(gaps[:,v]>1e-10)),
                individual_exceeds_additional_margin=int(np.count_nonzero(gaps[:,v]>2e-10)),
                feature_bound_inf=summarize(features[:,v].max(axis=-1)),upper_U=summarize(uppers[:,v]),gap=summarize(gaps[:,v])) for v,name in enumerate(VARIANTS)},
            new_cap_vs_improved=ratio_summary(features[:,2].max(axis=-1),improved['new_feature_bounds'][:,2].max(axis=-1)),
            new_cap_vs_original=ratio_summary(features[:,2].max(axis=-1),saved['feature_bounds'][:,2].max(axis=-1)),
            candidate_mass_defect_max=max(observed_candidate_mass_max))
        jwrite(OUT/'SUMMARY.json',summary)
        for item in freeze['files']+freeze['inputs']:
            p=Path(item['path']) if item.get('absolute') else ROOT/item['path']
            require('unchanged:'+item['path'],p.stat().st_size==item['bytes'] and digest(p)==item['sha256'])
        require('fixed_scope_counts',counts['analytic_transition_vector_cell_updates']==419840 and
                counts['reference_deposition_points']==10240 and counts['candidate_deposition_points']==81920 and
                counts['majorant_cell_updates']==245760 and counts['candidates_complete']==8)
        require('bounded_outputs',sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())<=128*1024**2)
    except BaseException as exc:
        errors.append(dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc()))
    finally:
        signal.alarm(0)
    # Persist completed-prefix summaries even if a later candidate fails.
    with (OUT/'PAIRED_EXAMPLES.jsonl').open('x') as f:
        for row in examples:f.write(json.dumps(row,allow_nan=False)+'\n')
    jwrite(OUT/'CANDIDATES.json',candidates)
    jwrite(OUT/'CHECKS.json',checks)
    jwrite(OUT/'ERRORS.json',errors)
    report=dict(experiment_id=ID,complete=counts['candidates_complete']==8,
        passed_consistency=not failures and not errors,check_count=len(checks),failed_checks=failures,errors=errors,
        counts=counts,environment=environment,wall_seconds=time.perf_counter()-wall0,cpu_seconds=time.process_time()-cpu0,
        scope='Fixed full round0 saved-population binary64 analysis. Conditional paths and ideal-domain residual-only majorants are separate. Not a native interval certificate or a new training comparison.')
    jwrite(OUT/'REPORT.json',report)
    files=[dict(path=str(p.relative_to(OUT)),bytes=p.stat().st_size,sha256=digest(p)) for p in sorted(OUT.rglob('*')) if p.is_file()]
    jwrite(OUT/'OUTPUT_MANIFEST.json',dict(files=files,excludes=['OUTPUT_MANIFEST.json']))
    print(json.dumps(dict(complete=report['complete'],passed_consistency=report['passed_consistency'],
        checks=len(checks),failed=len(failures),errors=len(errors),counts=counts,
        wall_seconds=report['wall_seconds'],cpu_seconds=report['cpu_seconds'])))
    return 0 if report['complete'] and report['passed_consistency'] else 1


if __name__=='__main__':
    sys.exit(main())
