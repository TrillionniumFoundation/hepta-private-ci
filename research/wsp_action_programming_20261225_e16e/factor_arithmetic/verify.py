import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import subprocess
import time


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    output = options.output
    output.mkdir(exist_ok=False)
    source = Path(__file__).resolve().parent / 'roundoff.cpp'
    flags = ['-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror', '-fno-fast-math', '-ffp-contract=off']
    compiler = subprocess.check_output(['g++', '--version'], text=True).splitlines()[0]
    freeze = dict(at_utc=datetime.now(timezone.utc).isoformat(), source=pin(source.read_bytes()),
                  verifier=pin(Path(__file__).read_bytes()), compiler=compiler, flags=flags,
                  scope='Explicit scalar binary32 left-to-right unmerged rank2 example; no assertion about a particular ROCm reduction order',
                  new_checkpoint_access=False, new_training_steps=0)
    (output / 'SOURCE_FREEZE.json').write_text(json.dumps(freeze, indent=2) + '\n')
    started_cpu, started_wall = time.process_time(), time.monotonic()
    child_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = dict(completed=False)
    try:
        binary = output / 'roundoff'
        subprocess.run(['g++', *flags, str(source), '-o', str(binary)], check=True, capture_output=True, timeout=60)
        raw = subprocess.check_output([str(binary)], timeout=5)
        records = json.loads(raw)
        checked = []
        unit = Fraction(1, 1 << 24)
        gamma = lambda count: count * unit / (1 - count * unit)
        factor = gamma(2 * 768) + gamma(2 * 2) + gamma(2 * 768) * gamma(2 * 2)
        for row in records:
            scale = Fraction(2) ** row['exponent']
            exact_effective_coordinates = [3 * scale - 3 * scale for index in range(768)]
            assert all(value == 0 for value in exact_effective_coordinates)
            expected = Fraction(2) ** (row['exponent'] - 22)
            actual = Fraction(row['output'])
            assert actual == expected and row['inner_a'] == 0
            word = struct.unpack('<I', struct.pack('<f', row['output']))[0]
            assert word == row['output_word']
            condition = 6 * scale * (2 + Fraction(1, 1 << 24))
            bound = factor * condition
            assert actual <= bound
            checked.append(dict(exponent=row['exponent'], effective_matrix_norm_squared='0',
                                exact_output='0', observed_output=str(actual), output_word=word,
                                conditioning_quantity=str(condition), arithmetic_error_upper=str(bound),
                                bound_covers_observed=True))
        result = dict(completed=True, rows=checked, count=len(checked), runtime_output=pin(raw),
                      compiler=compiler, scalar_model='round-to-nearest ties-to-even binary32, separate multiplication and addition',
                      n=768, rank=2, gamma_factor=str(factor),
                      theorem='An effective-matrix norm guard alone does not bound the arithmetic error of arbitrary unmerged factors',
                      scope='Six constructed counterexamples; no live model mutation and no original-ROCm impossibility claim',
                      actual_checkpoint_access=False, new_model_training_steps=0)
    except Exception as error:
        result['error'] = dict(type=type(error).__name__, message=str(error))
        raise
    finally:
        child_end = resource.getrusage(resource.RUSAGE_CHILDREN)
        result['host_cpu_seconds'] = time.process_time() - started_cpu
        result['child_cpu_seconds'] = child_end.ru_utime + child_end.ru_stime - child_start.ru_utime - child_start.ru_stime
        result['wall_seconds'] = time.monotonic() - started_wall
        result['finished_utc'] = datetime.now(timezone.utc).isoformat()
        (output / 'RESULT.public.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
