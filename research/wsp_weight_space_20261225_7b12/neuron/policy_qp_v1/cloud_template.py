"""One approved two-problem capacity experiment with durable partial evidence."""
import os
for variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS',
                 'VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[variable] = '1'
import base64
import hashlib
import importlib.util
import io
import json
import re
import resource
import signal
import sys
import time
import traceback
import zipfile
from fractions import Fraction as F
from pathlib import Path

FILES = {}
START_CPU,START_WALL = time.process_time(),time.monotonic()


def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def atomic(name,raw):
    assert len(raw) <= 4*1024**2 and '/' not in name
    temporary = Path(name+'.tmp')
    with temporary.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,name)
    descriptor = os.open('.',os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def snapshot():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            raw = Path(name).read_bytes()
            assert pin(raw) == FILES[name]
            archive.writestr(name,raw)
        archive.writestr('MANIFEST.json',encode(FILES))
    atomic('QP_EVIDENCE.private.zip',buffer.getvalue())


def put(name,value,binary=False):
    raw = value if binary else encode(value)
    assert len(raw) <= 3*1024**2 and '/' not in name
    with Path(name).open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    FILES[name] = pin(raw)
    snapshot()
    return dict(file=name,**FILES[name])


def checkpoint(name,raw):
    atomic(name,raw)
    FILES[name] = pin(raw)
    snapshot()


def module(name,encoded,expected):
    raw = base64.b64decode(encoded,validate=True)
    assert pin(raw) == expected
    put(name+'.py',raw,binary=True)
    spec = importlib.util.spec_from_file_location(name,Path(name+'.py'))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def timeout(signum,frame):
    raise TimeoutError('frozen QP resource boundary')


def main():
    result = dict(schema='hepta-policy159-qp-run-v1',completed=False,source=pin(Path(__file__).read_bytes()),
        contract=CONTRACT,new_worlds=0,new_full_Actor_calls=0,model_backpropagation_steps=0,
        real_QP_queries_started=0,real_QP_queries_completed=0,completed_dual_gradient_evaluations=0,
        actual_F64_decoder_rows_completed=0,actual_parameter_constructions_completed=0,arms={})
    try:
        put('START.json',result)
        resource.setrlimit(resource.RLIMIT_CPU,(540,560))
        signal.signal(signal.SIGXCPU,timeout);signal.signal(signal.SIGALRM,timeout);signal.alarm(570)
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        core = module('qp_core',QP_CORE_B64,CONTRACT['qp_core'])
        policy = module('risk159_policy',POLICY_B64,CONTRACT['policy'])
        import numpy as np
        import scipy
        from scipy.optimize import minimize
        result.update(numpy_version=np.__version__,scipy_version=scipy.__version__,python_version=sys.version)
        assert np.__version__ in ('2.3.5','2.4.6')
        version = re.match(r'^(\d+)\.(\d+)',scipy.__version__)
        assert version and int(version[1]) == 1 and int(version[2]) >= 10
        synthetic_a = np.zeros((3,159));synthetic_a[0,0]=1;synthetic_a[1,1]=1;synthetic_a[2,0]=-1
        _,synthetic_x,synthetic_detail = core.optimize(np,minimize,synthetic_a,np.asarray([1.,2.,-2.]),lambda x,s:None)
        assert np.max(np.abs(synthetic_x.ravel()[:2]-[1.,2.])) < 1e-7
        assert np.max(np.abs(synthetic_x.ravel()[2:])) == 0
        put('ENVIRONMENT_QUALIFICATION.json',dict(numpy=np.__version__,scipy=scipy.__version__,
            synthetic_query=synthetic_detail,real_QP_queries=0,dependency_installations=0))
        input_path = Path('../inputs/QP_INPUT.private.zip')
        assert input_path.is_file() and not input_path.is_symlink() and input_path.stat().st_size <= 4*1024**2
        raw = input_path.read_bytes();assert pin(raw) == CONTRACT['input']
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            assert archive.namelist() == ['ARRAYS.npz','META.json']
            assert all(x.file_size <= 2*1024**2 for x in archive.infolist())
            arrays,metadata = archive.read('ARRAYS.npz'),archive.read('META.json')
        assert pin(arrays) == CONTRACT['arrays'] and pin(metadata) == CONTRACT['metadata']
        meta = json.loads(metadata)
        with np.load(io.BytesIO(arrays),allow_pickle=False) as archive:
            assert set(archive.files) == {'phi','base','masks','teacher','row','winner','other','strict'}
            data = {key:archive[key].copy() for key in archive.files}
        assert data['phi'].shape == (1052,53) and data['base'].shape == data['masks'].shape == (1052,6)
        assert data['teacher'].shape == (1052,) and len(data['row']) == 2765
        assert data['phi'].dtype == data['base'].dtype == np.dtype('<f8')
        assert data['masks'].dtype == data['strict'].dtype == np.dtype(bool)
        assert np.isfinite(data['phi']).all() and np.isfinite(data['base']).all()
        assert np.all((data['row'] >= 0)&(data['row'] < 1052))
        assert np.all(data['teacher'][data['row']] == data['winner'])
        assert np.all(data['strict'] == (data['other'] < data['winner']))
        assert len(meta['posterior']) == 1052 and int(data['strict'].sum()) == 1114
        put('INPUT_ACCEPTED.json',dict(input=CONTRACT['input'],states=1052,variable_constraints=2765,
            fixed_constraints_verified_in_compiler=870,strict_constraints=1114))
        radius = F(CONTRACT['radius'])
        for name,margin in (('closure',F(0)),('strict_margin',F(1,2**32))):
            if name == 'strict_margin' and result['arms']['closure']['certificate']['excludes_original_closed_domain']:
                skip = dict(status='skipped_original_closed_domain_exactly_excluded',actual_queries=0,
                            model_parameter_constructions=0,F64_decoder_rows=0)
                put('STRICT_MARGIN_SKIPPED.json',skip);result['arms'][name] = skip
                continue
            if time.process_time()-START_CPU > 480:
                raise TimeoutError('reserve before next predeclared QP arm')
            matrix,rhs,exact_b = core.compile_problem(np,data,margin)
            intent = dict(name=name,margin=str(margin),optimizer='L-BFGS-B nonnegative analytic dual',
                accepted_iterations_bound=[0,4096],objective_gradient_calls_bound=[0,8192],
                candidate_constructions_bound=[0,1],actual_iterations=None,actual_gradient_calls=None)
            put(name.upper()+'_INTENT.json',intent)
            result['active_arm'] = name
            result['active_arm_counts'] = intent
            result['real_QP_queries_started'] += 1

            def progress(multiplier,state):
                counts = {k:v for k,v in state.items() if k != 'last_lambda'}
                result['active_arm_counts'] = dict(known_counts=counts,
                    maximum_total_objective_calls=8192,maximum_total_iterations=4096)
                checkpoint(name.upper()+'_LAST_LAMBDA.f64le',multiplier.astype('<f8').tobytes())
                checkpoint(name.upper()+'_LAST_COUNTS.json',encode(result['active_arm_counts']))

            multiplier,candidate,detail = core.optimize(np,minimize,matrix,rhs,progress)
            result['real_QP_queries_completed'] += 1
            result['completed_dual_gradient_evaluations'] += detail['dual_gradient_evaluations']
            result['active_arm_counts'] = dict(optimization_completed=True,counts=detail.copy())
            if candidate is not None:
                result['actual_parameter_constructions_completed'] += 1
            dual_pin = put(name.upper()+'_LAMBDA.f64le',multiplier.astype('<f8').tobytes(),binary=True)
            parameter_pin = None
            if candidate is not None:
                parameter_pin = put(name.upper()+'_DELTA159.f64le',candidate.astype('<f8').tobytes(),binary=True)
            before = time.process_time()
            certificate = core.rational_certificate(data,multiplier,candidate,radius,margin)
            detail['exact_certificate_CPU_seconds'] = time.process_time()-before
            detail.update(certificate=certificate,dual_parameters=dual_pin,model_parameters=parameter_pin,
                F64_decoder_rows_started=0,F64_decoder_rows_completed=0,eligible_for_full_PMF=False)
            put(name.upper()+'_CERTIFICATE.json',certificate)
            exact_candidate = certificate['candidate']
            if exact_candidate and exact_candidate['inside_original_ball'] and exact_candidate['exact_original_greedy_constraints_met']:
                put(name.upper()+'_F64_DECODER_INTENT.json',dict(rows_bound=[0,1052],parameter_pin=parameter_pin))
                result['active_F64_decoder_counts'] = dict(started=0,completed=0,maximum_rows=1052)
                actual_actions = bytearray()
                for row in range(1052):
                    detail['F64_decoder_rows_started'] += 1
                    result['active_F64_decoder_counts']['started'] += 1
                    actual,_ = policy.action(np,data['base'][row,1:4],0.0,data['phi'][row],
                        F(meta['posterior'][row]),[bool(v) for v in data['masks'][row]],'direct159',candidate)
                    actual_actions.append(actual)
                    detail['F64_decoder_rows_completed'] += 1
                    result['active_F64_decoder_counts']['completed'] += 1
                    result['actual_F64_decoder_rows_completed'] += 1
                disagreements = int(np.count_nonzero(np.frombuffer(actual_actions,dtype='u1') != data['teacher']))
                detail['F64_teacher_action_disagreements'] = disagreements
                detail['eligible_for_full_PMF'] = disagreements == 0
                detail['F64_actions'] = put(name.upper()+'_SUPPORT_ACTIONS.u8',bytes(actual_actions),binary=True)
                result.pop('active_F64_decoder_counts')
            result['arms'][name] = detail
            put(name.upper()+'_RESULT.json',detail)
            result.pop('active_arm');result.pop('active_arm_counts')
        result['completed'] = True
        result['any_full_PMF_eligible'] = any(x.get('eligible_for_full_PMF',False) for x in result['arms'].values())
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(CPU_seconds=time.process_time()-START_CPU,wall_seconds=time.monotonic()-START_WALL,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,affinity=sorted(os.sched_getaffinity(0)))
        try:
            put('RESULT.json',result)
        except BaseException as error:
            result.update(completed=False,terminal_write_error=repr(error))
        atomic('SUMMARY.json',encode(result))
    print(encode({k:result[k] for k in ('completed','real_QP_queries_started','real_QP_queries_completed','CPU_seconds')}).decode())


if __name__ == '__main__':
    main()
