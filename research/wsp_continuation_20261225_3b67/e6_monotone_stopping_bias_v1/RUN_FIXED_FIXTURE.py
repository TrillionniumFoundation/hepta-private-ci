"""One predeclared synthetic execution, with source/protocol before and after."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
PINS = {
    'ROUNDING_FIXTURE.py': (6372, '0d62d82f1d670846fb32b1bbb5346bc7bcdea3f5502bbd7c409c835310c88aa5'),
    'ROUNDING_PROTOCOL.json': (1198, '4bf84775e9cde877fe607fbd20bca5ecceca389476936d6dff0c8ec265482cfc'),
    'INDEPENDENT_METHOD_REVIEW.zh.md': (7146, '93c21cbda96b708d4d97e99d1d699caa367c5dbc10e933235a7c6d7380514cae'),
}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    before = {}
    for name, expected in PINS.items():
        raw = (ROOT / name).read_bytes()
        assert (len(raw), hashlib.sha256(raw).hexdigest()) == expected
        before[name] = raw
    output = ROOT / 'rounding_q1'
    output.mkdir(exist_ok=False)
    command = [sys.executable, '-I', '-B', str(ROOT / 'ROUNDING_FIXTURE.py'),
               PINS['ROUNDING_FIXTURE.py'][1], str(ROOT / 'ROUNDING_PROTOCOL.json'),
               str(output / 'RESULT.json')]
    result = {'schema': 'hepta.wsp.synthetic-bias-rounding-terminal.v1',
              'command': command, 'source_before': {k: pin(v) for k, v in before.items()},
              'status': 'not_completed', 'execution_attempts': 1,
              'actual_model_calls': 0, 'TRAIN_TEST_reads': 0,
              'subprocess_timeout_seconds': 5, 'automatic_retry': False}
    started = time.monotonic()
    try:
        child = subprocess.run(command, capture_output=True, timeout=5)
        (output / 'stdout').write_bytes(child.stdout)
        (output / 'stderr').write_bytes(child.stderr)
        result.update(returncode=child.returncode, stdout=pin(child.stdout), stderr=pin(child.stderr))
        assert child.returncode == 0, 'fixed fixture failed; retain original result'
        payload = (output / 'RESULT.json').read_bytes()
        observed = json.loads(payload)
        assert observed['source_sha256'] == PINS['ROUNDING_FIXTURE.py'][1]
        assert observed['protocol_sha256'] == PINS['ROUNDING_PROTOCOL.json'][1]
        assert observed['status'] == 'passed' and observed['counts']['rounding_checks'] == 27
        assert observed['calls'] == {'parent': 2, 'candidate': 3}
        result.update(result=pin(payload), status='passed')
    except BaseException as error:
        result.update(status='not_completed', error_type=type(error).__name__, error=str(error))
        if isinstance(error, subprocess.TimeoutExpired):
            for name, raw in (('stdout', error.stdout or b''), ('stderr', error.stderr or b'')):
                (output / name).write_bytes(raw)
                result[name] = pin(raw)
        raise
    finally:
        after = {name: (ROOT / name).read_bytes() for name in before}
        result['source_after'] = {k: pin(v) for k, v in after.items()}
        result['source_protocol_review_unchanged'] = after == before
        if after != before:
            result['status'] = 'not_completed'
        result['wall_seconds'] = time.monotonic() - started
        with (output / 'TERMINAL.json').open('x') as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write('\n')
    assert result['status'] == 'passed'
    print(json.dumps({'status': result['status'], 'result': result['result'],
                      'actual_model_calls': 0, 'TRAIN_TEST_reads': 0}))


if __name__ == '__main__':
    main()
