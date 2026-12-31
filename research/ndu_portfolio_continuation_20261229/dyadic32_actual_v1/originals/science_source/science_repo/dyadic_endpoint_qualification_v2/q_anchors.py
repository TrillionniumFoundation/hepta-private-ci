"""Fixed hand anchors; no candidate rounding or wire helpers are called."""

from fractions import Fraction
from .q_semantics import flat


def all_errors_zero(result):
    return all(v.numerator == 0 for e in (result.base_errors, result.end_errors)
               for v in tuple(e.belief) + flat(e.kernel) + flat(e.critics))


def all_directions_zero(result):
    b = result.backend
    return all(v == 0 for v in b.belief_direction + flat(b.kernel_direction) + flat(b.critic_direction))


def positive_anchor(name, request, result, check):
    code = name[:3]
    old, new, b = result.base_grid, result.end_grid, result.backend
    if code == "P01":
        check(old.belief == new.belief == (2,), "anchor.P01.b")
        check(old.kernel == new.kernel == (((2,),),), "anchor.P01.K")
        check(old.critics == new.critics == (((-4,),),), "anchor.P01.C")
        check(all_errors_zero(result) and all_directions_zero(result), "anchor.P01.errors")
    elif code == "P02":
        check(old.belief == new.belief == (1, 1), "anchor.P02.b")
        check(old.kernel == new.kernel == (((2,), (0,)), ((0,), (2,))), "anchor.P02.K")
        for e in (result.base_errors, result.end_errors):
            check(tuple((x.numerator, x.denominator) for x in e.belief) == ((1, 4), (-1, 4)), "anchor.P02.b_errors")
            check((e.belief_l1.numerator, e.belief_l1.denominator) == (1, 2), "anchor.P02.l1")
            check(all((v.numerator, v.denominator) == (-1, 4) for v in flat(e.critics)), "anchor.P02.C_errors")
        check(all(v == -1 for g in (old, new) for v in flat(g.critics)), "anchor.P02.C")
        check(all_directions_zero(result), "anchor.P02.direction")
    elif code == "P03":
        check(old.belief == new.belief == (0, 2), "anchor.P03.b")
        for g, e in ((old, result.base_errors), (new, result.end_errors)):
            check(all(tuple(v for row in m for v in row) == (0, 0, 0, 2) for m in g.kernel), "anchor.P03.K")
            check(all(v == -2 for v in flat(g.critics)), "anchor.P03.C")
            check((e.belief_l1.numerator, e.belief_l1.denominator) == (1, 8), "anchor.P03.b_l1")
            check(all((v.numerator, v.denominator) == (1, 8) for v in e.kernel_row_l1), "anchor.P03.K_l1")
            check(e.dropped_belief == (0,) and e.dropped_kernel == ((0, 0, 1), (1, 0, 1)), "anchor.P03.support_loss")
        check(all_directions_zero(result), "anchor.P03.direction")
    elif code == "P04":
        check(old.belief == (4, 0) and new.belief == (0, 4) and b.belief_direction == (Fraction(-4), Fraction(4)),
              "anchor.P04.b")
        check(all(v == -16 for v in flat(old.critics)) and all(v == 0 for v in flat(new.critics)), "anchor.P04.C")
        check(all(v == 16 for v in flat(b.critic_direction)) and all_errors_zero(result), "anchor.P04.direction")
    elif code in ("P05", "P06"):
        q, r = (61, 0) if code == "P05" else (1, 60)
        check((request.q, request.r) == (q, r), "anchor." + code + ".profile")
        check(flat(old.critics) == (-(4 << q),) and flat(new.critics) == (0,), "anchor." + code + ".counts")
        check(flat(b.critics) == (Fraction(-4),) and flat(b.critic_direction) == (Fraction(4 << r),),
              "anchor." + code + ".backend")
        check(b.feasible_radius == Fraction(1, 1 << r) and all_errors_zero(result), "anchor." + code + ".radius")
        if code == "P06":
            check((8 << 60) == (1 << 63), "anchor.P06.unreduced_numerator")
    elif code == "P07":
        denominator = 1 << 524287
        check(request.base.critics[0][0][0].numerator == -1 and
              request.base.critics[0][0][0].denominator == denominator and denominator.bit_length() == 524288,
              "anchor.P07.original_width")
        check(flat(old.critics) == flat(new.critics) == (0,), "anchor.P07.rounded_C")
        check(all((v.numerator, v.denominator) == (1, denominator)
                  for e in (result.base_errors, result.end_errors) for v in flat(e.critics)), "anchor.P07.signed_error")
        check(flat(b.critic_direction) == (Fraction(0),) and (request.q, request.r) == (32, 16), "anchor.P07.profile")
        check(result.source_identity.bytes < 524288 and result.evidence_identity.bytes < 524288, "anchor.P07.fixed_wire_cap")
    elif code == "P08":
        check(old.belief == (1, 2, 2, 3) and new.belief == (3, 2, 2, 1), "anchor.P08.b")
        check(b.belief_direction == (Fraction(2), Fraction(0), Fraction(0), Fraction(-2)), "anchor.P08.db")
        for x in range(4):
            check(tuple(v for row in old.kernel[x] for v in row) == (1,) * 8 + (0,) * 8, "anchor.P08.K0")
            check(tuple(v for row in new.kernel[x] for v in row) == (0,) * 8 + (1,) * 8, "anchor.P08.K1")
            check(tuple(v for row in b.kernel_direction[x] for v in row) == (-1,) * 8 + (1,) * 8, "anchor.P08.dK")
        for y in range(4):
            for i in range(4):
                for j in range(4):
                    check(old.critics[y][i][j] == -2 * (i + j + y + 1), "anchor.P08.C0")
                    check(new.critics[y][i][j] == -2 * (10 - i - j - y), "anchor.P08.C1")
                    check(b.critic_direction[y][i][j] == 4 * (i + j + y) - 18, "anchor.P08.dC")
        check(all(v.numerator == 0 for e in (result.base_errors, result.end_errors) for v in flat(e.critics)),
              "anchor.P08.C_errors")
    else:
        raise ValueError("UNKNOWN_FIXED_ANCHOR")


