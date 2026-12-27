"""SOURCE_ONLY. Exact column compatibility, no Gram, candidate, or model code.

The diagnostic processes G first, then N. It certifies the completed G rank
and the final joint rank only if completed. It does not separately compute N's
rank. Any resource stop is UNRESOLVED, never a feasible/infeasible conclusion.
"""
from dataclasses import dataclass
import hashlib
import struct
import sys
import time

WIDTH = 768
GCOLS = 280
COLS = 504
MAX_BITS = 524288
CAPS = {
    'initial_f32_decodes': 390144,
    'target_products': 774144,
    'target_additions': 774144,
    'fraction_free_updates': 2000000,
    'fraction_free_products': 4000000,
    'fraction_free_subtractions': 2000000,
    'fraction_free_divisions': 2000000,
    'verification_f32_decodes': 4000000,
    'verification_products': 4000000,
    'verification_additions': 5000000,
    'duplicate_target_subtractions': 2016,
}


class Unresolved(Exception):
    pass


class Budget:
    def __init__(self):
        self.started = time.process_time_ns()
        self.counts = {k: 0 for k in CAPS}
        self.max_integer_bits = 0
        self.basis_object_bytes = 0
        self.ticks = 0

    def hit(self, name, n=1):
        value = self.counts[name] + n
        if value > CAPS[name]:
            raise Unresolved('operation_cap:' + name)
        self.counts[name] = value
        self.ticks += n
        if self.ticks >= 128:
            self.ticks = 0
            self.check_time()

    def check_time(self):
        if time.process_time_ns() - self.started > 40000000000:
            raise Unresolved('cooperative_cpu_40s')

    def check(self, value):
        bits = abs(value).bit_length()
        if bits > MAX_BITS:
            raise Unresolved('integer_bit_cap')
        self.max_integer_bits = max(self.max_integer_bits, bits)
        return value

    def multiply(self, a, b, category):
        if abs(a).bit_length() + abs(b).bit_length() > MAX_BITS:
            raise Unresolved('product_bit_precheck')
        self.hit(category)
        return self.check(a * b)

    def add(self, a, b, category):
        self.hit(category)
        return self.check(a + b)


def signed_hex(v):
    return ('-' if v < 0 else '') + format(abs(v), 'x')


def primary_decode(raw, budget):
    if len(raw) % 4:
        raise ValueError('F32 byte extent')
    values = []
    canonical = bytearray(raw)
    for j, (word,) in enumerate(struct.iter_unpack('<I', raw)):
        budget.hit('initial_f32_decodes')
        exp = (word >> 23) & 255
        frac = word & 0x7fffff
        if exp == 255:
            raise ValueError('nonfinite original F32')
        v = frac if exp == 0 else (0x800000 | frac) << (exp - 1)
        if word >> 31:
            v = -v
        if abs(v).bit_length() > 277:
            raise ValueError('I149 bound')
        values.append(budget.check(v))
        if word == 0x80000000:
            canonical[4*j:4*j+4] = b'\0\0\0\0'
    return tuple(values), bytes(canonical)


def verification_decode(raw, budget):
    """Independent bit extraction from ORIGINAL bytes, never echelon values."""
    if len(raw) % 4:
        raise ValueError('verification extent')
    out = []
    for offset in range(0, len(raw), 4):
        budget.hit('verification_f32_decodes')
        u = int.from_bytes(raw[offset:offset+4], 'little')
        sign = -1 if u >= 2147483648 else 1
        unsigned = u % 2147483648
        exponent, fraction = divmod(unsigned, 8388608)
        if exponent == 255:
            raise ValueError('verification nonfinite')
        if exponent == 0:
            out.append(budget.check(sign * fraction))
        else:
            out.append(budget.check(sign * (8388608 + fraction) * (1 << (exponent - 1))))
    return tuple(out)


def column_location(j):
    if not 0 <= j < COLS:
        raise ValueError('fixed column index')
    if j < GCOLS:
        return 32 + j // 7, j % 7, 'G'
    q = j - GCOLS
    return q // 7, q % 7, 'N'


