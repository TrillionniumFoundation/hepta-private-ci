"""One bounded public43 reconstruction + exact saved mass/bank concatenation.

No NumPy/SciPy, model, hidden, represent, label selection, DP, optimizer or
candidate. Divisions are exactly rounded rational-to-binary64 conversions.
The same finite data are used as in the reviewed original public_features.
"""
from fractions import Fraction as F
from pathlib import Path
import ctypes
import gzip
import hashlib
import json
import math
import os
import platform
import resource
import signal
import struct
import sys
import time
import traceback

START = time.monotonic()
CPU = time.process_time()
COUNTS = {'public43_calls_started': 0, 'public43_calls_completed': 0,
          'copied_mass_bank_words': 0, 'X85_rows_written': 0,
          'new_represent': 0, 'new_hidden48': 0, 'new_head_forward': 0,
          'new_Actor': 0, 'new_DP': 0, 'new_backward': 0, 'new_optimizer': 0,
          'new_world': 0, 'new_label': 0, 'new_weight_candidate': 0}
OUTPUT_BYTES = 0


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def read_pin(pin):
    p = Path(pin['path'])
    need(p.is_file() and not p.is_symlink(), 'regular pinned source/input')
    b = p.read_bytes()
    need(len(b) == pin['bytes'] and sha(b) == pin['sha256'], 'file pin: '+str(p))
    return b


def save(name, raw):
    global OUTPUT_BYTES
    need(OUTPUT_BYTES+len(raw) <= 8388608, '8 MiB output bound')
    p = OUT/name
    with p.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    OUTPUT_BYTES += len(raw)
    return {'path': name, 'bytes': len(raw), 'sha256': sha(raw)}


def rounded_divide(value, denominator):
    need(type(value) in (int, float) and type(denominator) is int and denominator > 0,
         'source public feature scalar types')
    if type(value) is float and value == 0.0:
        return value  # Positive denominator preserves even a stored -0.0.
    exact = F(value)/denominator
    result = float(exact)
    need(math.isfinite(result), 'finite reconstructed public coordinate')
    previous = math.nextafter(result, -math.inf)
    following = math.nextafter(result, math.inf)
    need(math.isfinite(previous) and math.isfinite(following), 'bounded source public coordinate')
    twice = 2*exact
    lower = F(result)+F(previous)
    upper = F(result)+F(following)
    even = struct.unpack('<Q', struct.pack('<d', result))[0] % 2 == 0
    need((lower < twice < upper) or (even and twice in (lower, upper)),
         'exact midpoint verification of nearest-even division')
    return result


def public43(public, state):
    # Exactly the frozen legacy36 feature order, then six drives + prior width.
    # Fraction division supplies round-to-nearest-even binary64 directly.
    pending = state['pending']
    v = [rounded_divide(state['tick'], 6), rounded_divide(state['budget'], 3),
         rounded_divide(state['elapsed'], 9), state['charges'],
         float(state['broken']), float(pending is not None),
         rounded_divide(pending['due_tick']-state['tick'], 2) if pending else 0.,
         state['last_symbol'], state['last_reliability'], public['latency_price'],
         public['repair_price'], public['failure_probability']]
    for i in range(6):
        v += [rounded_divide(public['duration'][i], 2), public['reliability'][i],
              public['read_price'][i], rounded_divide(public['read_delay'][i], 2)]
    v += public['drive'] + [public['prior_distance']]
    need(len(v) == 43 and all(type(x) in (int, float) and math.isfinite(x) for x in v),
         'complete finite public43')
    return struct.pack('<43d', *v)


def timeout(*_):
    raise TimeoutError('frozen wall20 limit')


need(len(sys.argv) == 3, 'protocol path and SHA required')
raw = Path(sys.argv[1]).read_bytes()
need(sha(raw) == sys.argv[2], 'reviewed protocol bytes')
P = json.loads(raw)
need(P['schema'] == 'hepta.x85-public43-saved-feature-reconstruction-once.v1', 'protocol schema')
OUT = Path(P['execution_root'])
OUT.mkdir(mode=0o700)
save('EXECUTION_CLAIM.json', canonical({'protocol_sha256': sha(raw), 'pid': os.getpid(),
    'scientific_key': P['scientific_key'], 'no_automatic_retry': True}))
resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (8388608, 8388608))
signal.signal(signal.SIGALRM, timeout)
signal.alarm(20)
exit_code = 0
try:
    for pin in P['sources'].values():
        read_pin(pin)
    read_pin(P['method'])
    inputs = {name: read_pin(pin) for name, pin in P['inputs'].items()}
    need(platform.system() == 'Linux' and platform.machine() == 'x86_64' and
         sys.byteorder == 'little' and sys.float_info.radix == 2 and
         sys.float_info.mant_dig == 53 and sys.float_info.max_exp == 1024,
         'binary64 scalar contract')
    libc = ctypes.CDLL(None)
    getround = libc.fegetround
    getround.argtypes = []
    getround.restype = ctypes.c_int
    need(getround() == 0, 'Linux x86_64 FE_TONEAREST')
    observed = {'schema': 'hepta.public43-readonly-scalar-runtime.v1', 'python': sys.version,
                'executable': str(Path(sys.executable).resolve()),
                'executable_sha256': sha(Path(sys.executable).resolve().read_bytes()),
                'machine': platform.machine(), 'byteorder': sys.byteorder,
                'fegetround': getround(), 'original_Actor_profile_equivalence_claim': False}
    save('RUNTIME_OBSERVED.json', canonical(observed))
    recovery = json.loads(inputs['recovery_result'])
    need(recovery['counts']['row_identity_checks'] == 2288 and
         recovery['counts']['copied_mass_bank_F64_words'] == 96096 and
         recovery['counts']['new_represent'] == recovery['counts']['new_hidden48'] == 0,
         'saved-feature recovery completed without model')
    records = json.loads(gzip.decompress(inputs['state_records']))
    mapping = json.loads(gzip.decompress(inputs['row_map']))['rows']
    identities = json.loads(inputs['identities'])['rows']
    need(len(records['rows']) == len(mapping) == len(identities) == 2288 and
         len(records['worlds']) == 289, 'frozen row and world counts')
    worlds = {(r['domain'], r['world_index']): r for r in records['worlds']}
    need(len(worlds) == 289 and len(inputs['mass_bank42']) == 2288*42*8, 'complete stored features')
    pub_rows, x_rows, xbar_rows, row_receipts = [], [], [], []
    for i, row in enumerate(records['rows']):
        need(row['row'] == mapping[i]['row'] == i and mapping[i]['original_identity'] == identities[i],
             'unchanged original row identities and order')
        world = worlds[(row['domain'], row['world_index'])]
        mb = inputs['mass_bank42'][i*336:(i+1)*336]
        need(sha(mb) == mapping[i]['mass_bank42_word_sha256'], 'source copied word identity')
        need(sha(json.dumps(row['state_record'],sort_keys=True,separators=(',',':'),allow_nan=False).encode())
             == mapping[i]['state_record_sha256'], 'source selected state identity')
        COUNTS['public43_calls_started'] += 1
        pub = public43(world['public'], row['state_record'])
        COUNTS['public43_calls_completed'] += 1
        x = pub + mb
        need(len(x) == 680, 'pub43, mass33, bank9 exact order')
        xb = x + struct.pack('<d', 1.0)
        pub_rows.append(pub)
        x_rows.append(x)
        xbar_rows.append(xb)
        row_receipts.append({'row': i, 'public43_sha256': sha(pub), 'X85_sha256': sha(x),
                             'XBAR86_sha256': sha(xb), 'mass_bank42_sha256': sha(mb)})
        COUNTS['copied_mass_bank_words'] += 42
    need(COUNTS['public43_calls_completed'] == 2288, 'exact finite reconstruction count')
    pins = [save('PUBLIC43.f64le', b''.join(pub_rows)), save('X85.f64le', b''.join(x_rows)),
            save('XBAR86.f64le', b''.join(xbar_rows)),
            save('ROW_WORD_IDENTITIES.json.gz', gzip.compress(canonical({'rows': row_receipts}), mtime=0))]
    COUNTS['X85_rows_written'] = 2288
    for pin in P['inputs'].values():
        read_pin(pin)
    answer = {'schema': 'hepta.x85-reconstruction-result.v1', 'status': 'X85_RECONSTRUCTED_HIDDEN_NOT_YET_CHECKED',
              'protocol_sha256': sha(raw), 'counts': COUNTS, 'outputs': pins,
              'existing_mass_bank_words_unchanged': True, 'original_row_order_unchanged': True,
              'original_Actor_profile_equivalence_claim': False, 'baseline_hidden_compared': False,
              'quality_or_edit_claim': False, 'automatic_retry': False}
except BaseException as exc:
    exit_code = 1
    answer = {'schema': 'hepta.x85-reconstruction-result.v1', 'status': 'RECONSTRUCTION_FAILED_NO_RETRY',
              'protocol_sha256': sha(raw), 'counts': COUNTS, 'error': type(exc).__name__+': '+str(exc),
              'traceback': traceback.format_exc(), 'automatic_retry': False}
answer.update({'CPU_seconds': time.process_time()-CPU, 'wall_seconds': time.monotonic()-START,
               'maxrss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               'output_bytes_before_result': OUTPUT_BYTES, 'exit_code': exit_code})
save('RESULT.json', canonical(answer))
print(json.dumps(answer, sort_keys=True))
sys.exit(exit_code)