def candidate_work_and_refusals(cases, records, check):
    total_attempts = 0
    for case, record in zip(cases, records):
        name, request, overrides, expected = case
        work = record["work"]
        kinds = work["by_kind"]
        check(tuple(sorted(kinds)) == kinds and len({x[0] for x in kinds}) == len(kinds), "work.kinds")
        check(sum(x[1] for x in kinds) == work["attempts"] and sum(x[2] for x in kinds) == work["completed"], "work.sums")
        check(all(0 <= c <= a for _, a, c in kinds) and 0 <= work["completed"] <= work["attempts"], "work.partial")
        check(work["operation_limit"] == overrides.get("operation_limit", 65536) and
              1 <= work["attempts"] <= 65536 and work["elapsed_ns"] >= 0 and
              work["deadline_ns"] <= record["declared_deadline_ns"], "work.bounds")
        check(0 <= work["maximum_integer_bits_observed"] <= 8389696, "work.integer_bits")
        total_attempts += work["attempts"]
        if expected is None:
            check(record["kind"] == "RETURN" and not work["expired"] and
                  work["attempts"] == work["completed"], "work.positive_complete")
        else:
            check(record["kind"] == "EXPECTED_REFUSAL" and record["actual_code"] == expected, "refusal.code")
            check(work["expired"] is (expected == "DEADLINE"), "refusal.expiry")
            check(not {"hash_update", "hash_finalize", "text_encode", "integer_encode",
                       "backend_fraction_constructor", "finish"}.intersection(x[0] for x in kinds),
                  "refusal.before_wire_rounding_backend")
            if name.startswith("R13"):
                check(request.base.critics[0][0][0].denominator.bit_length() == 524289, "refusal.R13.original_width")
            if name.startswith("R14"):
                check(type(request.binding.upstream_error_wire) is bytes and
                      len(request.binding.upstream_error_wire) == 1048577, "refusal.R14.original_bytes")
            if name.startswith("R15"):
                check((work["attempts"], work["completed"], work["deadline_ns"]) == (1, 0, 0), "refusal.R15.work")
            if name.startswith("R16"):
                check((work["attempts"], work["completed"], work["operation_limit"]) == (2, 1, 1), "refusal.R16.work")
    return total_attempts
