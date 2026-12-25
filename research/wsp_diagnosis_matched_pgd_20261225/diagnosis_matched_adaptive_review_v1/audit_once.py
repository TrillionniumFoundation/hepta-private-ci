"""Read-only post-run verification, without optimizer, direct solve, or model calls."""
import os,sys,json,hashlib,time,signal,resource
from pathlib import Path
from fractions import Fraction
from datetime import datetime,timezone
CPU0=time.process_time();WALL0=time.perf_counter()
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
assert len(sys.argv)==2
digest=lambda b:hashlib.sha256(b).hexdigest()
FREEZE=HERE/'AUDIT_FREEZE.json';assert digest(FREEZE.read_bytes())==sys.argv[1]
spec=json.loads(FREEZE.read_text());OUT=HERE/'run_v1';OUT.mkdir(exist_ok=False)
def encode(v):
    if isinstance(v,Fraction):return {'numerator':str(v.numerator),'denominator':str(v.denominator)}
    raise TypeError(type(v).__name__)
def save(name,value):
    target=OUT/name;part=target.with_suffix(target.suffix+'.partial')
    data=(json.dumps(value,indent=2,default=encode)+'\n').encode()
    with part.open('wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    os.replace(part,target);fd=os.open(OUT,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def timeout(signum,frame):raise TimeoutError('READONLY_AUDIT_BUDGET')
signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(30)
report={'started_at_utc':datetime.now(timezone.utc).isoformat(),'completed':False,
        'post_result_verification':True,'new_optimizer_updates':0,'new_direct_solves':0,
        'new_model_forwards':0,'new_test_array_reads':0,'raw_residual_gradient_verifications':0,
        'source_freeze_SHA256':sys.argv[1],'checkpoints':[],'counter_errata':[]}
try:
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(10)
    resource.setrlimit(resource.RLIMIT_CPU,(19,20));resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
    resource.setrlimit(resource.RLIMIT_FSIZE,(33554432,33554432))
    for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','NUMEXPR_NUM_THREADS']:assert os.environ.get(name)=='1'
    for entry in spec['files']:
        source=ROOT/entry['path'];assert source.stat().st_size==entry['bytes']
        assert digest(source.read_bytes())==entry['SHA256']
    sys.path.insert(0,str(HERE))
    import numpy as np
    from independent_math import prepare,audit_state,q,display_sqrt_upper
    assert np.__version__==spec['environment']['numpy'] and sys.version==spec['environment']['python']
    assert sys.flags.optimize==0
    report['environment']={'python':sys.version,'numpy':np.__version__,'affinity':sorted(os.sched_getaffinity(0))}
    protocol=json.loads((ROOT/'diagnosis_matched_adaptive_v2/PROTOCOL.json').read_text())
    RUN=ROOT/'diagnosis_matched_adaptive_run_v2';result=json.loads((RUN/'RESULT.json').read_text())
    expected_checks=0;expected_updates=0
    for pin in protocol['cases']:
        case=pin['case'];inputs=ROOT/'diagnosis_matched_numpy_inputs_v1'/case/'COMMON_REPAIR_INPUTS.npz'
        with np.load(inputs,allow_pickle=False) as data:H=data['H'];T=data['T'];W=data['source_weight']
        assert digest(H.tobytes())==pin['H_F32_SHA256'] and digest(T.tobytes())==pin['T_F64_SHA256']
        assert H.shape==(200,32) and T.shape==(200,10) and W.shape==(10,32)
        prepared=prepare(H,T);metadata=json.loads((RUN/case/'FIT_RESULT.json').read_text())
        for domain,rows in [('full',tuple(range(10))),('row',(pin['diagnosed_row'],))]:
            arm=domain+'_adaptive_PGD';candidate=metadata['candidates'][arm];fit=candidate['fit'];assert candidate['rows']==list(rows)
            checks=fit['check_records'];actual=fit['actual_updates'];expected_updates+=actual
            assert fit['checked_steps']==[x['step'] for x in checks]
            assert fit['checked_steps']==[s for s in protocol['check_steps'] if s<=actual]
            passed=[]
            for record in checks:
                file=RUN/record['evidence_file'];assert digest(file.read_bytes())==record['evidence_SHA256']
                evidence=json.loads(file.read_text());state=RUN/evidence['state_artifact']
                assert digest(state.read_bytes())==record['D_NPZ_SHA256']==evidence['state_NPZ_SHA256']
                with np.load(state,allow_pickle=False) as data:
                    assert data.files==['continuous_delta'];D=data['continuous_delta']
                assert D.dtype==np.float64 and digest(D.tobytes())==evidence['continuous_D_SHA256']
                assert evidence['original_H_exact_SHA256']==digest(H.astype(np.float64).tobytes())
                assert evidence['T_F64_SHA256']==pin['T_F64_SHA256']
                assert evidence['rows']==list(rows) and evidence['step']==record['step']
                answer=audit_state(prepared,W,D,rows,pin['radius']['radius'],fit['lr'],evidence)
                assert digest(answer['edited'].tobytes())==evidence['candidate_head_SHA256']
                assert answer['physical_norm2']<=q(pin['radius']['physical_cap2_exact'])
                assert answer['passed']==record['stop_proved']
                passed.append(answer['passed']);expected_checks+=1;report['raw_residual_gradient_verifications']+=1
                report['checkpoints'].append({'case':case,'domain':domain,'step':record['step'],
                    'evidence_SHA256':record['evidence_SHA256'],'D_NPZ_SHA256':record['D_NPZ_SHA256'],
                    'all_exact_quantities_equal':True,'strict_cell_proved':answer['passed'],
                    'distance_upper_display':display_sqrt_upper(answer['distance2_upper']),
                    'minimum_margin_after_two_F64_roundings':answer['minimum_margin'],
                    'exact_objective':answer['objective'],'gap_upper':answer['gap_upper'],
                    'physical_norm2':answer['physical_norm2'],'physical_cap_passed':True})
            assert not any(passed[:-1])
            assert passed[-1]==fit['stop_proved'] and (passed[-1] or actual==1024)
            with np.load(RUN/case/candidate['artifact'],allow_pickle=False) as final:
                assert final['continuous_delta'].tobytes()==D.tobytes()
                assert final['classifier_weight'].tobytes()==answer['edited'].tobytes()
            outside=fit['projection_outside_count'];correct_inside=actual-outside;assert 0<=outside<=actual
            if fit['projection_inside_count']!=correct_inside:
                report['counter_errata'].append({'case':case,'domain':domain,'field':'projection_inside_count',
                    'reported':fit['projection_inside_count'],'correct_derived_count':correct_inside,
                    'actual_updates':actual,'outside_count':outside,'maximum_steps':1024,
                    'cause':'Frozen reporter used maximum steps minus outside, not actual updates minus outside.',
                    'frozen_source_or_result_modified':False,'scientific_state_effect':False})
            save('PROGRESS.json',report)
    assert expected_checks==result['actual_exact_checks']==36
    assert expected_updates==result['actual_real_updates']==192 and len(report['counter_errata'])==6
    report.update(completed=True,all_36_exact_proofs_verified=True,earliest_scheduled_proof_step_by_all_six_domains=32,
                  unscheduled_steps_17_to_31_not_examined=True,scientific_result_unchanged=True)
except BaseException as error:
    import traceback
    report.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc(),automatic_retry=False)
    raise
finally:
    signal.alarm(0)
    report.update(ended_at_utc=datetime.now(timezone.utc).isoformat(),CPU_seconds=time.process_time()-CPU0,
                  wall_seconds=time.perf_counter()-WALL0,maximum_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    save('RESULT.json',report)
