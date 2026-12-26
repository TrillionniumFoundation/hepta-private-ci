"""Unique bounded saved-PMF analysis with durable phase evidence."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import actual
import qualification


def encode(value):
    if type(value) is F:
        assert max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 65536
        return {'numerator_hex': format(value.numerator, 'x'),
                'denominator_hex': format(value.denominator, 'x'), 'display': float(value)}
    if type(value) is dict:
        return {k: encode(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [encode(v) for v in value]
    return value


def save(path, body):
    raw = (json.dumps(encode(body), sort_keys=True, separators=(',', ':'))+'\n').encode()
    assert len(raw) <= 3*1024**2
    tmp = path.with_suffix(path.suffix+'.pending')
    with tmp.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def stop(signum, frame):
    raise TimeoutError('FROZEN_SIGNAL_'+str(signum))


def main():
    root = Path(__file__).resolve().parent
    out = Path(sys.argv[1]).resolve()
    cpu, wall = time.process_time(), time.monotonic()
    result = {'schema': 'hepta-old-support-mix-scalar-result-v1', 'completed': False,
        'phase': 'START', 'active': None, 'counts': {k: 0 for k in (
            'saved_PMF_decodes', 'endpoint_statistics', 'new_continuous_ratios',
            'mixture_statistics', 'old_metric_SHA_checks', 'saved_certificate_scalar_comparisons')},
        'new_graph_DP': 0, 'new_LP': 0, 'new_Actor': 0, 'new_worlds': 0,
        'new_neural_gradients': 0, 'new_random_draws': 0, 'new_weight_bytes': 0,
        'production_or_owner_authority': False}
    signal.signal(signal.SIGXCPU, stop); signal.signal(signal.SIGALRM, stop); signal.alarm(10)
    def phase(name, active=None):
        result.update(phase=name, active=active, CPU_window=time.process_time()-cpu,
                      wall_window=time.monotonic()-wall)
        save(out/'SUMMARY.json', result)
    try:
        phase('ENVIRONMENT')
        assert sys.flags.optimize == 0 and sys.platform == 'linux' and len(os.sched_getaffinity(0)) == 1
        result['Python'] = sys.version
        phase('TWO_FIXED_SCALAR_QUALIFICATIONS', {'identity_groups': [0, 2], 'refusals': [0, 3]})
        result['qualification'] = qualification.run()
        phase('PINNED_INPUT_LOADING', {'new_graph_DP': [0, 0]})
        pins = json.loads((root/'INPUT_PINS.json').read_bytes())
        actual.execute(root/'inputs', pins, result, phase)
    except Exception as error:
        result.update(completed=False, failure_type=type(error).__name__,
                      failure_stage=result['phase'])
    finally:
        signal.signal(signal.SIGXCPU, signal.SIG_IGN); signal.alarm(0)
        result.update(CPU_window=time.process_time()-cpu, wall_window=time.monotonic()-wall)
        try:
            save(out/'RESULT.json', result)
        except Exception as error:
            result.update(completed=False, result_save_failure=type(error).__name__)
        save(out/'SUMMARY.json', result)
    return 0 if result['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