def column_bytes(packed, j):
    ordinal, marker, _ = column_location(j)
    offset = (ordinal * 7 + marker) * WIDTH * 4
    return packed[offset:offset + WIDTH * 4]


def target(values, arows, j, budget):
    _, _, group = column_location(j)
    a = arows['parent' if group == 'G' else 'current']
    out = []
    for row in range(2):
        total = 0
        for k in range(WIDTH):
            product = budget.multiply(a[row*WIDTH+k], values[k], 'target_products')
            total = budget.add(total, product, 'target_additions')
        if abs(total).bit_length() > 564:
            raise ValueError('I298 target bound')
        out.append(total)
    return (0, 0, *out) if group == 'G' else (*out, 0, 0)


def independent_image(packed, factors_raw, indices, coefficients, budget):
    """Reconstruct Xc and Zc from original words using group sums.

    Z=[0;Ap G] for guard columns and [Ac N;0] for new columns.
    No computed target/echelon vector is accepted as this verifier's oracle.
    """
    if len(indices) != len(coefficients) or len(set(indices)) != len(indices):
        raise ValueError('relation index extent')
    sums = {'G': [0] * WIDTH, 'N': [0] * WIDTH}
    for j, coefficient in zip(indices, coefficients, strict=True):
        if not coefficient:
            continue
        vals = verification_decode(column_bytes(packed, j), budget)
        group = column_location(j)[2]
        for k, v in enumerate(vals):
            prod = budget.multiply(coefficient, v, 'verification_products')
            sums[group][k] = budget.add(sums[group][k], prod, 'verification_additions')
    x = tuple(budget.add(sums['G'][k], sums['N'][k], 'verification_additions') for k in range(WIDTH))
    z = []
    for role, group in [('current', 'N'), ('parent', 'G')]:
        a = verification_decode(factors_raw[role], budget)
        if len(a) != 2 * WIDTH:
            raise ValueError('original A extent')
        for row in range(2):
            total = 0
            for k in range(WIDTH):
                prod = budget.multiply(a[row*WIDTH+k], sums[group][k], 'verification_products')
                total = budget.add(total, prod, 'verification_additions')
            z.append(total)
    return x, tuple(z)


def ff_update(a, x, b, y, divisor, budget):
    budget.hit('fraction_free_updates')
    left = budget.multiply(a, x, 'fraction_free_products')
    right = budget.multiply(b, y, 'fraction_free_products')
    budget.hit('fraction_free_subtractions')
    numerator = budget.check(left - right)
    budget.hit('fraction_free_divisions')
    quotient, remainder = divmod(numerator, divisor)
    if remainder:
        raise ArithmeticError('Bareiss nonexact division')
    return budget.check(quotient)


@dataclass(frozen=True)
class Basis:
    original_column: int
    pivot_row: int
    x: tuple
    z: tuple
    coefficients: tuple


