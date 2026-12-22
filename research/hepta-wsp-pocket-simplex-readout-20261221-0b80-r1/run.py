"""Frozen small probability readout. --profile-only never reads sample data.

Fitting/scoring require FROZEN_APPROVED_ONCE. No Torch, encoder, neural-tail or
native API is imported. Exact bounds concern feasible dyadic matrices under
the exact original-row target, never near-simplex F64 matrices.
"""
from __future__ import annotations
import os
import sys
import time
import signal
import resource
GUARD_START=time.monotonic_ns()
CPU_START=time.process_time_ns()
resource.setrlimit(resource.RLIMIT_CPU,(10,10))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024*1024,2*1024*1024))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
def alarm_handler(_sig,_frame):
    raise TimeoutError('GUARDED_WALL_LIMIT_20_SECONDS')
signal.signal(signal.SIGALRM,alarm_handler)
signal.alarm(20)
if hasattr(os,'sched_getaffinity'):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})

import argparse
import gzip
import hashlib
import json
import math
import platform
import struct
import traceback
from contextlib import ExitStack
from fractions import Fraction as F
from pathlib import Path

K=7
NTRAIN=32
ITERATIONS=1024
GRID=1<<23
LAMBDA=F(1,32)
REG=LAMBDA/K
MAX_OUTPUT=2*1024*1024
COUNTS={}
PHASES=[]
ENV_KEYS=('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
          'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','CUDA_VISIBLE_DEVICES',
          'HIP_VISIBLE_DEVICES','ROCR_VISIBLE_DEVICES')

def count(key,n=1):
    COUNTS[key]=COUNTS.get(key,0)+n

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def jb(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,
                       separators=(',',':'),allow_nan=False)+'\n').encode()

def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    assert len(raw)<=MAX_OUTPUT
    with path.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())

