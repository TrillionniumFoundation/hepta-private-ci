"""One post-hoc bound from fixed saved exact results; no solver or model."""
import time
CPU0, WALL0 = time.process_time(), time.monotonic()
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal, localcontext
import hashlib, json, math, os, re, sys

ROOT = Path(__file__).absolute().parent


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def rational(value):
    assert isinstance(value, str) and len(value) < 10000
    assert re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?', value)
    result = F(value)
    assert max(abs(result.numerator).bit_length(), result.denominator.bit_length()) <= 16384
    assert str(result) == value
    return result


def decimal(value):
    with localcontext() as ctx:
        ctx.prec = 36
        return str(Decimal(value.numerator) / Decimal(value.denominator))


def main():
    assert len(sys.argv) == 2
    raw = (ROOT / 'PROTOCOL_FROZEN.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == sys.argv[1]
    protocol = json.loads(raw)
    assert protocol['status'] == 'FROZEN_READ_ONLY_SAVED_RESULT_BOUND'
    assert pin(Path(__file__).read_bytes()) == protocol['source']
    output = ROOT / 'completed'
    output.mkdir()
    (output / 'ONCE.json').write_text(json.dumps(dict(event=protocol['event'],
        protocol_sha256=sys.argv[1], started_wall=WALL0)) + '\n')
    saved, actual_reads = {}, 0
    for role, ref in protocol['inputs'].items():
        data = Path(ref['path']).read_bytes()
        assert pin(data) == {k: ref[k] for k in ('bytes', 'sha256')}
        actual_reads += len(data)
        assert actual_reads <= 400000
        saved[role] = json.loads(data)
    exact, storage, top = (saved[k] for k in ('exact', 'storage', 'top'))
    assert top['complete'] and top['failure'] is None and top['actual_teacher_realized']
    assert top['phases']['actual']['candidate_sha256'] == protocol['candidate_sha256']
    assert top['phases']['actual']['accepted'] and top['phases']['actual']['teacher_PMF_reused']
    assert storage['geometry']['candidate_sha256'] == protocol['candidate_sha256']
    assert storage['geometry']['parent_sha256'] == protocol['parent_sha256']
    assert exact['exact_linear_solve_calls'] == 1 and exact['fallback_candidates'] == 0
    assert exact['exact_rows']['rows'] == 1977 and exact['exact_rows']['all_guarded_rows_pass']
    assert exact['exact_original_sphere_pass'] and storage['original_sphere_pass']
    assert storage['protected147_exact'] and storage['original_rows']['all_original_rows_pass']
    assert len(exact['active_row_indices']) == len(exact['exact_multipliers']) == 23
    multipliers = [rational(x) for x in exact['exact_multipliers']]
    assert all(x >= 0 for x in multipliers)
    guard = rational(exact['rounding']['uniform_generation_guard'])
    assert guard > 0
    p_star = rational(exact['exact_squared_edit_norm']) / 2
    p_stored = rational(storage['geometry']['actual_squared_edit_norm']) / 2
    lambda_sum = sum(multipliers, F(0))
    dual_original = p_star - guard * lambda_sum
    gap_bound = p_stored - dual_original
    assert gap_bound >= 0 and p_star >= 0 and p_stored >= 0
    # Exact decimal ceiling for a readable distance bound, not a rounded sqrt claim.
    scale = 10**12
    squared = 2 * gap_bound * scale * scale
    distance_units = math.isqrt(squared.numerator // squared.denominator)
    if distance_units * distance_units * squared.denominator < squared.numerator:
        distance_units += 1
    distance_bound = F(distance_units, scale)
    assert distance_bound * distance_bound >= 2 * gap_bound
    terms = dict(uniform_guard=guard, nonnegative_multiplier_sum=lambda_sum,
        guarded_unique_minimum_objective=p_star, stored_feasible_objective=p_stored,
        original_dual_lower_bound=dual_original, original_objective_gap_upper_bound=gap_bound,
        original_optimizer_distance_squared_upper_bound=2*gap_bound,
        original_optimizer_distance_upper_bound=distance_bound)
    result = dict(schema='hepta.b49.saved-optimality-bound.v1', complete=True,
        event=protocol['event'], protocol_sha256=sys.argv[1], inputs=protocol['inputs'],
        exact={k: str(v) for k,v in terms.items()},
        approximate_decimal={k: decimal(v) for k,v in terms.items()},
        multiplier_nonnegative_count=sum(v >= 0 for v in multipliers),
        multiplier_strict_positive_count=sum(v > 0 for v in multipliers),
        guarded_unique_optimum=True, original_stored_gap_valid=True,
        original_optimizer_means='unique continuous min-squared-edit point in original rows plus original ball',
        evidence_scope='saved exact construction, rows, storage and actual-result identity; not a fresh matrix audit',
        post_hoc_saved_result_analysis=True, new_linear_solve=0, new_QP=0,
        new_gradient=0, new_model=0, new_DP_PMF=0, global_NDU_optimum_claimed=False,
        F64_discrete_optimum_claimed=False, read_bytes=actual_reads,
        CPU_before_result=time.process_time()-CPU0, wall_before_result=time.monotonic()-WALL0)
    data = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
    assert len(data) <= 131072
    with (output/'RESULT.json').open('xb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    print(json.dumps(dict(complete=True, result=pin(data),
        approximate_decimal=result['approximate_decimal'],
        CPU_after_fsync=time.process_time()-CPU0, wall_after_fsync=time.monotonic()-WALL0)))


if __name__ == '__main__':
    main()