def encoded_record(kind, j, indices, coefficients, x, z, pivot=None):
    # Bound the textual payload before allocating hexadecimal strings.
    digits = sum(max(1, (abs(v).bit_length() + 3) // 4) + 4
                 for part in (coefficients, x, z) for v in part)
    if digits + 32768 > 2097152:
        raise Unresolved('single_relation_record_2MiB')
    row, marker, group = column_location(j)
    return {'kind': kind, 'column': j, 'capture_ordinal': row, 'marker': marker,
            'group': group, 'pivot_row': pivot, 'indices': list(indices),
            'coefficients_hex': [signed_hex(v) for v in coefficients],
            'X_image_hex': [signed_hex(v) for v in x],
            'Z_image_hex': [signed_hex(v) for v in z]}


def diagnose(packed, factors_raw, store, budget, progress):
    if len(packed) != 72 * 7 * WIDTH * 4:
        raise ValueError('complete fixed72 scorer1 extent')
    arows = {k: primary_decode(factors_raw[k], budget)[0] for k in ('current', 'parent')}
    if any(len(v) != 2 * WIDTH for v in arows.values()):
        raise ValueError('two original A rows')
    originals = []
    canonical = []
    for j in range(COLS):
        vals, words = primary_decode(column_bytes(packed, j), budget)
        originals.append(vals)
        canonical.append(words)
    bases = []
    cache = {}
    targets = []
    rank_g = None
    for j in range(COLS):
        budget.check_time()
        progress.update({'active_column': j, 'completed_columns': j, 'basis_rank_so_far': len(bases), 'rank_G': rank_g})
        z0 = target(originals[j], arows, j, budget)
        targets.append(z0)
        store.target(j, z0)
        key = hashlib.sha256(canonical[j]).digest()
        prior = cache.get(key)
        if prior is not None:
            if canonical[prior] != canonical[j] or originals[prior] != originals[j]:
                raise ValueError('canonical column hash collision')
            indices = (prior, j)
            coefficients = (-1, 1)
            expected_x = (0,) * WIDTH
            budget.hit('duplicate_target_subtractions', 4)
            expected_z = tuple(budget.check(z0[k] - targets[prior][k]) for k in range(4))
            kind = 'numeric_duplicate_relation'
            pivot = None
        else:
            x, z = originals[j], z0
            coefficients = tuple([0] * len(bases) + [1])
            divisor = 1
            for k, basis in enumerate(bases):
                a = basis.x[basis.pivot_row]
                b = x[basis.pivot_row]
                if not a or not divisor:
                    raise ArithmeticError('zero pivot or divisor')
                x = tuple(ff_update(a, x[i], b, basis.x[i], divisor, budget) for i in range(WIDTH))
                z = tuple(ff_update(a, z[i], b, basis.z[i], divisor, budget) for i in range(4))
                coefficients = tuple(ff_update(a, coefficients[i], b,
                    basis.coefficients[i] if i < len(basis.coefficients) else 0,
                    divisor, budget) for i in range(len(coefficients)))
                divisor = a
            indices = tuple(b.original_column for b in bases) + (j,)
            expected_x, expected_z = x, z
            pivot = next((i for i, v in enumerate(x) if v), None)
            kind = 'new_independent_column' if pivot is not None else 'dependent_relation'
        # A separate original-byte reconstruction checks every committed basis
        # or dependency. Truncated/unchecked relations cannot certify anything.
        vx, vz = independent_image(packed, factors_raw, indices, coefficients, budget)
        if vx != expected_x or vz != expected_z:
            raise ArithmeticError('independent original-word relation mismatch')
        if pivot is not None:
            if not coefficients[-1]:
                raise ArithmeticError('new column has zero certificate coefficient')
            if any(expected_x[b.pivot_row] != 0 for b in bases):
                raise ArithmeticError('earlier pivot not eliminated')
            owned = sum(sys.getsizeof(v) for part in [expected_x, expected_z, coefficients] for v in part)
            owned += sum(sys.getsizeof(part) for part in [expected_x, expected_z, coefficients]) + 256
            if budget.basis_object_bytes + owned > 268435456:
                raise Unresolved('basis_object_bytes_256MiB')
            store.record(encoded_record(kind, j, indices, coefficients, vx, vz, pivot))
            bases.append(Basis(j, pivot, expected_x, expected_z, coefficients))
            budget.basis_object_bytes += owned
        else:
            record = encoded_record(kind, j, indices, coefficients, vx, vz)
            store.record(record)
            if any(vz):
                store.witness(record)
                progress.update({'active_column': j, 'completed_columns': j+1,
                                 'basis_rank_so_far': len(bases), 'rank_G': rank_g})
                return {'decision': 'INCOMPATIBLE_CERTIFIED', 'rank_G': rank_g,
                        'rank_joint': None, 'rank_joint_lower_bound': len(bases),
                        'rank_N': None, 'rank_N_computed': False,
                        'first_incompatible_column': j,
                        'completed_columns': j+1, 'all_504_columns_processed': j+1 == COLS}
        cache.setdefault(key, j)
        if j + 1 == GCOLS:
            rank_g = len(bases)
        progress.update({'completed_columns': j+1, 'basis_rank_so_far': len(bases), 'rank_G': rank_g})
    return {'decision': 'COMPATIBLE_CERTIFIED', 'rank_G': rank_g,
            'rank_joint': len(bases), 'rank_joint_lower_bound': len(bases),
            'rank_N': None, 'rank_N_computed': False,
            'completed_columns': COLS, 'all_504_columns_processed': True}
