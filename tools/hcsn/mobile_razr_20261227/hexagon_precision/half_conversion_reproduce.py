#!/usr/bin/env python3
"""Reproduce the retained HOST-only IEEE binary16 conversion check.

This runner was materialized after the original one-off Python invocation.
It is an equivalent reproducible runner, not an archived copy of that invocation.
The original C wrapper, candidate header, and result JSON are SHA256-pinned.
--describe validates inputs and prints provenance; it does not compile or test.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
HEADER_SHA = '7cd1cf7118b269b96cb08fdac6468df327a04370e8ab76809d61a434517d8680'
WRAPPER_SHA = 'd580c4a6e4755f6b9aa0157765e9c13e1c6d077290a0036dcb97a831d23ba1a4'
RESULT_SHA = '0274ea5cbbce560fbf3bf8bd620fd7e1849b54c1a2e769149add979de2f1a98f'
REPOSITORY_CANDIDATE = 'tools/hcsn/mobile_razr_20261227/candidates/021/leased_stem_qnn_fp16_r5'
SEED = 20261231
RANDOM_WORDS = 1_000_000


def pinned(path, sha):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise RuntimeError('Pinned input differs: ' + str(path))
    return raw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate-root', type=Path, required=True,
                   help='Directory containing source-r5/lsq_half.h; repository path: ' + REPOSITORY_CANDIDATE)
    p.add_argument('--wrapper', type=Path, default=HERE / 'half_validation.c')
    p.add_argument('--historical-result', type=Path, default=HERE / 'half_conversion_validation.json')
    p.add_argument('--compiler', default='cc')
    p.add_argument('--describe', action='store_true')
    p.add_argument('--output', type=Path, help='New result file; never overwrites an existing file')
    args = p.parse_args()
    candidate = args.candidate_root.resolve(strict=True)
    header = candidate / 'source-r5' / 'lsq_half.h'
    pinned(header, HEADER_SHA)
    wrapper = pinned(args.wrapper, WRAPPER_SHA)
    historical = pinned(args.historical_result, RESULT_SHA)
    description = {
        'runner_provenance': 'newly materialized equivalent reproduction; original one-off Python source not retained',
        'candidate_repository_directory': REPOSITORY_CANDIDATE,
        'header': {'path': str(header), 'sha256': HEADER_SHA},
        'wrapper': {'path': str(args.wrapper), 'sha256': WRAPPER_SHA},
        'historical_result': {'path': str(args.historical_result), 'sha256': RESULT_SHA},
        'random_generator': 'numpy.random.default_rng(20261231).integers(0, 2**32, 1000000, dtype=uint32)',
        'expected_finite_half_codes': 63488,
        'expected_finite_random_float32_words': 996090,
        'phone_operations': 0,
        'test_executed': False,
    }
    if args.describe:
        print(json.dumps(description, indent=2))
        return 0
    import numpy as np
    compiler = shutil.which(args.compiler)
    if compiler is None:
        raise RuntimeError('C compiler not found: ' + args.compiler)
    with tempfile.TemporaryDirectory(prefix='hepta-half-reproduce-') as temp:
        temp = Path(temp)
        # Copy only the pinned wrapper so its quoted include cannot accidentally
        # select a different source-r5 directory next to the original wrapper.
        source = temp / 'half_validation.c'
        source.write_bytes(wrapper)
        library = temp / 'half_validation.so'
        subprocess.run([compiler, '-std=c11', '-O2', '-fno-fast-math', '-fPIC', '-shared',
                        '-I', str(candidate), str(source), '-o', str(library)],
                       check=True, capture_output=True)
        native = ctypes.CDLL(str(library))
        u16p = ctypes.POINTER(ctypes.c_uint16)
        f32p = ctypes.POINTER(ctypes.c_float)
        native.audit_from_half.argtypes = [u16p, f32p, ctypes.c_size_t]
        native.audit_from_half.restype = None
        native.audit_to_half.argtypes = [f32p, u16p, ctypes.c_size_t]
        native.audit_to_half.restype = None

        all_half = np.arange(1 << 16, dtype=np.uint16)
        finite_half = np.ascontiguousarray(all_half[(all_half & np.uint16(0x7c00)) != np.uint16(0x7c00)])
        actual_float = np.empty(finite_half.size, dtype=np.float32)
        native.audit_from_half(finite_half.ctypes.data_as(u16p),
                               actual_float.ctypes.data_as(f32p), finite_half.size)
        expected_float = finite_half.view(np.float16).astype(np.float32)
        from_mismatches = int(np.count_nonzero(actual_float.view(np.uint32) != expected_float.view(np.uint32)))

        words = np.random.default_rng(SEED).integers(0, 1 << 32, size=RANDOM_WORDS, dtype=np.uint32)
        finite = (words & np.uint32(0x7f800000)) != np.uint32(0x7f800000)
        values = np.ascontiguousarray(words[finite].view(np.float32))
        actual_half = np.empty(values.size, dtype=np.uint16)
        native.audit_to_half(values.ctypes.data_as(f32p),
                             actual_half.ctypes.data_as(u16p), values.size)
        with np.errstate(over='ignore', under='ignore', invalid='ignore'):
            expected_half = values.astype(np.float16).view(np.uint16)
        to_mismatches = int(np.count_nonzero(actual_half != expected_half))
        result = {
            'scope': 'HOST only independent NumPy IEEE binary16 conversion check',
            'half_to_float_finite_cases': int(finite_half.size),
            'half_to_float_mismatches': from_mismatches,
            'float32_to_half_finite_random_cases': int(values.size),
            'float32_to_half_mismatches': to_mismatches,
            'random_seed': SEED,
            'passed': from_mismatches == 0 and to_mismatches == 0,
        }
        encoded = (json.dumps(result, indent=2) + '\n').encode()
        if args.output:
            fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(encoded)
        sys.stdout.write(encoded.decode())
        matches_history = encoded == historical
        print(json.dumps({'numpy_version': np.__version__, 'result_sha256': hashlib.sha256(encoded).hexdigest(),
                          'matches_retained_historical_bytes': matches_history,
                          'phone_operations': 0}), file=sys.stderr)
        return 0 if result['passed'] and matches_history else 1


if __name__ == '__main__':
    raise SystemExit(main())
