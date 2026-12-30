"""Independent exact-rational qualification of the represented-input descent gate."""
import argparse
import ctypes
import datetime
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import random
import struct
import sys
import time

SIGN, ABS, INF, QNAN = 1 << 63, (1 << 63) - 1, 0x7ff0000000000000, 0x7ff8000000000000

def bits(value):
    return struct.unpack('<Q', struct.pack('<d', value))[0]

def value(word):
    return struct.unpack('<d', struct.pack('<Q', word))[0]

def down(word):
    mag = word & ABS
    if mag >= INF:
        return word
    if mag == 0:
        return SIGN | 1
    return word + 1 if word & SIGN else word - 1

def main(directory):
    root = Path(directory).resolve()
    start = time.perf_counter()
    generic = ctypes.CDLL(str(root / 'decline_bound.so'))
    scalar = ctypes.CDLL(str(root / 'binary64_scalar.so'))
    for name in ['decline_bound', 'decline_gate']:
        fn = getattr(generic, name)
        fn.argtypes = [ctypes.c_uint64] * 5
        fn.restype = ctypes.c_uint64 if name == 'decline_bound' else ctypes.c_uint32
    for name in ['add64', 'mul64']:
        fn = getattr(scalar, name)
        fn.argtypes = [ctypes.c_uint64] * 2
        fn.restype = ctypes.c_uint64

    def mul_up(a, b):
        if a == 0 or b == 0:
            return 0
        c = int(scalar.mul64(a, b))
        return c + 1 if c < INF else c

    def scalar_chain(p, e, h, r, n):
        if any(x >= INF for x in [p, e, h, r, n]):
            return QNAN
        rhs = mul_up(e, r)
        hrr = mul_up(mul_up(mul_up(bits(0.5), h), r), r)
        lower = down(int(scalar.add64(p, rhs ^ SIGN)))
        lower = down(int(scalar.add64(lower, hrr ^ SIGN)))
        return down(int(scalar.add64(lower, n ^ SIGN)))

    cases = [
        (1.0, .1, .2, 1.0, .1), (1.0, .5, 1.0, 1.0, 0.0),
        (math.nextafter(1.0, math.inf), .5, 1.0, 1.0, 0.0),
        (math.nextafter(1.0, -math.inf), .5, 1.0, 1.0, 0.0),
        (0.0, 0.0, 0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 1e308, 0.0),
        (1.0, 1e308, 1e308, 1e308, 0.0), (1.0, 1.0, 1.0, 0.0, 0.0),
        (5e-324, 0.0, 0.0, 0.0, 0.0), (1e-300, 5e-324, 5e-324, 5e-324, 0.0),
        (1e308, 5e-324, 0.0, 1e308, 5e-324), (1.0, 0.0, 1e308, 0.0, 0.0),
    ]
    rng = random.Random(20261229)
    for _ in range(2048):
        cases.append(tuple(math.ldexp(rng.uniform(0.5, 1.0), rng.randrange(-1070, 1024))
                           if rng.random() > .1 else 0.0 for _ in range(5)))
    for _ in range(2048):
        r = rng.uniform(0, 4)
        e, h, n = [rng.uniform(0, .2) for _ in range(3)]
        penalty = e*r + .5*h*r*r + n
        p = penalty * rng.uniform(.6, 1.6)
        cases.append((p, e, h, r, n))
    records = []
    accepted = positive_exact = conservative_denials = 0
    for i, row in enumerate(cases):
        inputs = [bits(x) for x in row]
        got = int(generic.decline_bound(*inputs))
        gate = int(generic.decline_gate(*inputs))
        expected = scalar_chain(*inputs)
        if got != expected:
            raise AssertionError(('cross-profile bits', i, inputs, got, expected))
        p, e, h, r, n = [Fraction.from_float(x) for x in row]
        exact = p - e*r - Fraction(1,2)*h*r*r - n
        lower = value(got)
        if math.isfinite(lower) and Fraction.from_float(lower) > exact:
            raise AssertionError(('not an outward lower bound', i, row, lower, exact))
        if math.isinf(lower) and lower > 0:
            raise AssertionError(('positive infinity bound', i))
        if gate != int(0 < got < INF):
            raise AssertionError(('gate bits', i))
        if gate and exact <= 0:
            raise AssertionError(('false acceptance', i, row, exact))
        if exact > 0:
            positive_exact += 1
            conservative_denials += int(not gate)
        accepted += gate
        records.append({'case':i,'inputs_u64':[f'{w:016x}' for w in inputs],
                        'bound_u64':f'{got:016x}','gate':gate,'exact_sign':(exact>0)-(exact<0)})
    controls = []
    for position in range(5):
        for malformed in [-1.0, -0.0, math.inf, -math.inf, math.nan]:
            inputs = [bits(1.0), bits(0.01), bits(0.01), bits(1.0), bits(0.01)]
            inputs[position] = bits(malformed)
            got, gate = int(generic.decline_bound(*inputs)), int(generic.decline_gate(*inputs))
            if got != QNAN or gate != 0:
                raise AssertionError(('invalid accepted', position, inputs, got, gate))
            controls.append({'position':position,'input_u64':f'{inputs[position]:016x}',
                             'bound_u64':f'{got:016x}','gate':gate})
    packed = ''.join(json.dumps(r, sort_keys=True)+'\n' for r in records+controls).encode()
    (root / 'decline_cases.jsonl').write_bytes(packed)
    sample = [bits(x) for x in cases[0]]
    timings = {}
    for name, fn in [('hia_complete_bound',generic.decline_bound),('hosted_sse2_chain',scalar_chain)]:
        batches = []
        for _ in range(5):
            before = time.perf_counter()
            for _ in range(2000):
                fn(*sample)
            batches.append((time.perf_counter()-before)*1e9/2000)
        timings[name+'_ns_per_call'] = batches
    try:
        import numpy as np
        a = np.random.default_rng(20261229).normal(size=(24, 16))
        b = np.random.default_rng(20261230).normal(size=24)
        gram, rhs = a.T @ a + .1*np.eye(16), a.T @ b
        solution = np.linalg.solve(gram, rhs)
        residual = float(np.max(np.abs(gram @ solution-rhs)))
        if residual >= 1e-10:
            raise AssertionError(('numpy ridge residual', residual))
        numpy_smoke = {'version':np.__version__,'ridge_residual_max_abs':residual,
                       'coefficient_norm':float(np.linalg.norm(solution))}
    except ImportError:
        numpy_smoke = {'available':False}
    result = {
        'schema':'pft-outward-descent-gate-qualification-v1','ok':True,
        'observed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'python':sys.version,'platform':platform.platform(),'machine':platform.machine(),
        'valid_cases':len(cases),'invalid_cases':len(controls),'accepted':accepted,
        'positive_exact':positive_exact,'conservative_denials':conservative_denials,
        'cross_profile_bit_mismatches':0,'exact_rational_bound_violations':0,
        'false_acceptances':0,'case_sha256':hashlib.sha256(packed).hexdigest(),
        'libraries':{n:hashlib.sha256((root/n).read_bytes()).hexdigest()
                     for n in ['decline_bound.so','binary64_scalar.so']},
        'build_receipts':{n:json.loads((root/n).read_text())
                          for n in ['decline_build.json','scalar_build.json']},
        'sample_cases':records[:12],'timings':timings,'numpy_smoke':numpy_smoke,
        'elapsed_seconds':time.perf_counter()-start,
        'scope':{'full_bound_native_hia':True,'sse2_orchestration_hosted':True,
                 'represented_inputs_only':True,'caller_error_bounds_proved_here':False,
                 'universal_software_f64_refinement_proved':False,'production_activated':False},
    }
    (root/'decline_qualification.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k not in ['build_receipts','sample_cases']},sort_keys=True))
    return result

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--directory', default='.')
    main(p.parse_args().directory)
