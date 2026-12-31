"""Fixed algebraic/sign anchors; no scalar exponential or extra oracle calls."""
from fractions import Fraction as F
from .q_io import require


def product(a, b):
    n = len(a)
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(n)) for j in range(n)) for i in range(n))


def anchors(positives, candidates, references) -> list:
    rows = []
    for fixture in positives:
        key = fixture.case_id
        c, r = candidates[key], references[key]
        q, d, h = fixture.generator, fixture.direction, fixture.horizon
        n = len(q)
        unit = tuple(tuple(F(i == j) for j in range(n)) for i in range(n))
        zero = tuple((F(0),) * n for _ in range(n))
        if key == "P01_h_zero":
            ok = (h == 0 and q != zero and d != zero and c.transition == r.transition_center == unit
                  and c.direction == r.direction_center == zero and c.poisson_mass_lower == 1
                  and c.poisson_first_moment_lower == c.row_total_variation_bound == c.direction_row_l1_bound == 0
                  and r.transition_norm_tail == r.direction_norm_tail == 0)
        elif key == "P02_q_zero_d_nonzero":
            exact = tuple(tuple(h * x for x in row) for row in d)
            ok = (q == zero and d != zero and c.transition == r.transition_center == unit
                  and r.direction_center == exact and c.direction != zero
                  and r.transition_norm_tail == r.direction_norm_tail == 0)
        elif key == "P03_j_zero":
            ok = (fixture.poisson_cutoff == 0 and c.transition == unit and c.direction == zero
                  and c.poisson_first_moment_lower == 0 and c.direction_row_l1_bound == F(1, 2)
                  and r.direction_intervals[0][1][0] > 0)
        elif key == "P04_l_zero_x_four":
            ok = (fixture.rate * h == 4 and fixture.taylor_odd_degree == 1
                  and c.transition == unit and c.direction == zero and c.exp_negative_bracket[0] == 0
                  and c.poisson_mass_lower == c.poisson_first_moment_lower == 0
                  and c.row_total_variation_bound == 1 and c.direction_row_l1_bound == 2
                  and r.direction_intervals[0][1][0] > 0)
        elif key == "P05_noncommuting_three":
            qd, dq = product(q, d), product(d, q)
            commutator = tuple(tuple(a - b for a, b in zip(x, y)) for x, y in zip(qd, dq))
            ok = commutator == ((F(0), F(1, 2), F(-1, 2)), (F(0),) * 3, (F(0),) * 3)
        elif key == "P06_full_four_j32_m31":
            q_formula = tuple(tuple(F(4, 3) * (F(1, 4) - unit[i][j]) for j in range(4)) for i in range(4))
            ok = (q == q_formula and all(d[i][j] == d[j][i] for i in range(4) for j in range(4))
                  and all(sum(row) == 0 for row in d) and product(q, d) == product(d, q)
                  and fixture.poisson_cutoff == 32 and fixture.taylor_odd_degree == 31 and r.z == 8
                  and r.direction_intervals[0][0][0] > 0 and r.direction_intervals[0][1][1] < 0)
        elif key == "P07_legal_negative_direction":
            ok = (all(d[i][j] == -q[i][j] / 2 for i in range(n) for j in range(n))
                  and r.direction_intervals[0][1][1] < 0)
        elif key == "P08_rare_rate_2m63":
            ok = (q == d and q[0][1] == F(1, 1 << 63) and q[0][1] > 0
                  and c.transition[0][1] > 0 and c.direction[0][1] > 0
                  and r.transition_intervals[0][1][0] > 0 and r.direction_intervals[0][1][0] > 0)
        elif key == "P09_one_state_d_zero":
            ok = (n == 1 and h == 1 and q == d == zero and c.transition == r.transition_center == unit
                  and c.direction == r.direction_center == zero
                  and r.transition_norm_tail == r.direction_norm_tail == 0)
        else:
            raise ValueError("UNREGISTERED_ANCHOR")
        require(ok is True, "HAND_ANCHOR:" + key)
        rows.append({"case_id": key, "anchor": fixture.anchor, "passed": True,
                     "additional_reference_calls": 0})
    return rows
