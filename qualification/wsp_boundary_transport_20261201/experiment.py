"""Frozen source-component experiment; no checkpoint edits or market sampling."""
from pathlib import Path
from fractions import Fraction as F
import copy
import hashlib
import json
import math
import os
import resource
import signal
import struct
import subprocess
import sys
import time
from reference import Reader, coefficients, exact_solve, source_qvi_parameters

HERE = Path(__file__).parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, value):
    with path.open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def cases():
    out = []
    for mu in [-.6, 0., .6]:
        for shift in [-.5, -.25, 0., .25, .5]:
            out.append(dict(name=f'physical_mu_{mu}_boundary_shift_cells_{shift}', kind=1,
                            old=[mu, -.5, .15, .5], new=[mu, -.5 + shift * (2./6.), .15, .5]))
    for name, new in [('identity', [0., 0., .5]), ('drive_up', [.5, 0., .5]),
                      ('drive_down', [-.5, 0., .5]), ('cost_up', [0., .5, .5]),
                      ('cost_down', [0., -.5, .5]), ('reset_up', [0., 0., .55]),
                      ('reset_down', [0., 0., .45])]:
        out.append(dict(name='source_qvi_'+name, kind=2, old=[0., 0., .5], new=list(new)))
    for cost in [.10, .20]:
        out.append(dict(name=f'fixed_boundary_cost_{cost}', kind=1,
                        old=[0., -.5, .15, .5], new=[0., -.5, cost, .5]))
    assert len(out) == 24
    return out


def pack(rows):
    data = bytearray(b'HTDPv001'+struct.pack('<I', len(rows)))
    for row in rows:
        data += struct.pack('<I', row['kind'])
        for label in ['old', 'new']:
            data += struct.pack('<'+'d'*len(row[label]), *row[label])
    return bytes(data)


def source_basis_transport(old_boundary, new_boundary, cost):
    # Execute the pinned Population::flow mass-writing loop on each basis vector.
    # This independent construction follows its accumulation order, not the
    # certificate builder's direct coefficient assignments.
    shift = (new_boundary-old_boundary)/(2./6.)
    matrix = []
    charge = []
    for basis in range(10):
        old = [float(i == basis) for i in range(10)]
        channel = list(old)
        channel[:6] = [0.]*6
        jumped = 0.
        upper = 0.
        for i, amount in enumerate(old[:6]):
            def cdf(j):
                return min(1., max(0., shift+float(j)-float(i)))
            jumped += amount*cdf(0)
            upper += amount*(1.-cdf(6))
            for j in range(6):
                channel[j] += amount*(cdf(j+1)-cdf(j))
        channel[5] += upper
        channel[6] += jumped
        matrix.extend(channel)
        charge.append(cost*jumped)
    return matrix, charge


def same_words(a, b):
    return struct.pack('<'+'d'*len(a), *a) == struct.pack('<'+'d'*len(b), *b)


