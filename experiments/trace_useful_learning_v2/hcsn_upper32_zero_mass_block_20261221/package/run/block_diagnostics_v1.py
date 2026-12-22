#!/usr/bin/env python3
"""Frozen posterior zero-mass block diagnostic. No native/model/solver calls."""
import time
WALL_START, CPU_START = time.perf_counter(), time.process_time()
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
for _name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_name]='1'
import numpy as np

ROOT=Path(__file__).resolve().parent
OBS=Path('/workspace/scratch/d01ae8c518bc/upper32-population-observation-round0-v1')
PRIOR=Path('/tmp/hepta-upper32-population-weighted-analysis-d01ae8c518bc-v2')
OUT=ROOT/'execution-v1'
ID='upper32-zero-mass-block-round0-d01ae8c518bc-v1'
DT,H,DIFFUSION,MU=.0125,.05,.03125,-.5
LOW,HIGH,RESET,RHO=-.45,-.05,.2,1.5
SPAN=HIGH-LOW
ATOL,RTOL=1e-10,2e-12
PIVOT=20
INTERVALS=((0,25),(25,50),(50,75),(75,80),(0,40),(40,80),(0,80))
PARTITIONS=((0,1,2,3),(4,5),(6,))
PAIR_J,PAIR_K=np.triu_indices(48,k=1)
PAIR_BATCH=16


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jwrite(path,value):
    with path.open('x') as f:
        json.dump(value,f,indent=2,allow_nan=False)
        f.write('\n')


def norm1(value):
    return np.sum(np.abs(value),axis=-1)


def project(value):
    out=value.copy()
    out[...,PIVOT]-=np.sum(value,axis=-1)
    return out


def summary(value):
    a=np.asarray(value,dtype=np.float64).ravel()
    if not np.all(np.isfinite(a)):raise ValueError('nonfinite summary')
    return dict(count=int(a.size),minimum=float(a.min()),median=float(np.median(a)),
                mean=float(a.mean()),p95=float(np.quantile(a,.95)),maximum=float(a.max()))


def ratio_summary(a,b):
    a,b=np.broadcast_arrays(a,b);valid=b>0
    return dict(defined=summary(a[valid]/b[valid]) if np.any(valid) else dict(count=0),
                zero_denominator_count=int(np.count_nonzero(~valid)),
                zero_denominator_nonzero_numerator=int(np.count_nonzero((~valid)&(a!=0))),
                undefined_representation='null; excluded from numerical distribution')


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


def build_blocks(velocity,deposit,forcing,role,counts):
    """P is stored as [interval,sample,cell,input_basis,output_state]."""
    matrices=np.empty((7,32,4,48,48))
    block_forcing=np.zeros((7,32,4,48))
    starts=sorted({a for a,_ in INTERVALS})
    for start in starts:
        wanted={b:i for i,(a,b) in enumerate(INTERVALS) if a==start}
        vector_count=49 if forcing is not None else 48
        current=np.zeros((32,4,vector_count,48))
        current[...,:48,:]=np.eye(48)
        for t in range(start,max(wanted)):
            current=transition_action(current,velocity[:,t,:,None],deposit[:,t,:,None,:])
            counts[role+'_sparse_vector_actions']+=32*4*vector_count
            if forcing is not None:current[...,48,:]+=forcing[:,t]
            if t+1 in wanted:
                i=wanted[t+1]
                matrices[i]=current[...,:48,:]
                if forcing is not None:block_forcing[i]=current[...,48,:]
    return matrices,block_forcing


