"""Exact saved-F32 protection dot decomposition; no model or candidate fitting."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import time

import numpy as np

SCALE_BITS = 149
DOT_BITS = 298
DENOMINATOR = 1 << DOT_BITS
ARMS = ("direct_nll", "design951")
EXPECTED_PUBLIC_MANIFEST = "60c5009aa25808d7c8de3ef6c35dbadd635d5a81e967b8afb693613715e972d5"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode_word(word):
    """Return the exact integer x * 2**149 for one finite IEEE binary32."""
    if not isinstance(word, int) or not 0 <= word < 1 << 32:
        raise ValueError("one unsigned 32-bit word required")
    exponent, fraction = (word >> 23) & 255, word & ((1 << 23)-1)
    if exponent == 255:
        raise ValueError("NaN and infinity are not admitted")
    magnitude = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent-1)
    return -magnitude if word >> 31 else magnitude


def decode_array(array, shape):
    if array.shape != shape or array.dtype.kind != "f" or array.dtype.itemsize != 4:
        raise ValueError("exact specified binary32 shape required")
    contiguous = np.ascontiguousarray(array)
    words = contiguous.view(np.dtype(contiguous.dtype.str.replace("f", "u")))
    rows = [[decode_word(int(word)) for word in row] for row in words]
    counts = {"positive_zero": 0, "negative_zero": 0, "subnormal": 0, "normal": 0}
    for value in words.flat:
        word = int(value)
        exponent, fraction = (word >> 23) & 255, word & ((1 << 23)-1)
        if exponent:
            counts["normal"] += 1
        elif fraction:
            counts["subnormal"] += 1
        else:
            counts["negative_zero" if word >> 31 else "positive_zero"] += 1
    return rows, {"shape": list(shape), "dtype": array.dtype.str,
        "raw_c_order_sha256": hashlib.sha256(contiguous.tobytes()).hexdigest(),
        "encoding_counts": counts}


def exact_decimal(value):
    """Finite decimal for dyadic values and the fixed decimal gate; no rounding."""
    numerator, rest = value.numerator, value.denominator
    powers = []
    for prime in (2, 5):
        count = 0
        while rest % prime == 0:
            rest //= prime
            count += 1
        powers.append(count)
    if rest != 1:
        raise ValueError("fraction has no finite decimal representation")
    digits = max(powers)
    scaled = numerator * 2**(digits-powers[0]) * 5**(digits-powers[1])
    sign, absolute, scale = "-" if scaled < 0 else "", abs(scaled), 10**digits
    if not digits:
        return sign+str(absolute)
    tail = str(absolute % scale).zfill(digits).rstrip("0")
    return sign+str(absolute//scale)+(('.'+tail) if tail else '')


def fraction_record(numerator, denominator=DENOMINATOR):
    value = Fraction(numerator, denominator)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "decimal_exact": exact_decimal(value)}


def self_check():
    words = (0, 0x80000000, 1, 0x80000001, 0x007fffff, 0x00800000,
        0x80800000, 0x3f800000, 0xbf800000, 0x3fc00000, 0x3eaaaaab,
        0xbeaaaaab, 0x7f7fffff, 0xff7fffff)
    for word in words:
        reference = Fraction.from_float(struct.unpack('<f', struct.pack('<I', word))[0])
        assert Fraction(decode_word(word), 1 << SCALE_BITS) == reference
    for word in (0x7f800000, 0xff800000, 0x7fc00001):
        try:
            decode_word(word)
        except ValueError:
            continue
        raise AssertionError("nonfinite decoder check failed")
    assert exact_decimal(Fraction(-5, 4)) == '-1.25'
    assert exact_decimal(Fraction(1, 100000)) == '0.00001'
    assert exact_decimal(Fraction(0)) == '0'
    h, w = (0x3f800000, 0xbf800000, 1), (0x3fc00000, 0x3fc00000, 0x80000001)
    dot = sum(decode_word(x)*decode_word(y) for x, y in zip(h, w))
    assert dot == -1
    return {"finite_decode_cases": len(words), "nonfinite_rejections": 3,
        "negative_zero_preserved_in_metadata_and_zero_in_rational_value": True,
        "signed_decimal_checks": 3, "exact_product_sum_checks": 1, "passed": True}


def same_array(left, right):
    return left.shape == right.shape and left.dtype == right.dtype and left.tobytes() == right.tobytes()


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def analyze_arm(arm, arrays, h, parent, parent_logits, parent_dots, writable, record):
    if not same_array(arrays['parent_rows'], parent) or not same_array(arrays['writable'], writable):
        raise ValueError("arm parent rows or writable IDs differ")
    if not same_array(arrays['installed_rows'], arrays['observed_rows_before_restore']):
        raise ValueError("installed rows and observed readback differ")
    if record['feature_identity']['protection'] is not True:
        raise ValueError("execution record does not assert unchanged protection features")
    if record['encoding']['protection']['exact_reconstruction'] is not True:
        raise ValueError("full-vocabulary reconstruction flag differs")
    rows, rows_metadata = decode_array(arrays['observed_rows_before_restore'], (28, 128))
    logits, logits_metadata = decode_array(arrays['protection_writable_logits'], (16, 28))
    cells = []
    decimal_gate, binary_gate = Fraction(1, 100000), Fraction.from_float(1e-5)
    for i in range(16):
        for j in range(28):
            dot_parent = parent_dots[i][j]
            dot_new = sum(x*y for x, y in zip(h[i], rows[j]))
            observed_parent = parent_logits[i][j] << SCALE_BITS
            observed_new = logits[i][j] << SCALE_BITS
            affine = dot_new-dot_parent
            old_error, new_error = observed_parent-dot_parent, observed_new-dot_new
            error_difference, actual = new_error-old_error, observed_new-observed_parent
            assert actual == affine+error_difference
            magnitude = Fraction(abs(actual), DENOMINATOR)
            affine_magnitude = Fraction(abs(affine), DENOMINATOR)
            numbers = dict(exact_dot_parent=dot_parent, exact_dot_new=dot_new,
                observed_parent=observed_parent, observed_new=observed_new,
                actual_drift=actual, exact_affine_drift=affine,
                parent_evaluation_residual=old_error, new_evaluation_residual=new_error,
                difference_of_evaluation_residuals=error_difference)
            cells.append(dict(row_zero_based=i, writable_column_zero_based=j,
                original_token_id=int(writable[j]), numerators={k:str(v) for k,v in numbers.items()},
                decomposition_identity_verified=True,
                actual_exceeds_decimal_gate=magnitude>decimal_gate,
                actual_exceeds_binary64_gate=magnitude>binary_gate,
                affine_exceeds_decimal_gate=affine_magnitude>decimal_gate,
                affine_exceeds_binary64_gate=affine_magnitude>binary_gate))
    def detail(cell):
        return {**{k:v for k,v in cell.items() if k!='numerators'},
            'exact_values':{k:fraction_record(int(v)) for k,v in cell['numerators'].items()}}
    maxima = {}
    for key in ('actual_drift', 'exact_affine_drift', 'difference_of_evaluation_residuals',
                'parent_evaluation_residual', 'new_evaluation_residual'):
        magnitude = max(abs(int(c['numerators'][key])) for c in cells)
        selected = [c for c in cells if abs(int(c['numerators'][key]))==magnitude]
        maxima[key] = dict(max_absolute=fraction_record(magnitude),
            locations=[{k:c[k] for k in ('row_zero_based','writable_column_zero_based','original_token_id')}
                       for c in selected], first_cell=detail(selected[0]))
    max_actual = Fraction(max(abs(int(c['numerators']['actual_drift'])) for c in cells), DENOMINATOR)
    assert max_actual == Fraction.from_float(record['metrics']['protection']['max_logit_drift'])
    counts = {key:sum(c[key] for c in cells) for key in
        ('actual_exceeds_decimal_gate','actual_exceeds_binary64_gate',
         'affine_exceeds_decimal_gate','affine_exceeds_binary64_gate')}
    return dict(id=arm, cell_count=len(cells), exact_dot_terms_per_cell=128,
        all_decomposition_identities_verified=True, gate_exceedance_counts=counts,
        exact_max_observed_matches_public_metric=True,
        max_observed_minus_decimal_gate=fraction_record(max_actual.numerator*decimal_gate.denominator
            -decimal_gate.numerator*max_actual.denominator,
            max_actual.denominator*decimal_gate.denominator),
        max_observed_minus_binary64_gate=fraction_record(max_actual.numerator*binary_gate.denominator
            -binary_gate.numerator*max_actual.denominator,
            max_actual.denominator*binary_gate.denominator),
        maxima=maxima, failing_cells=[detail(c) for c in cells if c['actual_exceeds_decimal_gate']
            or c['actual_exceeds_binary64_gate']], observed_rows=rows_metadata,
        observed_protection_logits=logits_metadata,
        installed_and_observed_rows_byte_identical=True, parent_rows_and_writable_byte_identical=True,
        execution_record_feature_identity_protection=True,
        feature_identity_independently_recomputed=False,
        feature_identity_scope='Depends on the sealed execution record; candidate hidden arrays are not saved here.',
        execution_record_protection_gate=record['gates']['protection'],
        execution_record_scientific_success=record['scientific_success'],
        parent_restored_reported=record['parent_restored'],
        posthoc_saved_arrays_only=True, uniform_error_bound_for_other_candidates=False), cells


def run(args):
    args.output.mkdir(parents=True, exist_ok=False)
    start, cpu = time.monotonic(), time.process_time()
    source = Path(__file__).resolve()
    paths = {'source': source, 'public_manifest': args.public/'PUBLIC_ARTIFACTS.json',
             'public_results': args.public/'PUBLIC_RESULTS.json',
             'parent': args.public/'PARENT_STATISTICS.npz'}
    paths.update({arm: args.public/arm/'ACTUAL_EVIDENCE.npz' for arm in ARMS})
    before = {k:{'sha256':digest(p),'bytes':p.stat().st_size} for k,p in paths.items()}
    assert before['public_manifest']['sha256'] == EXPECTED_PUBLIC_MANIFEST
    manifest = json.loads(paths['public_manifest'].read_text())
    for key in ('public_results','parent',*ARMS):
        relative = str(paths[key].relative_to(args.public))
        assert before[key] == manifest['files'][relative]
    public = json.loads(paths['public_results'].read_text())
    assert [a['id'] for a in public['arms']] == list(ARMS)
    assert public['complete'] is True and public['final_parent_restored'] is True
    records = {a['id']:a for a in public['arms']}
    checks = self_check()
    with np.load(paths['parent'], allow_pickle=False) as archive:
        parent_arrays = {k:archive[k].copy() for k in
            ('protection_hidden','parent_rows','protection_selected_logits','writable')}
    writable = parent_arrays['writable']
    assert writable.shape == (28,) and writable.dtype.kind in 'iu'
    assert len(set(map(int,writable))) == 28 and all(0<=int(x)<50304 for x in writable)
    h, h_metadata = decode_array(parent_arrays['protection_hidden'], (16,128))
    parent_rows, rows_metadata = decode_array(parent_arrays['parent_rows'], (28,128))
    parent_logits, logits_metadata = decode_array(parent_arrays['protection_selected_logits'], (16,28))
    parent_dots = [[sum(x*y for x,y in zip(row,weight)) for weight in parent_rows] for row in h]
    summaries, decompositions = [], {}
    for arm in ARMS:
        with np.load(paths[arm], allow_pickle=False) as archive:
            arrays = {k:archive[k].copy() for k in ('parent_rows','writable','installed_rows',
                'observed_rows_before_restore','protection_writable_logits')}
        summary, cells = analyze_arm(arm, arrays, h, parent_arrays['parent_rows'], parent_logits,
                                    parent_dots, writable, records[arm])
        summaries.append(summary)
        decompositions[arm] = cells
    write_new(args.output/'CELL_DECOMPOSITIONS.json', dict(
        schema='pft.f32-protection.exact-dot-cells.v1', denominator_power_of_two=DOT_BITS,
        denominator=str(DENOMINATOR), integer_numerators_stored_as_decimal_strings=True,
        arms=decompositions))
    unchanged = all(digest(paths[k])==v['sha256'] for k,v in before.items())
    assert unchanged
    result = dict(schema='pft.f32-protection.exact-dot-diagnostic.v1', completed=True,
        exact_integer_decompositions=True, input_and_source_identities=before,
        source_inputs_unchanged=unchanged, binary32_scale_power=149, dot_denominator_power=298,
        decoder_self_check=checks, parent_hidden=h_metadata, parent_rows=rows_metadata,
        parent_selected_logits=logits_metadata, arms=summaries,
        thresholds={'decimal_1e_minus5':fraction_record(1,100000),
            'binary64_1e_minus5':fraction_record(*float(1e-5).as_integer_ratio())},
        exact_dot_vectors_computed=448*(1+len(ARMS)),
        exact_integer_products_computed=448*(1+len(ARMS))*128,
        decomposition_count=448*len(ARMS), new_candidates=0, model_calls=0, candidate_fits=0,
        next64_npz_keys_accessed=[], next64_metrics_used=False,
        public_report_scientific_success_unchanged=public['scientific_success'],
        no_inference_of_specific_blas_accumulation_order=True,
        uniform_evaluation_error_bound_proved=False,
        cells_sha256=digest(args.output/'CELL_DECOMPOSITIONS.json'),
        wall_seconds=time.monotonic()-start, cpu_seconds=time.process_time()-cpu)
    write_new(args.output/'RESULTS.json', result)
    print(json.dumps({'completed':True,'decomposition_count':result['decomposition_count'],
        'arms':{a['id']:{'max_actual':a['maxima']['actual_drift']['max_absolute']['decimal_exact'],
                        'max_affine':a['maxima']['exact_affine_drift']['max_absolute']['decimal_exact'],
                        'exceeded':a['gate_exceedance_counts']} for a in summaries},
        'wall_seconds':result['wall_seconds']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--public', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args())