def snap():
    return {'guarded_wall_ns':time.monotonic_ns()-GUARD_START,
            'cpu_ns_since_guard':time.process_time_ns()-CPU_START,
            'process_cpu_ns':time.process_time_ns(),
            'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'counts':dict(sorted(COUNTS.items()))}

def mark(name):
    PHASES.append({'phase':name,**snap()})

def fraction(v):
    return F(*v.as_integer_ratio())

def qrecord(q):
    assert max(q.numerator.bit_length(),q.denominator.bit_length())<=11000
    return str(q)

def fsum(values):
    values=list(values);count('fsum_calls');count('fsum_input_terms',len(values))
    return math.fsum(values)

def dot(x,y):
    assert len(x)==len(y)
    count('float_dot_multiply_terms',len(x));count('float_dot_calls')
    return fsum(a*b for a,b in zip(x,y))

def exact_dot(x,y):
    count('Fraction_dot_multiply_terms',len(x));count('Fraction_dot_calls')
    return sum((a*b for a,b in zip(x,y)),F())

def matrix_bytes(t):
    return struct.pack('<49d',*(v for row in t for v in row))

def profile():
    """Read interpreter/images/fds only; no arrays, normalization or fitting."""
    paths={str(Path(sys.executable).resolve())}
    for line in Path('/proc/self/maps').read_text().splitlines():
        parts=line.split(None,5)
        if len(parts)==6 and parts[5].startswith('/'):
            path=parts[5]
            assert not path.endswith(' (deleted)'),'DELETED_MAPPED_IMAGE'
            paths.add(str(Path(path).resolve()))
    images=[];total=0
    for name in sorted(paths):
        p=Path(name);size=p.stat().st_size;total+=size
        assert total<=64*1024*1024,'NUMERIC_IMAGE_READ_CAP'
        h=hashlib.sha256()
        with p.open('rb') as f:
            while chunk:=f.read(65536):h.update(chunk)
        images.append({'path':name,'bytes':size,'sha256':h.hexdigest()})
    fds=[]
    for p in sorted(Path('/proc/self/fd').iterdir(),key=lambda p:int(p.name)):
        try:target=os.readlink(p)
        except FileNotFoundError:continue
        fds.append({'fd':int(p.name),'target':target})
    assert not any(any(s in x['target'] for s in ('/dev/kfd','/dev/dri/','/dev/nvidia')) for x in fds),'DEVICE_FD_OPEN'
    assert sys.float_info.radix==2 and sys.float_info.mant_dig==53
    stable={'schema':'hepta-simplex-stdlib-numeric-profile-v1','python':sys.version,
            'executable':str(Path(sys.executable).resolve()),'machine':platform.machine(),
            'platform':sys.platform,'byteorder':sys.byteorder,
            'float_info':list(sys.float_info),'int_info':list(sys.int_info),
            'pinned_affinity':sorted(os.sched_getaffinity(0)),
            'environment':{k:os.environ.get(k) for k in ENV_KEYS},
            'isolated':sys.flags.isolated,'no_site':sys.flags.no_site,
            'numeric_images':images,'numeric_image_bytes':total,
            'external_numeric_packages':[],
            'float_order':'explicit Python scalar products and math.fsum; no BLAS/FMA API',
            'Fraction_scope':'exact raw F32 normalization and feasible dyadic matrices'}
    return {'stable':stable,'stable_sha256':sha(jb(stable)),'open_fds':fds,
            'home':str(Path.home()),'guard_snapshot':snap()}

def normalize_input(raw):
    vals=list(struct.unpack('<7f',raw))
    assert all(math.isfinite(x) and 0<=x<=1 for x in vals)
    r=[fraction(x) for x in vals];s=sum(r,F());assert s>0
    p=[x/s for x in r];assert sum(p,F())==1
    count('exact_input_normalization_rows');count('exact_input_normalization_divisions',K)
    pf=[float(x) for x in p];count('Fraction_to_F64_input_conversions',K)
    return p,pf,{'raw_sum_exact':qrecord(s),
                 'F64_normalized_sum_exact':qrecord(sum(map(fraction,pf),F())),
                 'normalization':'exact raw F32 rational division, then separately rounded binary64 components'}

def project(x):
    count('simplex_projection_calls')
    order=sorted(range(K),key=lambda i:(-x[i],i))
    u=[x[i] for i in order];rho=0;theta=0.
    for j in range(1,K+1):
        threshold=(fsum(u[:j])-1.)/j;count('projection_prefix_divisions')
        if u[j-1]>threshold:rho=j;theta=threshold
    assert rho>0
    out=[max(v-theta,0.) for v in x]
    assert all(math.isfinite(v) and 0<=v<=1+1e-12 for v in out)
    assert abs(fsum(out)-1.)<=1e-12
    return out

def float_stats(p,y,t0):
    g=[[fsum(p[i][l]*p[i][m] for i in range(NTRAIN))/NTRAIN for m in range(K)] for l in range(K)]
    b=[[fsum(p[i][l] if y[i]==k else 0. for i in range(NTRAIN))/NTRAIN for l in range(K)] for k in range(K)]
    count('shared_F64_Gram_entries',49);count('shared_F64_Gram_product_terms',49*NTRAIN)
    count('shared_F64_RHS_entries',49);count('shared_F64_RHS_terms',49*NTRAIN)
    reg=float(REG)
    h=[[g[l][m]+(reg if l==m else 0.) for m in range(K)] for l in range(K)]
    a=[[b[k][l]+reg*t0[k][l] for l in range(K)] for k in range(K)]
    assert all(h[i][j]==h[j][i] for i in range(K) for j in range(K))
    # A conservative bound for the actual saved coefficient matrix, without
    # treating a rounded Gram as exactly PSD: ||2H||2 <= 2 max abs row sum.
    lipschitz=2*max(sum((abs(fraction(v)) for v in row),F()) for row in h)
    divisor=float(lipschitz)
    if fraction(divisor)<lipschitz:divisor=math.nextafter(divisor,math.inf)
    eta=1./divisor
    if fraction(eta)>1/lipschitz:eta=math.nextafter(eta,0.)
    assert fraction(eta)>0 and fraction(eta)*lipschitz<=1
    constant=1.+reg*fsum(t0[k][l]**2 for k in range(K) for l in range(K))
    step={'exact_saved_H_Lipschitz_upper':qrecord(lipschitz),
          'F64_divisor_outward':divisor,'eta':eta,
          'proof':'2*max(abs row sum) for symmetric saved H; inverse rounded downward if needed',
          'exact_PSD_of_saved_Gram_claimed':False}
    count('exact_step_bound_row_sums',7)
    return g,b,h,a,eta,constant,step

def gradient(t,h,a):
    count('F64_full_gradient_calls')
    return [[2.*(dot(t[k],[h[j][l] for j in range(K)])-a[k][l])
             for l in range(K)] for k in range(K)]

def objective(t,h,a,constant):
    quad=fsum(t[k][l]*dot(t[k],h[l]) for k in range(K) for l in range(K))
    linear=fsum(t[k][l]*a[k][l] for k in range(K) for l in range(K))
    count('F64_Gram_objective_calls');count('F64_objective_outer_product_terms',98)
    return {'saved_coefficient_quadratic':quad,'saved_coefficient_linear':linear,
            'saved_coefficient_constant':constant,
            'rounded_coefficient_objective':quad-2.*linear+constant,
            'column_mass_residual_max':max(abs(fsum(t[k][l] for k in range(K))-1.) for l in range(K))}

def solve(arm,h,a,t0,eta,constant,out):
    t=[r[:] for r in t0];start=snap()
    with gzip.open(out/(arm+'.prefixes.jsonl.gz'),'xb') as trace:
        for it in range(ITERATIONS+1):
            if it:
                if arm=='analytic_block':
                    for l in range(K):
                        u=[]
                        for k in range(K):
                            other=fsum(h[j][l]*t[k][j] for j in range(K) if j!=l)
                            count('BCD_off_diagonal_product_terms',6)
                            u.append((a[k][l]-other)/h[l][l]);count('BCD_scalar_divisions')
                        col=project(u)
                        for k in range(K):t[k][l]=col[k]
                        count('BCD_column_updates')
                    count('BCD_sweeps')
                else:
                    d=gradient(t,h,a)
                    cols=[project([t[k][l]-eta*d[k][l] for k in range(K)]) for l in range(K)]
                    t=[[cols[l][k] for l in range(K)] for k in range(K)]
                    count('PGD_step_multiply_terms',49);count('PGD_full_updates')
            record={'arm':arm,'iteration':it,'objective':objective(t,h,a,constant),
                    'global_prefix':snap(),'arm_start':start,
                    'parameter_f64_sha256':sha(matrix_bytes(t))}
            trace.write(jb(record));count('prefix_records')
    write(out/(arm+'.T_f64le'),matrix_bytes(t))
    return t

def quantize(t):
    """Normalize each saved-F64 column exactly, then fixed integer apportionment."""
    ints=[[0]*K for _ in range(K)];sums=[];errors=[];normalization=[]
    for l in range(K):
        col=[fraction(t[k][l]) for k in range(K)]
        assert all(v>=0 for v in col);s=sum(col,F());assert s>0
        normalized=[v/s for v in col];scaled=[v*GRID for v in normalized]
        floor=[v.numerator//v.denominator for v in scaled]
        remainder=GRID-sum(floor);assert 0<=remainder<K
        order=sorted(range(K),key=lambda k:(-(scaled[k]-floor[k]),k))
        for k in order[:remainder]:floor[k]+=1
        assert sum(floor)==GRID and all(0<=v<=GRID for v in floor)
        for k in range(K):
            ints[k][l]=floor[k]
            errors.append(abs(F(floor[k],GRID)-col[k]))
            normalization.append(abs(normalized[k]-col[k]))
        sums.append(qrecord(s));count('exact_grid_column_apportionments')
    q=[[F(v,GRID) for v in row] for row in ints]
    f=[[float(v) for v in row] for row in q]
    words=struct.pack('<49f',*(v for row in f for v in row))
    decoded=struct.unpack('<49f',words)
    assert all(fraction(v)==q[k][l] for (k,l),v in zip(((k,l) for k in range(K) for l in range(K)),decoded))
    assert all(sum(q[k][l] for k in range(K))==1 for l in range(K))
    count('grid_F32_in_memory_decode_words',49)
    return q,f,words,{'column_sums_before_exact':sums,'integer_denominator':GRID,
        'integer_columns':[[ints[k][l] for k in range(K)] for l in range(K)],
        'max_abs_change_from_saved_F64_exact':qrecord(max(errors)),
        'max_abs_column_normalization_change_exact':qrecord(max(normalization)),
        'ideal_column_sums_exactly_one':True,'F64_output_word_sum_guaranteed_one':False}

def exact_statistics(p,y,prior):
    g=[[sum((row[l]*row[m] for row in p),F())/NTRAIN for m in range(K)] for l in range(K)]
    b=[[sum((p[i][l] for i in range(NTRAIN) if y[i]==k),F())/NTRAIN for l in range(K)] for k in range(K)]
    h=[[g[l][m]+(REG if l==m else 0) for m in range(K)] for l in range(K)]
    a=[[b[k][l]+REG*prior[k] for l in range(K)] for k in range(K)]
    count('exact_shared_Gram_entries',49);count('exact_shared_Gram_product_terms',49*NTRAIN)
    count('exact_shared_RHS_entries',49);count('exact_shared_RHS_selected_terms',NTRAIN*K)
    return g,b,h,a

def exact_gap(t,unrepaired,p,y,prior,stats,float_coefficients,stored_binding):
    g,b,h,a=stats
    assert all(v>=0 for row in t for v in row)
    assert all(sum(t[k][l] for k in range(K))==1 for l in range(K))
    grad=[[2*(exact_dot(t[k],[h[j][l] for j in range(K)])-a[k][l])
           for l in range(K)] for k in range(K)]
    gap=sum((grad[k][l]*t[k][l] for k in range(K) for l in range(K)),F())-sum(min(grad[k][l] for k in range(K)) for l in range(K))
    assert gap>=0
    row_brier=[]
    for i,row in enumerate(p):
        q=[exact_dot(t[k],row) for k in range(K)]
        assert sum(q,F())==1
        row_brier.append(sum(((q[k]-(k==y[i]))**2 for k in range(K)),F()))
    brier=sum(row_brier,F())/NTRAIN
    reg=REG*sum(((t[k][l]-prior[k])**2 for k in range(K) for l in range(K)),F())
    gram=sum((t[k][l]*exact_dot(t[k],g[l]) for k in range(K) for l in range(K)),F())-2*sum((t[k][l]*b[k][l] for k in range(K) for l in range(K)),F())+1
    assert gram==brier
    loss=brier+reg;count('exact_FW_evaluations');count('exact_FW_original_training_row_checks',NTRAIN)
    hf,af,cf=float_coefficients
    rounded_coeff_loss=sum((t[k][l]*exact_dot(t[k],hf[l]) for k in range(K) for l in range(K)),F())-2*sum((t[k][l]*af[k][l] for k in range(K) for l in range(K)),F())+cf
    before=[[fraction(v) for v in row] for row in unrepaired]
    before_brier=sum((before[k][l]*exact_dot(before[k],g[l]) for k in range(K) for l in range(K)),F())-2*sum((before[k][l]*b[k][l] for k in range(K) for l in range(K)),F())+1
    before_reg=REG*sum(((before[k][l]-prior[k])**2 for k in range(K) for l in range(K)),F())
    before_loss=before_brier+before_reg
    before_rounded_coeff_loss=sum((before[k][l]*exact_dot(before[k],hf[l]) for k in range(K) for l in range(K)),F())-2*sum((before[k][l]*af[k][l] for k in range(K) for l in range(K)),F())+cf
    count('exact_unrepaired_F64_objective_comparisons')
    return {'scope':'exact normalized original F32 P; exact target/regularizer; feasible dyadic T',
        'stored_matrix_binding':stored_binding,
        'mean_brier_exact':qrecord(brier),'regularizer_exact':qrecord(reg),
        'objective_exact':qrecord(loss),'FW_gap_exact':qrecord(gap),
        'global_optimum_lower_bound_exact':qrecord(loss-gap),
        'global_optimum_upper_bound_exact':qrecord(loss),
        'original_row_and_Gram_objectives_equal':True,
        'saved_F64_coefficient_objective_evaluated_exactly':qrecord(rounded_coeff_loss),
        'saved_coefficient_minus_original_row_objective_exact':qrecord(rounded_coeff_loss-loss),
        'unrepaired_F64_comparison':{
            'F64_words_sha256':sha(matrix_bytes(unrepaired)),
            'column_mass_errors_exact':[qrecord(sum((before[k][l] for k in range(K)),F())-1) for l in range(K)],
            'original_exact_input_objective_polynomial':qrecord(before_loss),
            'saved_F64_coefficient_objective_evaluated_exactly':qrecord(before_rounded_coeff_loss),
            'repaired_minus_unrepaired_original_objective_exact':qrecord(loss-before_loss),
            'repaired_minus_unrepaired_saved_coefficient_objective_exact':qrecord(rounded_coeff_loss-before_rounded_coeff_loss),
            'repair_parameter_squared_distance_exact':qrecord(sum(((t[k][l]-before[k][l])**2 for k in range(K) for l in range(K)),F())),
            'objective_is_valid_polynomial_without_assuming_feasibility':True,
            'FW_gap_or_feasibility_claimed_for_unrepaired_T':False},
        'gradient_exact':[[qrecord(v) for v in row] for row in grad],
        'not_a_gap_for_unquantized_F64_T':True}

def safetensor(words):
    header={'price_readout.matrix':{'dtype':'F32','shape':[7,7],'data_offsets':[0,196]},
            '__metadata__':{'schema':'hepta.research.probability-matrix.v1','production_admission':'NONE'}}
    raw=json.dumps(header,sort_keys=True,separators=(',',':')).encode()
    raw+=b' '*((-len(raw))%8)
    return struct.pack('<Q',len(raw))+raw+words

def output_probability(linear):
    assert all(math.isfinite(x) and x>=0 for x in linear)
    total=fsum(linear)
    assert total>0 and abs(total-1.)<=1e-12,'F64_LINEAR_MASS_BOUND'
    q=[v/total for v in linear];count('F64_output_normalization_rows');count('F64_output_normalization_divisions',7)
    assert all(0<=v<=1 for v in q)
    return q,qrecord(sum(map(fraction,q),F())-1)

def metrics(q,y):
    prediction=max(range(K),key=lambda k:q[k])
    return {'brier':fsum((q[k]-(k==y))**2 for k in range(K)),
            'nll':-math.log(q[y]) if q[y]>0 else None,
            'nll_infinite':q[y]==0,'prediction':prediction,'hit':prediction==y}

def score(variants,exact_matrices,raw_train,raw_audit,train_rows,audit_rows,prior,out):
    raw=raw_train+raw_audit;rows=train_rows+audit_rows
    summaries={name:{g:[] for g in ('train32','exposed480')} for name in (*variants,'prior_new_F64_control')}
    exact_quality={name:{g:[] for g in ('train32','exposed480')} for name in exact_matrices}
    prior64=[float(x) for x in prior];prior_published,_=output_probability(prior64)
    train_linear={name:[] for name in variants}
    with ExitStack() as stack:
        streams={name:{kind:stack.enter_context((out/(name+'.'+kind+'.f64le')).open('xb')) for kind in ('linear_q','normalized_q')} for name in variants}
        qexact={name:stack.enter_context(gzip.open(out/(name+'.exact_q.jsonl.gz'),'xb')) for name in exact_matrices}
        detail=stack.enter_context(gzip.open(out/'ROW_METRICS.jsonl.gz','xb'))
        normalization=stack.enter_context(gzip.open(out/'INPUT_NORMALIZATION.jsonl.gz','xb'))
        for i,row in enumerate(rows):
            pe,pf,norm=normalize_input(raw[i*28:(i+1)*28])
            group='train32' if i<NTRAIN else 'exposed480';y=row['target_class']
            normalization.write(jb({'row':i,**norm}))
            record={'row':i,'row_id':row['row_id'],'group':group,'target':y,'models':{}}
            for name,t in variants.items():
                linear=[dot(t[k],pf) for k in range(K)];count('seven_class_matrix_applications')
                q,mass_error=output_probability(linear)
                streams[name]['linear_q'].write(struct.pack('<7d',*linear))
                streams[name]['normalized_q'].write(struct.pack('<7d',*q))
                m=metrics(q,y);m['normalized_q_mass_error_exact']=mass_error
                summaries[name][group].append(m);record['models'][name]=m
                if i<NTRAIN:train_linear[name].append(fsum((linear[k]-(k==y))**2 for k in range(K)))
            for name,t in exact_matrices.items():
                q=[exact_dot(t[k],pe) for k in range(K)]
                assert sum(q,F())==1 and all(v>=0 for v in q)
                brier=sum(((q[k]-(k==y))**2 for k in range(K)),F())
                exact_quality[name][group].append(float(brier))
                qexact[name].write(jb({'row':i,'q':[qrecord(x) for x in q],
                    'brier_exact':qrecord(brier),'prediction':max(range(K),key=lambda k:q[k])}))
                count('exact_grid_matrix_applications')
            m=metrics(prior_published,y);record['models']['prior_new_F64_control']=m
            summaries['prior_new_F64_control'][group].append(m)
            detail.write(jb(record))
        for d in streams.values():
            for f in d.values():f.flush();os.fsync(f.fileno())
    aggregate={}
    for name,groups in summaries.items():
        aggregate[name]={}
        for group,items in groups.items():
            n=len(items)
            aggregate[name][group]={'n':n,'hits':sum(x['hit'] for x in items),
                'mean_brier':fsum(x['brier'] for x in items)/n,
                'nll_infinite_rows':sum(x['nll_infinite'] for x in items),
                'mean_nll':fsum(x['nll'] for x in items)/n if all(x['nll'] is not None for x in items) else None,
                'prediction_counts':[sum(x['prediction']==k for x in items) for k in range(K)]}
    return {'F64_normalized_output_quality':aggregate,
        'F64_unrenormalized_train_linear_brier':{k:fsum(v)/NTRAIN for k,v in train_linear.items()},
        'exact_grid_per_row_Brier_mean_rounded_aggregate':{name:{g:fsum(v)/len(v) for g,v in groups.items()} for name,groups in exact_quality.items()},
        'prior_control':{'exact_semantics':'original counts+1 divided by39',
            'original_saved_prior_f64':prior64,'new_published_control_f64':prior_published,
            'new_control_is_original_prior_semantics_with_declared_output_rounding':True,
            'old_saved_scores_are_not_relabelled_same_numeric_event':True},
        'scoring_scope':'train32 plus already exposed480; no fresh or prospective qualification'}

def checked_read(root,record):
    p=(root/record['path']).resolve(strict=True)
    assert p.is_relative_to(root.resolve())
    raw=p.read_bytes();assert len(raw)==record['bytes'] and sha(raw)==record['sha256']
    return raw

def scientific(root,p,out):
    assert p['status']=='FROZEN_APPROVED_ONCE','NOT_RELEASED_FOR_EXECUTION'
    assert p['iterations']==ITERATIONS and p['lambda_exact']=='1/32' and p['grid_denominator']==GRID
    assert p['source_sha256']==sha(Path(__file__).read_bytes())
    numeric=profile()
    assert numeric['stable_sha256']==p['numeric_profile_stable_sha256'],'NUMERIC_PROFILE_CHANGED'
    write(out/'NUMERIC_PROFILE_BEFORE.json',jb(numeric));mark('numeric_profile_bound')
    raw_train=checked_read(root,p['inputs']['train_probabilities'])
    train_rows=json.loads(checked_read(root,p['inputs']['train_index']))
    candidate=json.loads(checked_read(root,p['inputs']['original_candidate']))
    assert candidate['candidate_id']=='8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a'
    assert candidate['adapter_sha256']=='94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0'
    assert len(raw_train)==896 and len(train_rows)==32
    y=[r['target_class'] for r in train_rows]
    assert all(type(v) is int and 0<=v<K for v in y)
    assert len({r['row_id'] for r in train_rows})==32
    counts=[y.count(k) for k in range(K)];assert counts==[0,5,8,9,5,4,1]
    prior=[F(v+1,39) for v in counts];assert sum(prior,F())==1
    assert [float(v) for v in prior]==candidate['price_calibration']['train_prior_probs']
    receipts={r['training_row_id']:r for r in candidate['final_price_raw_forward_receipts']}
    pexact=[];pfloat=[]
    for i in range(NTRAIN):
        raw=raw_train[i*28:(i+1)*28];assert sha(raw)==train_rows[i]['raw_sha256']
        receipt=receipts[train_rows[i]['row_id']]
        assert receipt['price_input_id']==train_rows[i]['input_id'] and receipt['target_class']==y[i]
        assert list(struct.unpack('<7f',raw))==receipt['raw_probs']
        pe,pf,_=normalize_input(raw);pexact.append(pe);pfloat.append(pf)
    t0=[[float(prior[k])]*K for k in range(K)]
    write(out/'INITIAL_T_F64.f64le',matrix_bytes(t0))
    g,b,h,a,eta,constant,step=float_stats(pfloat,y,t0)
    write(out/'F64_STATISTICS.json',jb({'G':g,'B':b,'H':h,'A':a,'eta':eta,'constant':constant,
        'step_bound':step,'regularizer_f64':float(REG),
        'target':'tr(T H_saved T^T)-2<T,A_saved>+constant_saved, distinct from exact original-row objective',
        'P_f64':pfloat,'T0_f64':t0}))
    mark('shared_F64_statistics_complete')
    ta=solve('analytic_block',h,a,t0,eta,constant,out);mark('analytic_1024_complete')
    tb=solve('projected_gradient',h,a,t0,eta,constant,out);mark('gradient_1024_complete')
    freeze={'analytic_block':sha(matrix_bytes(ta)),'projected_gradient':sha(matrix_bytes(tb)),
            'iterations_each':ITERATIONS,
            'exposed480_probability_and_label_files_opened_before_freeze':False,
            'original_candidate_metadata_read_before_freeze':True,
            'prefix':snap()}
    write(out/'FROZEN_CANDIDATES.json',jb(freeze));mark('both_candidates_fsynced')
    quant={};qinfo={};words={}
    for name,t in [('initial',t0),('analytic_block',ta),('projected_gradient',tb)]:
        qe,qf,w,info=quantize(t)
        write(out/(name+'.matrix.safetensors'),safetensor(w))
        write(out/(name+'.matrix.F32.words'),w)
        # Exact bounds consume the decoded bytes actually read back from disk.
        stored_words=(out/(name+'.matrix.F32.words')).read_bytes()
        stored_artifact=(out/(name+'.matrix.safetensors')).read_bytes()
        assert stored_words==w and stored_artifact==safetensor(stored_words)
        decoded=list(struct.unpack('<49f',stored_words))
        qdisk=[[fraction(decoded[7*k+l]) for l in range(K)] for k in range(K)]
        fdisk=[[decoded[7*k+l] for l in range(K)] for k in range(K)]
        assert qdisk==qe and fdisk==qf
        assert all(v>=0 for row in qdisk for v in row)
        assert all(sum(qdisk[k][l] for k in range(K))==1 for l in range(K))
        count('grid_F32_exact_readback_words',49);count('grid_stored_file_readbacks',2)
        info['stored_matrix_binding']={
            'F32_words_path':name+'.matrix.F32.words','F32_words_bytes':len(stored_words),
            'F32_words_sha256':sha(stored_words),'artifact_path':name+'.matrix.safetensors',
            'artifact_bytes':len(stored_artifact),'artifact_sha256':sha(stored_artifact),
            'tensor':'price_readout.matrix','dtype':'F32','shape':[7,7],
            'exact_T_source':'Fraction decoding of bytes read back from stored F32_words; artifact payload equal'}
        quant[name]=(qdisk,fdisk);qinfo[name]=info;words[name]=stored_words
    write(out/'QUANTIZATION.json',jb(qinfo))
    exact_stats=exact_statistics(pexact,y,prior)
    serialized={name:[[qrecord(v) for v in row] for row in matrix]
                for name,matrix in zip(('G_exact','B_exact','H_exact','A_exact'),exact_stats)}
    serialized.update(P_exact=[[qrecord(v) for v in row] for row in pexact],
                      prior_exact=[qrecord(v) for v in prior],regularizer_exact='1/224')
    with gzip.open(out/'EXACT_TRAIN_STATISTICS.json.gz','xb') as f:f.write(jb(serialized))
    float_coefficients=([[fraction(v) for v in row] for row in h],
                        [[fraction(v) for v in row] for row in a],fraction(constant))
    exact_reports={name:exact_gap(quant[name][0],unrepaired,pexact,y,prior,exact_stats,
                    float_coefficients,qinfo[name]['stored_matrix_binding'])
                   for name,unrepaired in (('analytic_block',ta),('projected_gradient',tb))}
    write(out/'EXACT_GAP.json',jb(exact_reports));mark('exact_feasible_objective_bounds_complete')
    variants={'analytic_F64':ta,'analytic_grid':quant['analytic_block'][1],
              'gradient_F64':tb,'gradient_grid':quant['projected_gradient'][1]}
    # First opening of audit probabilities and audit labels occurs only after
    # both final parameter files and their freeze record have been fsynced.
    raw_audit=checked_read(root,p['inputs']['audit_probabilities'])
    audit_rows=json.loads(checked_read(root,p['inputs']['audit_index']))
    assert len(raw_audit)==13440 and len(audit_rows)==480
    assert len({r['row_id'] for r in train_rows+audit_rows})==512
    for i,r in enumerate(audit_rows):
        assert sha(raw_audit[i*28:(i+1)*28])==r['raw_sha256']
        assert type(r['target_class']) is int and 0<=r['target_class']<K
    result=score(variants,{'analytic_grid':quant['analytic_block'][0],
                         'gradient_grid':quant['projected_gradient'][0]},
                 raw_train,raw_audit,train_rows,audit_rows,prior,out)
    result['final_F64_coefficient_objectives']={name:objective(t,h,a,constant) for name,t in variants.items()}
    result['F64_unrenormalized_train_row_regularized_objectives']={name:
        result['F64_unrenormalized_train_linear_brier'][name]+float(REG)*fsum((t[k][l]-t0[k][l])**2 for k in range(K) for l in range(K))
        for name,t in variants.items()}
    result['exact_gap_file']='EXACT_GAP.json'
    result['new_small_readout_parameters_only']=True
    result['original_552']='FAILED_PRESERVED_NO_RERUN'
    result['saved_baselines']=json.loads(checked_read(root,p['inputs']['saved_baselines']))
    result['new_model_encoder_tail_forward']=0;result['native_patch_calls']=0
    patches=[]
    for name in ('analytic_block','projected_gradient'):
        changes=[{'index':i,'expected_hex':words['initial'][4*i:4*i+4].hex(),
                  'replacement_hex':words[name][4*i:4*i+4].hex()}
                 for i in range(49) if words['initial'][4*i:4*i+4]!=words[name][4*i:4*i+4]]
        patches.append({'name':name,'source_sha256':sha(safetensor(words['initial'])),
                        'candidate_sha256':sha(safetensor(words[name])),
                        'tensor_name':'price_readout.matrix','edits':changes,
                        'if_no_edits':'no native patch request; record identical candidate',
                        'status':'REQUEST_DESCRIPTION_ONLY_NOT_EXECUTED'})
    write(out/'NATIVE_PATCH_DESCRIPTIONS.json',jb(patches))
    mark('all_scoring_and_patch_descriptions_complete')
    after=profile()
    assert after['stable_sha256']==numeric['stable_sha256'],'NUMERIC_PROFILE_CHANGED_AFTER'
    write(out/'NUMERIC_PROFILE_AFTER.json',jb(after))
    assert COUNTS['BCD_column_updates']==7168 and COUNTS['BCD_sweeps']==1024
    assert COUNTS['PGD_full_updates']==1024 and COUNTS['prefix_records']==2050
    assert COUNTS['seven_class_matrix_applications']==2048
    assert COUNTS['exact_grid_matrix_applications']==1024
    assert COUNTS['exact_FW_evaluations']==2
    result.update(status='COMPLETED_FIXED_EVENT',counts=COUNTS,phases=PHASES,
                  resources=snap(),profile_sha256=numeric['stable_sha256'])
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--profile-only',action='store_true')
    parser.add_argument('--root',required=True)
    parser.add_argument('--protocol-sha256')
    args=parser.parse_args();root=Path(args.root).resolve(strict=True)
    if args.profile_only:
        v=profile();write(root/'NUMERIC_PROFILE.json',jb(v))
        terminal={'status':'PROFILE_ONLY_NO_DATA_OR_FIT','profile_stable_sha256':v['stable_sha256'],'resource':snap()}
        assert terminal['resource']['guarded_wall_ns']<=20_000_000_000
        print(json.dumps(terminal,sort_keys=True),flush=True);signal.alarm(0);return
    protocol=(root/'PROTOCOL_FROZEN.json').read_bytes()
    assert args.protocol_sha256 and sha(protocol)==args.protocol_sha256
    p=json.loads(protocol);assert p['status']=='FROZEN_APPROVED_ONCE'
    out=root/'output';out.mkdir(exist_ok=False)
    status='FAILED';code=1
    try:
        write(out/'PROTOCOL_FROZEN.json',protocol)
        result=scientific(root,p,out)
        result['source_sha256']=p['source_sha256']
        result['protocol_sha256']=sha(protocol)
        result['input_records']=p['inputs']
        write(out/'RESULT.json',jb(result));status='COMPLETED_FIXED_EVENT';code=0
    except BaseException as exc:
        failure={'status':'FAILED_RETAINED_NO_RETRY','type':type(exc).__name__,'message':str(exc),
                 'traceback':traceback.format_exc(),'counts':COUNTS,'phases':PHASES,'resources':snap()}
        write(out/'FAILED.json',jb(failure))
    files=[];total=0
    for path in sorted(out.rglob('*')):
        if not path.is_file():continue
        raw=path.read_bytes();total+=len(raw)
        with path.open('rb') as f:os.fsync(f.fileno())
        files.append({'path':str(path.relative_to(out)),'bytes':len(raw),'sha256':sha(raw)})
    manifest=jb({'files':files,'bytes_excluding_manifest':total})
    assert len(manifest)<=65536 and total+len(manifest)<=MAX_OUTPUT,'AGGREGATE_OUTPUT_CAP'
    write(out/'OUTPUT_MANIFEST.json',manifest)
    directory_fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(directory_fd)
    finally:os.close(directory_fd)
    terminal={'status':status,'exit_code':code,'resources_after_all_output_fsync':snap(),
        'output_bytes_including_manifest':total+len(manifest),'output_manifest_sha256':sha(manifest),
        'new_neural_forwards':0,'native_calls':0,
        'guard_scope':'module guard entry through terminal stdout flush; supervisor includes interpreter startup/teardown'}
    assert terminal['resources_after_all_output_fsync']['guarded_wall_ns']<=20_000_000_000
    print(json.dumps(terminal,sort_keys=True),flush=True)
    signal.alarm(0)
    raise SystemExit(code)

if __name__=='__main__':main()