def matrix_diagnostics(matrices,role,counts,check,leq):
    column_mass=np.sum(matrices,axis=-1)
    row_minmax=np.stack((matrices.min(axis=-2),matrices.max(axis=-2)))
    deltas=np.empty((2,7,32,4))
    pairs=np.empty((2,7,32,4,2),dtype=np.int16)
    witnesses=np.empty((2,7,32,4,2,48))
    hashes=np.empty((7,32,4),dtype='S64')
    projected_defect=np.empty((7,32,4))
    for block in range(7):
        p=matrices[block].reshape(128,48,48)
        masses=column_mass[block].reshape(128,48)
        for first in range(0,128,PAIR_BATCH):
            last=min(first+PAIR_BATCH,128)
            chunk=p[first:last]
            q=chunk.copy();q[...,PIVOT]-=masses[first:last]
            projected_defect[block].reshape(128)[first:last]=np.max(np.abs(np.sum(q,axis=-1)),axis=-1)
            for mode,columns in enumerate((chunk,q)):
                differences=columns[:,PAIR_J,:]-columns[:,PAIR_K,:]
                distances=.5*np.sum(np.abs(differences),axis=-1)
                winners=np.argmax(distances,axis=-1)
                indices=np.arange(last-first)
                deltas[mode,block].reshape(128)[first:last]=distances[indices,winners]
                jp,kp=PAIR_J[winners],PAIR_K[winners]
                pairs[mode,block].reshape(128,2)[first:last]=np.stack((jp,kp),axis=-1)
                witnesses[mode,block].reshape(128,2,48)[first:last]=np.stack((chunk[indices,jp],chunk[indices,kp]),axis=-2)
                counts['pair_l1_norms']+=(last-first)*1128
                counts['absolute_difference_terms']+=(last-first)*1128*48
            counts['column_pairs']+=(last-first)*1128
            counts['projected_columns']+=(last-first)*48
            counts['matrix_count']+=last-first
        for n in range(128):
            hashes[block].reshape(128)[n]=hashlib.sha256(np.asarray(p[n],dtype='<f8').tobytes(order='C')).hexdigest().encode()
        check(role+':matrix_nonnegative:'+str(block),np.min(p)>=0,minimum=float(np.min(p)))
        check(role+':matrix_finite:'+str(block),np.all(np.isfinite(p)))
        leq(role+':plain_coefficient:'+str(block),deltas[0,block],1.)
        correction=.5*(column_mass[block].max(axis=-1)-column_mass[block].min(axis=-1))
        leq(role+':projected_vs_plain:'+str(block),deltas[1,block],deltas[0,block]+correction)
    return dict(delta=deltas,witness_pairs=pairs,witness_original_columns=witnesses,
        matrix_sha256=hashes,column_mass=column_mass,row_minmax=row_minmax,
        minimum_entry=matrices.min(axis=(-1,-2)),
        maximum_column_mass_defect=np.max(np.abs(column_mass-1),axis=-1),
        maximum_projected_column_mass_defect=projected_defect)


def dense_action(matrix,value,category,counts):
    counts[category]+=math.prod(value.shape[:-1])
    return np.einsum('...io,...i->...o',matrix,value,optimize=False)


def verify_pins(freeze,require,label):
    for entry in freeze['files']+freeze['inputs']:
        p=Path(entry['path']) if entry.get('absolute') else ROOT/entry['path']
        require(label+':'+entry['path'],p.is_file() and not p.is_symlink() and
                p.stat().st_size==entry['bytes'] and digest(p)==entry['sha256'])