def verify(rows, raw):
    reader = Reader(raw)
    assert reader.take(8) == b'HTDOv001' and reader.word() == len(rows)
    cache = {}
    results = []
    checks = 0
    coefficient_words = 0
    transport_words = 0

    def solve(matrix, reward):
        key = tuple(matrix+reward)
        if key not in cache:
            cache[key] = exact_solve(matrix, reward)
        return cache[key]

    def contains(interval, exact):
        nonlocal checks
        assert all(math.isfinite(x) for x in interval)
        assert F(interval[0]) <= exact <= F(interval[1]), (interval, str(exact))
        checks += 1

    for case in rows:
        ni, apos = reader.take(2)
        assert ni in [0, 1] and apos in [0, 1]
        systems = []
        for label in ['old', 'new']:
            p = reader.nums(4)
            matrix = reader.nums(100)
            reward = reader.nums(10)
            approx = reader.nums(10)
            e = reader.bands(10)
            v = reader.bands(10)
            truth = solve(matrix, reward)
            expected_m, expected_r = coefficients(p)
            assert same_words(matrix+reward, expected_m+expected_r)
            coefficient_words += 110
            if case['kind'] == 1:
                assert same_words(p, case[label])
            else:
                assert same_words(p, source_qvi_parameters(case[label]))
            for i in range(10):
                ew = sum(map(F, matrix[i*10:i*10+10]), F(0))
                assert ew > 0
                contains(e[i], ew)
                contains(v[i], truth[i])
            systems.append(dict(p=p, m=matrix, r=reward, approx=approx, truth=truth))
        old, new = systems
        matrix = reader.nums(100)
        charge = reader.nums(10)
        guess = reader.nums(10)
        assert all(math.isfinite(x) for x in guess)
        expected_k, expected_c = source_basis_transport(old['p'][1], new['p'][1], new['p'][2])
        assert same_words(matrix+charge, expected_k+expected_c)
        assert all(x >= 0 for x in matrix+charge)
        transport_words += 110
        a, direct, coupled, joint = [reader.bands(10) for _ in range(4)]
        mb, mc, k = [list(map(F, m)) for m in [old['m'], new['m'], matrix]]
        rb, rc, c = [list(map(F, r)) for r in [old['r'], new['r'], charge]]
        vb, vc = old['truth'], new['truth']
        mapped = [sum((k[i*10+j]*vc[j] for j in range(10)), F(0))-vb[i] for i in range(10)]
        delta = [mapped[i]-c[i] for i in range(10)]
        naive = [vc[i]-vb[i] for i in range(10)]
        advantage = [sum((mb[i*10+j]*delta[j] for j in range(10)), F(0)) for i in range(10)]
        for i in range(10):
            rhs = sum((k[i*10+j]*rc[j] for j in range(10)), F(0))-rb[i]
            rhs -= sum((mb[i*10+j]*c[j] for j in range(10)), F(0))
            for j in range(10):
                commutator = sum((mb[i*10+t]*k[t*10+j]-k[i*10+t]*mc[t*10+j] for t in range(10)), F(0))
                rhs += commutator*vc[j]
            assert rhs == advantage[i]
            contains(a[i], rhs)
            for interval in [direct[i], coupled[i], joint[i]]:
                contains(interval, delta[i])
        assert bool(ni) == all(x[0] >= 0 for x in joint)
        assert not ni or all(x >= 0 for x in delta)
        assert not apos or all(x >= 0 for x in advantage)
        assert delta[9] == 0 and joint[9] == (0., 0.)
        mass_deviation = [sum(k[i*10:i*10+10], F(0))-1 for i in range(10)]
        results.append(dict(name=case['name'], kind=case['kind'], native_noninferior=bool(ni),
                            exact_noninferior=all(x >= 0 for x in delta), nonnegative_rhs_theorem=bool(apos),
                            negative_rhs_states=sum(x < 0 for x in advantage),
                            negative_delta_states=sum(x < 0 for x in delta),
                            naive_same_index_noninferior=all(x >= 0 for x in naive),
                            mapped_without_charge_noninferior=all(x >= 0 for x in mapped),
                            naive_false_positive_states=sum(x >= 0 and y < 0 for x, y in zip(naive, delta)),
                            no_charge_false_positive_states=sum(x >= 0 and y < 0 for x, y in zip(mapped, delta)),
                            exact_delta=list(map(str, delta)), delta=list(map(float, delta)),
                            native_delta_bounds=joint, raw_same_index_delta=list(map(float, naive)),
                            mapped_without_charge_delta=list(map(float, mapped)),
                            exact_transport_row_mass_deviations=list(map(str, mass_deviation)),
                            immediate_event_charge=charge, old_physical_parameters=old['p'], new_physical_parameters=new['p'],
                            maximum_value_error=max(abs(float(x-F(y))) for s in systems for x, y in zip(s['truth'], s['approx']))))
    assert reader.at == len(raw)
    return dict(rows=results, zero_tolerance_interval_checks=checks,
                coefficient_words_bitwise_verified=coefficient_words,
                source_basis_transport_words_bitwise_verified=transport_words,
                distinct_exact_linear_solves=len(cache), false_accepts=0)


