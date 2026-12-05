"""Reuse fixed gradient algorithms on exactly the terminal-preserving action halfspaces."""
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
from datetime import datetime, timezone
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import io
import json
import math
import resource
import shutil
import signal
import sys
import time
import traceback

import numpy as np
import scipy
from scipy.sparse import csr_matrix, vstack
import prior_train_once as fixed

HERE=Path(__file__).resolve().parent
PRIMARY=Path('/home/qian-qi/.local/state/wsp-terminal-preserving-compiler-20261205-v1')
HIDDEN=Path('/home/qian-qi/.local/state/wsp-train64-joint-safe-q-20261205-v1/output/HIDDEN.f64le')
TARGET=Path('/home/qian-qi/.local/state/wsp-terminal-preserving-compiler-20261205-v1/output/02.TARGET.json')
FEATURE=Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
M=34878


def main():
    os.umask(0o077)
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[min(1,len(cpus)-1)]})
    resource.setrlimit(resource.RLIMIT_CPU,(450,465));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def timeout(signum,frame):raise TimeoutError('frozen terminal gradient job budget')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.setitimer(signal.ITIMER_REAL,600)
    started,cpu=time.perf_counter(),time.process_time()
    plan_raw=(HERE/'PLAN.json').read_bytes();assert len(sys.argv)==2 and fixed.sha(plan_raw)==sys.argv[1]
    plan=json.loads(plan_raw);assert plan['status']=='SEALED_BEFORE_FIRST_TRAINING_STEP'
    assert shutil.disk_usage(HERE).free>=256*1024**2
    pins={x['path']:x for x in plan['inputs']+plan['sources']}
    assert len(pins)==len(plan['inputs'])+len(plan['sources'])
    assert not any(any(bad in name for bad in ['CANDIDATE','SOLVER','EXACT_SLACKS','blind','fresh64']) for name in pins)
    fixed.PINS.update(pins);fixed.M=M
    out=HERE/'output';out.mkdir(mode=0o700,exist_ok=False)
    result={'schema':'hepta.terminal-preserving-q.matched-gradient-comparison.v1','status':'RUNNING',
            'plan_sha256':fixed.sha(plan_raw),'started_utc':datetime.now(timezone.utc).isoformat(),
            'new_model_calls':0,'new_draws':0,'lp_calls':0,'fresh64_accessed':False,'blind256_accessed':False,
            'lp_candidate_or_solution_or_duals_read':False,'methods':{}}
    try:
        for path in pins:fixed.read(Path(path))
        assert np.__version__=='2.3.5' and scipy.__version__=='1.16.3'
        model_raw=fixed.read(FEATURE/'artifacts/TRAINED_MODEL.json')
        assert fixed.sha(model_raw)=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
        model=json.loads(model_raw)
        target=json.loads(fixed.read(TARGET))
        assert target['index']==2 and target['target']['ordinal']==43 and target['target']['state']==19506 and target['target']['action']==5
        with np.load(io.BytesIO(fixed.read(PRIMARY/'output/COMMON_LP.npz')),allow_pickle=False) as data:
            full=csr_matrix((data['data'],data['indices'],data['indptr']),shape=tuple(data['shape']))
            assert full.shape==(34876,294) and full[:,147:].nnz==0
            common=full[:,:147].tocsr();common_b=data['b'].copy()
        matrix=target['target_matrix']
        new=csr_matrix((matrix['data'],matrix['indices'],matrix['indptr']),shape=tuple(matrix['shape']))
        assert new.shape==(2,294) and new[:,147:].nnz==0
        A=vstack((common,new[:,:147]),format='csr');b=np.r_[common_b,np.asarray(matrix['b'])]
        assert A.shape==(M,147) and b.shape==(M,) and np.isfinite(A.data).all() and np.isfinite(b).all()
        descriptions=json.loads(gzip.decompress(fixed.read(PRIMARY/'output/PRESERVATION_DESCRIPTIONS.json.gz')))
        assert len(descriptions['rows'])==34876 and len(descriptions['fixed_comparisons'])==38212
        assert all(x['kind']=='preservation' for x in descriptions['rows'])
        assert all(x['kind']=='improvement' for x in target['action_comparisons'])
        descriptions['rows']=descriptions['rows']+target['action_comparisons']
        descriptions['fixed_comparisons']+=target['constant_comparisons']
        assert len(descriptions['rows'])==M and len(descriptions['fixed_comparisons'])==38214
        hidden=np.frombuffer(fixed.read(HIDDEN),dtype='<f8').reshape(29215,48)
        assert np.isfinite(hidden).all() and np.abs(hidden).max()<=1
        # This helper is unchanged from the already qualified prior comparator.
        # It reconstructs every exact coefficient and every fixed terminal order.
        rhs=fixed.exact_rhs(model,hidden,descriptions,A)
        assert len(rhs)==M
        for i,bound in enumerate(rhs):
            internal=bound-fixed.DELTA
            assert F(float(b[i]))<=internal<F(float(np.nextafter(b[i],np.inf)))
        packet=io.BytesIO();np.savez_compressed(packet,data=A.data,indices=A.indices,indptr=A.indptr,shape=A.shape,b=b)
        with (out/'ASSEMBLED_TRAINING_MATRIX.npz').open('xb') as f:f.write(packet.getvalue());f.flush();os.fsync(f.fileno())
        description_pin=fixed.save(out/'ASSEMBLED_DESCRIPTIONS.json',descriptions)
        result['construction_seconds']=time.perf_counter()-started
        result['matrix']=fixed.pin(out/'ASSEMBLED_TRAINING_MATRIX.npz')
        result['descriptions']=description_pin
        result['constraint_rows']=M;result['fixed_comparisons']=38214
        displacements={}
        for method in fixed.METHODS:
            displacement,record=fixed.train(A,b,method,out/method)
            displacements[method]=displacement;result['methods'][method]=record
            print(json.dumps({'phase':'training_completed','method':method,'steps':record['steps'],'stop':record['stop'],'wall_seconds':record['training_wall_seconds']}),flush=True)
        verify_started=time.perf_counter()
        for method in fixed.METHODS:
            checked=fixed.candidate_and_check(model,displacements[method],A,rhs,out/method)
            candidate=json.loads((out/method/'CANDIDATE.json').read_bytes())
            delta=[F(v)-F(u) for a in range(3) for u,v in zip(model['network']['w2'][a]+[model['network']['b2'][a]],candidate['network']['w2'][a]+[candidate['network']['b2'][a]])]
            loss=F(0);positive=0
            for i in range(M):
                start,end=A.indptr[i:i+2]
                value=sum(F(float(v))*delta[int(j)] for j,v in zip(A.indices[start:end],A.data[start:end]))-F(float(b[i]))
                if value>0:loss+=value*value;positive+=1
            loss/=2*M
            checked.update(serialized_internal_squared_hinge_loss_exact=str(loss),serialized_internal_positive_rows=positive,
                           objective_gap_upper_bound_exact=str(loss) if checked['budget_exact'] else None,
                           objective_gap_uses_only_nonnegative_zero_lower_bound=True)
            result['methods'][method]['serialized_exact_check']=checked
        result['exact_verification_seconds']=time.perf_counter()-verify_started
        result['status']='COMPLETED_REQUIRES_DUAL_NATIVE_COMPARISON'
    except BaseException as error:
        result.update(status='FAILED',error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        try:
            for path in pins:fixed.read(Path(path))
            assert (HERE/'PLAN.json').read_bytes()==plan_raw
            result['inputs_unchanged']=True
        except BaseException as error:result.update(status='FAILED_INPUT_RECHECK',inputs_unchanged=False,input_error=repr(error))
        result.update(wall_seconds=time.perf_counter()-started,cpu_seconds=time.process_time()-cpu,
                      maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      finished_utc=datetime.now(timezone.utc).isoformat(),numpy=np.__version__,scipy=scipy.__version__)
        receipt=fixed.save(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'result':receipt,'methods':{k:{'steps':v['steps'],'stop':v['stop'],
              'exact_gate':v.get('serialized_exact_check',{}).get('final_exact_gate'),'candidate':v.get('serialized_exact_check',{}).get('candidate')}
              for k,v in result['methods'].items()},'wall_seconds':result['wall_seconds'],'error':result.get('error')}),flush=True)
    if result['status'].startswith('FAILED'):raise SystemExit(2)


if __name__=='__main__':main()