def main():
    if sys.argv[1:]!=['--run-frozen-once']:
        print('Prepared only; execute once after independent source review.')
        return 2
    disk=os.statvfs(ROOT);available=disk.f_bavail*disk.f_frsize
    if available<512*1024**2:raise RuntimeError('less than 512 MiB output space')
    OUT.mkdir(exist_ok=False)
    np.seterr(over='raise',invalid='raise',divide='raise')
    affinity_before=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{affinity_before[0]})
    limits=[]
    for key,requested in [(resource.RLIMIT_AS,2*1024**3),(resource.RLIMIT_CPU,180),(resource.RLIMIT_FSIZE,64*1024**2)]:
        previous=resource.getrlimit(key)
        cap=requested if previous[1]==resource.RLIM_INFINITY else min(requested,previous[1])
        resource.setrlimit(key,(cap,cap));limits.append(dict(key=key,actual=list(resource.getrlimit(key))))
    environment=dict(platform=platform.platform(),python=sys.version,numpy=np.__version__,byteorder=sys.byteorder,
        affinity_before=affinity_before,affinity_actual=sorted(os.sched_getaffinity(0)),limits=limits,
        output_available_bytes=available)
    jwrite(OUT/'START.json',dict(experiment_id=ID,environment=environment,unix_ns=time.time_ns(),pid=os.getpid()))
    checks,failures,errors,candidates=[],[],[],[]
    reference_summary=None
    counts=dict(reference_sparse_vector_actions=0,candidate_sparse_vector_actions=0,
        dense_endpoint_actions=0,dense_composition_actions=0,matrix_count=0,column_pairs=0,
        pair_l1_norms=0,absolute_difference_terms=0,projected_columns=0,
        reference_B3_points=0,candidate_B3_points=0,reference_complete=0,candidates_complete=0,
        native_forward_calls=0,native_law_calls=0,training_updates=0,target_solves=0,
        regression_solves=0,body_vjp=0,body_jvp=0,ce_evaluations=0,cloud_requests=0)

    def check(name,okay,**detail):
        row=dict(name=name,passed=bool(okay),**detail);checks.append(row)
        if not okay:failures.append(row)

    def require(name,okay,**detail):
        check(name,okay,**detail)
        if not okay:raise ValueError(name)

    def close(name,left,right):
        a,b=np.asarray(left),np.asarray(right)
        require('shape:'+name,a.shape==b.shape,actual=list(a.shape),expected=list(b.shape))
        error=np.abs(a-b)
        check(name,np.all(np.isfinite(a)) and np.all(np.isfinite(b)) and
              np.all(error<=ATOL+RTOL*np.maximum(np.abs(a),np.abs(b))),
              maximum_absolute_error=float(error.max()) if error.size else 0.,atol=ATOL,rtol=RTOL)

    def leq(name,left,right):
        a,b=np.broadcast_arrays(left,right)
        check(name,np.all(np.isfinite(a)) and np.all(np.isfinite(b)) and
              np.all(a-b<=ATOL+RTOL*np.maximum(np.abs(a),np.abs(b))),
              maximum_excess=float(np.max(a-b)),atol=ATOL,rtol=RTOL)

    def output_budget():
        total=sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file())
        require('output_budget:'+str(counts['candidates_complete']),total<=64*1024**2,bytes=total)

    try:
        def timed_out(_signum,_frame):
            raise TimeoutError('fixed 240-second diagnostic wall budget reached')
        signal.signal(signal.SIGALRM,timed_out);signal.alarm(240)
        freeze=json.loads((ROOT/'FREEZE.json').read_bytes())
        verify_pins(freeze,require,'before')
        require('fixed_intervals_and_pair_roster',len(INTERVALS)==7 and len(PAIR_J)==1128 and
            sum(max(b for a,b in INTERVALS if a==s)-s for s in sorted({a for a,b in INTERVALS}))==175)
        obs_result=json.loads((OBS/'execution-v1/RESULT.json').read_bytes())
        parity=json.loads((OBS/'execution-v1/OBSERVATION_PARITY.json').read_bytes())
        old_report=json.loads((PRIOR/'execution-v2/REPORT.json').read_bytes())
        require('completed_saved_inputs',obs_result['status']=='observed_and_parity_passed' and
            obs_result['scientific_retries']==0 and parity['status']=='parity_passed' and not parity['failures'] and
            old_report['complete'] and old_report['passed_consistency'] and old_report['counts']['candidates_complete']==8)

        def stream(name,kind):
            shape=(32,81,4,56) if kind=='state' else (32,80,4,6)
            path=OBS/f'execution-v1/native/{name}-{kind}.f64le'
            require('stream_size:'+name+':'+kind,path.stat().st_size==8*math.prod(shape))
            x=np.memmap(path,dtype='<f8',mode='r',shape=shape)
            require('stream_finite:'+name+':'+kind,np.all(np.isfinite(x)))
            if kind=='state':
                require('population_nonnegative:'+name,np.min(x[...,1:49])>=0)
                require('escape_zero:'+name,np.all(x[...,49]==0))
                require('boundary_domain:'+name,np.all((x[...,0]>=LOW)&(x[...,0]<=HIGH)))
            else:leq('velocity_domain:'+name,np.abs(x[...,1]),RHO*SPAN)
            return x

        reference=stream('reference-upper','state');reference_step=stream('reference-upper','step')
        pref=reference[...,1:49]
        active=pref[:,:-1,:,:40]
        release=pref[:,:-1,:,40]
        h_active=np.empty_like(active)
        h_active[...,0]=active[...,0]+active[...,1]
        h_active[...,1:39]=active[...,2:40]-active[...,:38]
        h_active[...,39]=-(active[...,38]+active[...,39])
        reference_deposit=deposition(reference[:,1:,:,0]);counts['reference_B3_points']=32*80*4
        matrices,_=build_blocks(reference_step[...,1],reference_deposit,None,'reference',counts)
        ref_diag=matrix_diagnostics(matrices,'reference',counts,check,leq)
        ref_defect=np.empty((7,32,4,48))
        for block,(start,end) in enumerate(INTERVALS):
            predicted=dense_action(matrices[block],pref[:,start],'dense_endpoint_actions',counts)
            ref_defect[block]=predicted-pref[:,end]
            close('reference_endpoint:'+str(block),predicted,pref[:,end])
        reference_summary=dict(delta_plain=summary(ref_diag['delta'][0]),delta_projected=summary(ref_diag['delta'][1]),
            maximum_endpoint_error_l1=float(norm1(ref_defect).max()),
            maximum_matrix_mass_defect=float(ref_diag['maximum_column_mass_defect'].max()),
            coefficient_scope='Reference controls can be computed from the forced target path; current recordings are retrospective, not a fresh confirmation set.')
        np.savez_compressed(OUT/'reference.npz',intervals=np.asarray(INTERVALS,dtype=np.int16),
            endpoint_defect=ref_defect,**ref_diag)
        counts['reference_complete']=1;output_budget()
        del matrices,ref_defect,ref_diag
        print(json.dumps(dict(reference_complete=True)),flush=True)

        block_metric_names=np.array(['projected_forcing_l1','projected_block_residual_l1',
            'projected_pivot_l1','mass_term','extra_A','actual_e_l1','actual_z_l1',
            'cumulative_forcing_l1','prior_nu_norm_sum','block_forcing_l1',
            'block_residual_l1','endpoint_identity_error_l1'])
        for candidate in range(8):
            with np.load(PRIOR/f'execution-v2/candidate_{candidate:02}.npz',allow_pickle=False) as z:
                saved={k:z[k] for k in ['candidate_id','samples','labels','signed_reconstruction','metrics','metric_names']}
            require('candidate_id:'+str(candidate),int(saved['candidate_id'])==candidate)
            require('samples:'+str(candidate),np.array_equal(saved['samples'],[(37*j+17)%1000 for j in range(32)]))
            require('saved_shapes:'+str(candidate),saved['signed_reconstruction'].shape==(32,81,4,48) and
                    saved['metrics'].shape==(32,80,4,20))
            force_column=saved['metric_names'].tolist().index('forcing_norm_cumulative')
            nu_column=saved['metric_names'].tolist().index('nu_norm_cumulative')
            observed=stream(f'candidate-{candidate:02}-upper','state')
            step=stream(f'candidate-{candidate:02}-upper','step')
            population=observed[...,1:49]
            require('identical_initial_population:'+str(candidate),
                np.array_equal(population[:,0].view(np.uint64),pref[:,0].view(np.uint64)))
            require('initial_saved_signed_zero:'+str(candidate),np.all(saved['signed_reconstruction'][:,0]==0))
            deposit=deposition(observed[:,1:,:,0]);counts['candidate_B3_points']+=32*80*4
            fv=np.zeros((32,80,4,48));fr=np.zeros_like(fv)
            fv[...,:40]=(DT/(2*H)*(step[...,1]-reference_step[...,1]))[...,None]*h_active
            fr[...,:40]=release[...,None]*(deposit-reference_deposit)
            forcing=fv+fr
            matrices,g=build_blocks(step[...,1],deposit,forcing,'candidate',counts)
            name=f'candidate-{candidate:02}'
            diag=matrix_diagnostics(matrices,name,counts,check,leq)
            residual=np.empty_like(g);pivots=np.empty_like(g)
            masses=np.empty((2,7,32,4))
            block_metrics=np.empty((7,32,4,len(block_metric_names)))
            for block,(start,end) in enumerate(INTERVALS):
                ea=population[:,start]-pref[:,start]
                eb=population[:,end]-pref[:,end]
                pe=dense_action(matrices[block],ea,'dense_endpoint_actions',counts)
                residual[block]=eb-pe-g[block]
                pivots[block]=matrices[block,...,PIVOT,:]
                ma,mb=np.sum(ea,axis=-1),np.sum(eb,axis=-1)
                masses[0,block]=ma;masses[1,block]=mb
                gn=norm1(project(g[block]));un=norm1(project(residual[block]))
                pn=norm1(project(pivots[block]));mass_term=np.abs(ma)*pn
                extra=mass_term+gn+un
                e_norm,z_norm=norm1(eb),norm1(project(eb))
                cumulative=saved['metrics'][:,end-1,:,force_column].copy()
                previous_nu=saved['metrics'][:,end-1,:,nu_column].copy()
                if start:
                    cumulative-=saved['metrics'][:,start-1,:,force_column]
                    previous_nu-=saved['metrics'][:,start-1,:,nu_column]
                identity_error=norm1(pe+g[block]+residual[block]-eb)
                block_metrics[block]=np.stack((gn,un,pn,mass_term,extra,e_norm,z_norm,
                    cumulative,previous_nu,norm1(g[block]),norm1(residual[block]),identity_error),axis=-1)
                close(name+':endpoint_identity:'+str(block),pe+g[block]+residual[block],eb)
                leq(name+':projected_block_bound:'+str(block),z_norm,
                    diag['delta'][1,block]*norm1(project(ea))+extra)
                leq(name+':signed_forcing_vs_sum:'+str(block),norm1(g[block]),cumulative)

            boundary_valid=np.zeros((3,5),dtype=np.bool_)
            composition=np.zeros((3,5,32,4,48))
            composition_error=np.zeros((3,5,32,4))
            bounds_z=np.zeros((2,3,5,32,4))
            bounds_e=np.zeros_like(bounds_z)
            partition_summaries=[]
            for partition,blocks in enumerate(PARTITIONS):
                boundary_valid[partition,0]=True
                x=np.zeros((32,4,48))
                e0=population[:,0]-pref[:,0]
                initial_z=norm1(project(e0));initial_m=np.abs(np.sum(e0,axis=-1))
                bounds_z[:,partition,0]=initial_z
                bounds_e[:,partition,0]=initial_z+initial_m
                for position,block in enumerate(blocks,1):
                    end=INTERVALS[block][1]
                    x=dense_action(matrices[block],x,'dense_composition_actions',counts)+g[block]
                    composition[partition,position]=x
                    composition_error[partition,position]=norm1(x-saved['signed_reconstruction'][:,end])
                    close(name+f':ordered_composition:{partition}:{position}',x,saved['signed_reconstruction'][:,end])
                    d=diag['delta'][1,block];extra=block_metrics[block,...,4]
                    bounds_z[0,partition,position]=d*bounds_z[0,partition,position-1]+extra
                    bounds_z[1,partition,position]=np.maximum(1.,d)*bounds_z[1,partition,position-1]+extra
                    bounds_e[:,partition,position]=bounds_z[:,partition,position]+np.abs(masses[1,block])
                    boundary_valid[partition,position]=True
                    leq(name+f':mix_vs_none:{partition}:{position}',bounds_e[0,partition,position],bounds_e[1,partition,position])
                    leq(name+f':actual_vs_mix:{partition}:{position}',block_metrics[block,...,5],bounds_e[0,partition,position])
                final=len(blocks)
                partition_summaries.append(dict(block_length=[25,40,80][partition],
                    final_mix=summary(bounds_e[0,partition,final]),final_no_contraction=summary(bounds_e[1,partition,final]),
                    mix_to_no_contraction=ratio_summary(bounds_e[0,partition,final],bounds_e[1,partition,final]),
                    mix_to_prior_forcing_sum=ratio_summary(bounds_e[0,partition,final],saved['metrics'][:,-1,:,force_column]),
                    actual_final_population_l1=summary(block_metrics[blocks[-1],...,5]),
                    maximum_ordered_composition_error_l1=float(composition_error[partition,:final+1].max()),
                    scope='Posterior block forcing and observed mass/residual; no prospective feature or CE claim.'))
            require(name+':block80_zero_initial_no_delta_effect',
                np.array_equal(bounds_z[0,2,1].view(np.uint64),bounds_z[1,2,1].view(np.uint64)) and
                np.array_equal(bounds_e[0,2,1].view(np.uint64),bounds_e[1,2,1].view(np.uint64)))
            intervals_summary=[dict(start=start,end=end,delta_plain=summary(diag['delta'][0,block]),
                delta_projected=summary(diag['delta'][1,block]),
                binary64_projected_less_than_one=int(np.count_nonzero(diag['delta'][1,block]<1.)))
                for block,(start,end) in enumerate(INTERVALS)]
            item=dict(candidate=candidate,intervals=intervals_summary,partitions=partition_summaries,
                block_forcing_to_prior_sum=ratio_summary(block_metrics[...,9],block_metrics[...,7]),
                maximum_block_residual_l1=float(block_metrics[...,10].max()),
                maximum_matrix_mass_defect=float(diag['maximum_column_mass_defect'].max()),
                maximum_forcing_mass_defect=float(np.max(np.abs(np.sum(forcing,axis=-1)))))
            np.savez_compressed(OUT/f'candidate_{candidate:02}.npz',candidate_id=np.array(candidate),
                samples=saved['samples'],labels=saved['labels'],intervals=np.asarray(INTERVALS,dtype=np.int16),
                block_lengths=np.array([25,40,80],dtype=np.int16),block_metric_names=block_metric_names,
                block_metrics=block_metrics,block_forcing=g,block_residual=residual,pivot_columns=pivots,
                endpoint_mass=masses,boundary_valid=boundary_valid,bounds_z=bounds_z,bounds_e=bounds_e,
                composition=composition,composition_error_l1=composition_error,**diag)
            candidates.append(item);counts['candidates_complete']+=1;output_budget()
            del matrices,g,diag,residual,pivots,composition,forcing,fv,fr
            print(json.dumps(dict(candidate_complete=candidate)),flush=True)

        counts['total_sparse_vector_actions']=counts['reference_sparse_vector_actions']+counts['candidate_sparse_vector_actions']
        counts['total_dense_matrix_vector_actions']=counts['dense_endpoint_actions']+counts['dense_composition_actions']
        counts['dense_multiplication_terms']=48*48*counts['total_dense_matrix_vector_actions']
        expected=dict(reference_sparse_vector_actions=1075200,candidate_sparse_vector_actions=8780800,
            total_sparse_vector_actions=9856000,dense_endpoint_actions=8064,dense_composition_actions=7168,
            total_dense_matrix_vector_actions=15232,dense_multiplication_terms=35094528,
            matrix_count=8064,column_pairs=9096192,pair_l1_norms=18192384,
            absolute_difference_terms=873234432,projected_columns=387072,
            reference_B3_points=10240,candidate_B3_points=81920,reference_complete=1,candidates_complete=8)
        for key,value in expected.items():require('planned_count:'+key,counts[key]==value,actual=counts[key],expected=value)
        verify_pins(freeze,require,'after')
        output_budget()
    except BaseException as exc:
        errors.append(dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc()))
    finally:
        signal.alarm(0)
    jwrite(OUT/'REFERENCE_SUMMARY.json',reference_summary)
    jwrite(OUT/'CANDIDATES.json',candidates)
    jwrite(OUT/'CHECKS.json',checks)
    jwrite(OUT/'ERRORS.json',errors)
    report=dict(experiment_id=ID,complete=counts['reference_complete']==1 and counts['candidates_complete']==8,
        passed_consistency=not errors and not failures,check_count=len(checks),failed_checks=failures,errors=errors,
        counts=counts,environment=environment,wall_seconds=time.perf_counter()-WALL_START,
        cpu_seconds=time.process_time()-CPU_START,
        scope='Saved-control posterior population block diagnostic in binary64. No prospective/native interval/feedback/feature/CE qualification.')
    jwrite(OUT/'REPORT.json',report)
    files=[dict(path=str(p.relative_to(OUT)),bytes=p.stat().st_size,sha256=digest(p)) for p in sorted(OUT.rglob('*')) if p.is_file()]
    jwrite(OUT/'OUTPUT_MANIFEST.json',dict(files=files,excludes=['OUTPUT_MANIFEST.json']))
    print(json.dumps(dict(complete=report['complete'],passed_consistency=report['passed_consistency'],
        checks=len(checks),failed=len(failures),errors=len(errors),counts=counts,
        wall_seconds=report['wall_seconds'],cpu_seconds=report['cpu_seconds'])))
    return 0 if report['complete'] and report['passed_consistency'] else 1


if __name__=='__main__':
    sys.exit(main())
