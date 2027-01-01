"""One saved-proposal/parameter-word qualification, without any model evaluation."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'head147_safe_projection_solver_v1'
OUT=ROOT/'run_once_v2'
EVENT='wsp0b80-head147-saved-precision-once-v2'
CAP,RESERVE=4<<20,65536
WRITTEN=0


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read_fixed(path,expected):
    path=Path(path)
    if path.is_symlink() or path.stat().st_nlink!=1 or path.stat().st_size>4<<20:
        raise ValueError('fixed small regular file')
    raw=path.read_bytes()
    if pin(raw)!=expected:
        raise ValueError('complete fixed input identity: '+path.name)
    return raw


def save(name,value,terminal=False):
    global WRITTEN
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if WRITTEN+len(raw)>CAP-(0 if terminal else RESERVE):
        raise ValueError('whole-output bound with terminal reserve')
    with (OUT/name).open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    WRITTEN+=len(raw)
    return pin(raw)


def setup():
    for kind,value in ((resource.RLIMIT_CPU,(30,31)),(resource.RLIMIT_AS,(256<<20,256<<20)),
                       (resource.RLIMIT_FSIZE,(CAP,CAP)),(resource.RLIMIT_CORE,(0,0)),
                       (resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_NPROC,(1,1))):
        resource.setrlimit(kind,value)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0)<15:os.nice(15-os.nice(0))
    os.umask(0o077)
    def alarm(_signum,_frame):raise TimeoutError('45-second wall cap')
    signal.signal(signal.SIGALRM,alarm);signal.alarm(45)
    sys.dont_write_bytecode=True


def main():
    started,cpu=time.monotonic(),time.process_time()
    setup()
    protocol_raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes()
    if len(sys.argv)!=2 or pin(protocol_raw)['sha256']!=sys.argv[1]:
        raise ValueError('exact frozen protocol argument')
    protocol=json.loads(protocol_raw)
    if protocol['event']!=EVENT:raise ValueError('event identity')
    for name,expected in protocol['sources'].items():read_fixed(ROOT/name,expected)
    for ref in protocol['dependencies']:read_fixed(ref['path'],ref['pin'])
    prior_result=json.loads(read_fixed(OLD/'run_once_v1/RESULT.json',protocol['prior_result']))
    prior_receipt=json.loads(read_fixed(OLD/'EXEC_COMPLETION_RECEIPT_1.json',protocol['prior_terminal']))
    if prior_receipt['exit_code']!=0 or json.loads(prior_receipt['output'])['result']!=protocol['prior_result']:
        raise ValueError('original saved result requires complete original exit zero')
    if not prior_result['complete'] or len(prior_result['cases'])!=32:
        raise ValueError('full original synthetic axis')
    sys.path.insert(0,str(OLD));sys.path.insert(0,str(ROOT))
    from fractions import Fraction
    from finite_repair import repair_saved
    from parameter_geometry import qualify_bodies
    from geometry_fixtures import cases
    OUT.mkdir(mode=0o700)
    records=[];geometry=[]
    save('START.json',dict(event=EVENT,protocol=pin(protocol_raw),prior_result=protocol['prior_result'],
                           new_model_forwards=0,new_projections=0,new_exact_oracle_runs=0))
    try:
        for ordinal,ref in enumerate(prior_result['cases']):
            if ref['file']!=f'CASE_{ordinal:02d}.json':raise ValueError('original case order')
            old_raw=read_fixed(OLD/'run_once_v1'/ref['file'],{k:ref[k] for k in ('bytes','sha256')})
            old=json.loads(old_raw)
            if old['name']!=ref['name']:raise ValueError('original case identity')
            repaired=repair_saved(old['problem'],old['proposal'])
            check=repaired['selected_exact']
            if not check['exact_linear_feasible'] or not check['dual_nonnegative']:
                raise AssertionError('selected point must have exact primal and dual witnesses')
            optimum=Fraction(old['independent_oracle']['objective'])
            if not Fraction(check['dual_lower_bound'])<=optimum<=Fraction(check['objective']):
                raise AssertionError('saved independent optimum must lie in new verified bounds')
            record=dict(name=old['name'],original_file=ref['file'],original_pin=pin(old_raw),
                        original_exact_feasible=old['exact']['exact_linear_feasible'],
                        saved_optimum=str(optimum),repair=repaired,
                        actual_model_quality_claimed=False)
            identity=save(f'REPAIR_{ordinal:02d}.json',record)
            records.append(dict(name=old['name'],file=f'REPAIR_{ordinal:02d}.json',**identity,
                mode=repaired['mode'],zero_fallback=repaired['zero_fallback'],
                selected_index=repaired['selected_index'],gap=check['gap'],
                exact_qualifications=repaired['exact_qualifications']))
        fixtures=cases()
        if len(fixtures)!=12:raise AssertionError('fixed byte-fixture axis')
        for fixture in fixtures:
            expected=fixture['expected'];result=None;error=None
            try:result=qualify_bodies(**fixture['arguments'])
            except (ValueError,ArithmeticError) as exc:error=str(exc)
            if 'error' in expected:
                passed=error is not None and expected['error'] in error
            else:
                passed=error is None and result['exact_linear_feasible']==expected['feasible']
                if passed:
                    passed=result['edit_radius_passed']==expected['radius'] and \
                        result['nonrepresentable_delta_coordinates']==expected['non_f64'] and \
                        result['exact_objective']==expected['objective']
                    if 'minimum_slack' in expected:passed=passed and result['minimum_delta_slack']==expected['minimum_slack']
                    if 'delta_norm' in expected:passed=passed and result['exact_delta_norm_squared']==expected['delta_norm']
            geometry.append(dict(name=fixture['name'],expected=expected,passed=passed,result=result,error=error,
                bodies={k:pin(v) for k,v in fixture['arguments'].items() if type(v) is bytes}))
        for name,expected in protocol['sources'].items():read_fixed(ROOT/name,expected)
        for ref in protocol['dependencies']:read_fixed(ref['path'],ref['pin'])
        qualified=all(r['passed'] for r in geometry)
        result=dict(event=EVENT,complete=True,functional_qualification_passed=qualified,
                    actual_checkpoint_reads=0,model_forwards=0,neural_gradient_steps=0,
                    new_float_projections=0,new_exact_oracle_runs=0,saved_cases=32,
                    reused=sum(r['mode']=='REUSE_EXACT_FEASIBLE_WORDS' for r in records),
                    repaired=sum(r['mode']=='FIXED_AXIS_WORD_REPAIR' for r in records),
                    zero_points=sum(r['zero_fallback'] for r in records),
                    all_selected_points_exactly_feasible_and_inside_reference_radius=True,
                    cases=records,geometry=geometry,python=sys.version,
                    CPU_before_result=time.process_time()-cpu,wall_before_result=time.monotonic()-started,
                    peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    original_v1_records_modified=False,actual_action_check_performed=False)
        identity=save('RESULT.json',result,True)
        print(json.dumps(dict(event=EVENT,result=identity,qualified=qualified,output_bytes=WRITTEN,
              CPU_after_result_fsync=time.process_time()-cpu,wall_after_result_fsync=time.monotonic()-started)),flush=True)
        if time.process_time()-cpu>=30 or time.monotonic()-started>=45:raise RuntimeError('postflush resource gate')
        return 0 if qualified else 1
    except BaseException as exc:
        failure=dict(event=EVENT,complete=False,cases_completed=len(records),geometry_completed=len(geometry),
                     reason=str(exc)[:1000],error_type=type(exc).__name__,no_retry=True,
                     CPU=time.process_time()-cpu,wall=time.monotonic()-started)
        save('FAILURE.json',failure,True);print(json.dumps(failure),flush=True)
        return 1
    finally:signal.alarm(0)


if __name__=='__main__':raise SystemExit(main())
