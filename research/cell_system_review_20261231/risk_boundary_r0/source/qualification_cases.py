"""Predeclared deterministic ABI cases; no scientific observations or fits."""
import struct
import reference as R


def positive_cases():
    u = [R.D5 - 31] + [1] * 31
    v = [1, R.D5 - 31] + [1] * 30
    laws = list(zip(u, v))
    result = []

    def add(label, alternate, counts):
        center = R.shrink(alternate)
        result.append({'id': label, 'origin': 'deterministic_arithmetic_boundary',
                       'rows': [pair + (n,) for pair, n in zip(laws, counts)],
                       'alternate': alternate, 'center': center,
                       'risk_boundary': R.boundary(center)})

    alternates = (R.Q//4, R.BASE-8, R.BASE-6, R.BASE-2,
                  R.BASE+2, R.BASE+6, R.BASE+8, 3*R.Q//4)
    for alternate in alternates:
        for n in (1, 2, 3, R.NMAX-1, R.NMAX):
            add('first_' + str(alternate) + '_' + str(n), alternate, [n]+[0]*31)
        add('second_' + str(alternate), alternate, [0, R.NMAX]+[0]*30)
        add('all_support_' + str(alternate), alternate, [512]*32)
    for alternate in (R.BASE-1, R.BASE, R.BASE+1):
        add('no_update_' + str(alternate), alternate, [512]*32)
    alternate = R.Q//4
    d = R.boundary(R.shrink(alternate))
    numerator = (R.Q-alternate)*u[0]+alternate*v[0]
    denominator = (R.Q-d)*u[0]+d*v[0]
    crossing = next(n for n in range(1, R.NMAX+1)
                    if pow(numerator, n) >= R.M*pow(denominator, n))
    R.need(1 < crossing < R.NMAX, 'interior deterministic threshold crossing')
    for n in (crossing-1, crossing, crossing+1):
        add('threshold_'+str(n), alternate, [n]+[0]*31)
    R.need(len(result) == len({c['id'] for c in result}) == 62, 'fixed 62 cases')
    for case in result:
        R.validate(case['rows'], case['alternate'], case['center'], case['risk_boundary'])
    return result


def invalid_packets():
    u = [R.D5-31]+[1]*31
    v = [1, R.D5-31]+[1]*30
    rows = [(a, b, int(i == 0)) for i, (a, b) in enumerate(zip(u, v))]
    center = R.shrink(R.Q//4)
    d = R.boundary(center)
    packet = R.encode_input(rows, R.Q//4, center, d)

    def change(changes):
        raw = bytearray(packet)
        for word, value in changes:
            struct.pack_into('<Q', raw, 8*word, value)
        return bytes(raw)

    mutations = (
        ('magic', 0, 0), ('old_schema', 1, 1), ('D5', 2, R.D5+1), ('Q', 3, R.Q+1),
        ('alternate_low', 4, R.Q//4-1), ('alternate_high', 4, 3*R.Q//4+1),
        ('alternate_u64max', 4, (1<<64)-1), ('midpoint', 5, R.BASE),
        ('midpoint_u64max', 5, (1<<64)-1), ('old_denominator', 6, center),
        ('risk_boundary_plus_one', 6, d+1), ('risk_boundary_u64max', 6, (1<<64)-1),
        ('support', 7, 31), ('total_zero', 8, 0), ('total_high', 8, R.NMAX+1),
        ('total_mismatch', 8, 2), ('reserved', 9, 1),
        ('u_zero', 10, 0), ('u_high', 10, R.D5+1), ('v_zero', 11, 0),
        ('v_high', 11, R.D5+1), ('count_high', 12, R.NMAX+1),
        ('count_u64max', 12, (1<<64)-1), ('u_normalization', 10, R.D5-32),
        ('v_normalization', 11, 2),
    )
    invalid = [(name, change([(word, value)])) for name, word, value in mutations]
    invalid.extend([
        ('identical_laws', change([(11+3*i, u[i]) for i in range(32)])),
        ('zero_aggregate', change([(12, 0)])),
        ('excess_aggregate', change([(12, R.NMAX), (15, 1), (8, R.NMAX)])),
    ])
    result = [(name, raw, R.OUTPUT_BYTES, R.WORK_BYTES, 0, 0xffffffff)
              for name, raw in invalid]
    result.extend([
        ('input_short', packet[:-1], R.OUTPUT_BYTES, R.WORK_BYTES, 0, 0xffffffff),
        ('input_long', packet+b'\0', R.OUTPUT_BYTES, R.WORK_BYTES, 0, 0xffffffff),
        ('output_short', packet, R.OUTPUT_BYTES-1, R.WORK_BYTES, 0, 0xffffffff),
        ('output_long', packet, R.OUTPUT_BYTES+1, R.WORK_BYTES, 0, 0xffffffff),
        ('work_short', packet, R.OUTPUT_BYTES, R.WORK_BYTES-1, 0, 0xffffffff),
        ('work_above_foreign_extent', packet, R.OUTPUT_BYTES, R.WORK_BYTES+1, 1, 0),
    ])
    R.need(len(result) == 34, 'fixed nonalias refusal count')
    return result
