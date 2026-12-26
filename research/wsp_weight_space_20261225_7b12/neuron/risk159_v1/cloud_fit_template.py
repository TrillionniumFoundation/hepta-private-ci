"""Private-input CPU600 runner. The builder prepends only code and pinned metadata."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'
import base64
import hashlib
import importlib.util
import io
import json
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


def atomic(name, raw):
    assert len(raw) <= 4*1024**2
    temporary = Path(name+'.tmp')
    with temporary.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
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
            archive.writestr(name,Path(name).read_bytes())
        archive.writestr('MANIFEST.json',encode(FILES))
    atomic('FIT_EVIDENCE.zip',buffer.getvalue())


def put(name, value, binary=False):
    raw = value if binary else encode(value)
    assert len(raw) <= 3*1024**2 and '/' not in name
    with Path(name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    FILES[name] = pin(raw)
    snapshot()
    return dict(file=name,**FILES[name])


def alarm(signum, frame):
    raise TimeoutError('frozen fitting CPU/wall bound')


def main():
    result = dict(schema='hepta-risk159-cloud-fit-v1',completed=False,
        contract=CONTRACT,new_worlds=0,new_Actor_calls=0,source=pin(Path(__file__).read_bytes()),
        actual_weight_gradient_steps=0,gradient_steps_bound=[0,0])
    try:
        put('START.json',result)
        resource.setrlimit(resource.RLIMIT_CPU,(540,560))
        signal.signal(signal.SIGXCPU,alarm)
        signal.signal(signal.SIGALRM,alarm)
        signal.alarm(570)
        raw_code = base64.b64decode(FIT_CORE_B64,validate=True)
        assert pin(raw_code) == CONTRACT['fit_source']
        put('fit_core.py',raw_code,binary=True)
        spec = importlib.util.spec_from_file_location('risk159_fixed_fit',Path('fit_core.py'))
        fitter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fitter)
        import numpy as np
        result['numpy_version'] = np.__version__
        result['python_version'] = sys.version
        assert np.__version__ in ('2.3.5','2.4.6'), 'exact predeclared installed NumPy only'
        input_path = Path('../inputs/GRAM.private.npz')
        assert input_path.is_file() and not input_path.is_symlink()
        gram_raw = input_path.read_bytes()
        assert pin(gram_raw) == CONTRACT['gram']
        with np.load(io.BytesIO(gram_raw),allow_pickle=False) as archive:
            assert set(archive.files) == {'gram','rhs','constant'}
            gram,rhs,constant = archive['gram'],archive['rhs'],float(archive['constant'])
        assert gram.dtype == rhs.dtype == np.dtype('<f8')
        assert gram.shape == (3,53,53) and rhs.shape == (3,53)
        assert np.isfinite(gram).all() and np.isfinite(rhs).all() and np.isfinite(constant)
        assert np.array_equal(gram,gram.transpose(0,2,1))
        radius,ridge = F(CONTRACT['radius']),F(CONTRACT['ridge'])
        put('GRAM_ACCEPTED.json',dict(gram=CONTRACT['gram'],numpy=np.__version__,
            gradient_steps=0,source=CONTRACT['fit_source']))
        begin = time.process_time()
        pivots = fitter.exact_spd_margin(gram,ridge/2)
        result['exact_LDL_CPU_seconds'] = time.process_time()-begin
        put('EXACT_SPD_PROOF.json',dict(margin=str(ridge/2),positive_pivots=pivots))
        put('DIRECT_INTENT.json',dict(parameter_constructions_bound=[0,1],gradient_steps=0))
        begin = time.process_time()
        direct,detail = fitter.direct(np,gram,rhs,radius)
        detail['CPU_seconds'] = time.process_time()-begin
        direct_pin = put('DIRECT159.f64le',direct.astype('<f8').tobytes(),binary=True)
        begin = time.process_time()
        detail['certificate'] = fitter.rational_certificate(gram,rhs,constant,radius,ridge/2,
                                                           direct,detail['multiplier'])
        detail['certificate_CPU_seconds'] = time.process_time()-begin
        detail['parameters'] = direct_pin
        result['direct'] = detail
        put('DIRECT_RESULT.json',detail)
        result['gradient_steps_bound'] = [0,4096]
        put('ADAM_INTENT.json',dict(gradient_steps_bound=[0,4096],updates_bound=[0,4096],
            initialization='zero',learning_rate=.01,radius=str(radius),ridge=str(ridge)))
        result['actual_weight_gradient_steps'] = None
        begin = time.process_time()
        adam,trained = fitter.adam(np,gram,rhs,radius)
        trained['CPU_seconds'] = time.process_time()-begin
        result['actual_weight_gradient_steps'] = 4096
        result['gradient_steps_bound'] = [4096,4096]
        adam_pin = put('ADAM159.f64le',adam.astype('<f8').tobytes(),binary=True)
        put('ADAM_COMPLETED_COUNTS.json',dict(gradient_steps=4096,parameters=adam_pin))
        begin = time.process_time()
        trained['certificate'] = fitter.rational_certificate(gram,rhs,constant,radius,ridge/2,adam,0.0)
        trained['certificate_CPU_seconds'] = time.process_time()-begin
        trained['parameters'] = adam_pin
        result['adam'] = trained
        put('ADAM_RESULT.json',trained)
        lower = F(detail['certificate']['lower_bound'])
        for name in ('direct','adam'):
            gap = F(result[name]['certificate']['objective'])-lower
            assert gap >= 0
            result[name]['gap_to_shared_certified_lower_bound'] = str(gap)
        result['frozen_parameters'] = put('FITTED_PARAMETERS_FROZEN.json',dict(
            protocol=CONTRACT['scientific_protocol'],gram=CONTRACT['gram'],eta=CONTRACT['eta'],
            direct=direct_pin,adam=adam_pin,fit_source=CONTRACT['fit_source'],
            independent_law_consumed=False,all_parameter_candidates_complete=True))
        result['completed'] = True
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(CPU_seconds=time.process_time()-START_CPU,wall_seconds=time.monotonic()-START_WALL,
            affinity=sorted(os.sched_getaffinity(0)),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        try:
            put('RESULT.json',result)
        except BaseException as error:
            result.update(completed=False,terminal_write_error=repr(error))
        atomic('SUMMARY.json',encode(result))
    print(encode({k:result[k] for k in ('completed','CPU_seconds','actual_weight_gradient_steps')}).decode(),flush=True)


if __name__ == '__main__':
    main()