def controls(binary, out, input_bytes, rows):
    bad = [('truncated', input_bytes[:-1]), ('trailing', input_bytes+b'x'),
           ('magic', b'BADMAGIC'+input_bytes[8:]), ('oversize', b'x'*65537),
           ('zero_cases', b'HTDPv001'+struct.pack('<I', 0)),
           ('too_many_cases', b'HTDPv001'+struct.pack('<I', 129))]
    for name, index, value in [('nonfinite', 0, float('nan')), ('invalid_reset_deposit', 3, 100.),
                                ('invalid_cost', 2, -.1), ('invalid_drift', 0, 3.)]:
        case = copy.deepcopy(rows[0]); case['new'][index] = value
        bad.append((name, pack([case])))
    case = copy.deepcopy(rows[0]); case['kind'] = 3
    bad.append(('unknown_kind', pack([case])))
    case = copy.deepcopy(next(x for x in rows if x['kind'] == 2)); case['new'][0] = 1e300
    bad.append(('nonfinite_after_f32_cast', pack([case])))
    result = []
    before = resource.getrusage(resource.RUSAGE_CHILDREN); started = time.monotonic()
    for name, data in bad:
        ip, op = out/(name+'.input'), out/(name+'.output')
        ip.write_bytes(data)
        p = subprocess.run([str(binary), str(ip), str(op)], capture_output=True, timeout=10)
        (out/(name+'.stdout')).write_bytes(p.stdout)
        (out/(name+'.stderr')).write_bytes(p.stderr)
        assert p.returncode == 2 and not op.exists(), (name, p.returncode, p.stderr)
        result.append(dict(name=name, returncode=p.returncode, stderr=p.stderr.decode(),
                           input_sha256=sha(data), output_created=False))
    preserved = out/'EXISTING.output'; preserved.write_bytes(b'existing output must survive')
    p = subprocess.run([str(binary), str(out/'INPUT.bin'), str(preserved)], capture_output=True, timeout=10)
    assert p.returncode == 2 and preserved.read_bytes() == b'existing output must survive'
    result.append(dict(name='existing_output_preserved', returncode=p.returncode, stderr=p.stderr.decode()))
    fp_source = out/'force_fp_mode.c'
    fp_source.write_text('#include <xmmintrin.h>\n__attribute__((constructor)) static void set_mode(void){_mm_setcsr(_mm_getcsr() | MODE);}\n')
    for name, mode in [('FTZ', 0x8000), ('DAZ', 0x40), ('FTZ_DAZ', 0x8040)]:
        library, output = out/(name+'.so'), out/(name+'.output')
        build = subprocess.run(['cc', '-shared', '-fPIC', '-O2', f'-DMODE={mode}', str(fp_source), '-o', str(library)], capture_output=True, timeout=20)
        assert build.returncode == 0, build.stderr
        env = dict(os.environ); env['LD_PRELOAD'] = str(library)
        p = subprocess.run([str(binary), str(out/'INPUT.bin'), str(output)], env=env, capture_output=True, timeout=10)
        assert p.returncode == 2 and b'gradual underflow required' in p.stderr and not output.exists(), (name, p.returncode, p.stderr)
        result.append(dict(name=name, returncode=p.returncode, stderr=p.stderr.decode(),
                           library_sha256=sha(library.read_bytes()), output_created=False))
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return result, (after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime), time.monotonic()-started


def run(binary, out):
    def cpu_cap(signum, frame):
        raise TimeoutError('frozen verifier CPU budget exhausted')
    signal.signal(signal.SIGXCPU, cpu_cap)
    remaining = math.ceil(time.process_time()+120.)
    resource.setrlimit(resource.RLIMIT_CPU, (remaining, remaining+2))
    out.mkdir(exist_ok=False)
    source = {p.name:sha(p.read_bytes()) for p in HERE.iterdir() if p.suffix in ['.py', '.rs', '.md', '.json']}
    rows = cases(); write(out/'CASES.json', rows)
    input_bytes = pack(rows); (out/'INPUT.bin').write_bytes(input_bytes)
    write(out/'PRE_EXECUTION_SEAL.json', dict(sources=source, binary_sha256=sha(binary.read_bytes()),
          input_sha256=sha(input_bytes), cases=len(rows), new_worlds=0, training_steps=0))
    before = resource.getrusage(resource.RUSAGE_CHILDREN); wall = time.monotonic()
    p = subprocess.run([str(binary), str(out/'INPUT.bin'), str(out/'OUTPUT.bin')], capture_output=True, timeout=30)
    elapsed = time.monotonic()-wall; after = resource.getrusage(resource.RUSAGE_CHILDREN)
    (out/'NATIVE.stdout').write_bytes(p.stdout); (out/'NATIVE.stderr').write_bytes(p.stderr)
    timing = dict(returncode=p.returncode, native_wall_seconds=elapsed,
                  native_cpu_seconds=(after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime),
                  output_sha256=sha((out/'OUTPUT.bin').read_bytes()) if (out/'OUTPUT.bin').exists() else None)
    write(out/'NATIVE_EXECUTION_RECEIPT.json', timing)
    assert p.returncode == 0, p.stderr
    start = time.process_time(); result = verify(rows, (out/'OUTPUT.bin').read_bytes()); cpu = time.process_time()-start
    write(out/'EXACT_VERIFICATION.json', result)
    control_rows, control_cpu, control_wall = controls(binary, out, input_bytes, rows)
    result.update(schema='hepta.boundary-transport-component-qualification.v1',
                  scope='one source-based boundary switch followed by frozen nominal component; not six-tick network NDU',
                  cases=len(rows), **timing, control_cpu_seconds=control_cpu, control_wall_seconds=control_wall,
                  exact_verifier_cpu_seconds=cpu, controls=control_rows, input_sha256=sha(input_bytes),
                  new_worlds=0, training_steps=0, model_promotions=0,
                  physical_parameter_ablations_not_admitted_weight_edits=True)
    write(out/'RESULT.json', result)
    print(json.dumps({k:v for k,v in result.items() if k not in ['rows', 'controls']}, indent=2))


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
