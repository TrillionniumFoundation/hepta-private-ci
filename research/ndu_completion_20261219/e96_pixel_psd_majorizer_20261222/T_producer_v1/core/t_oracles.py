"""Sixteen fixed paper oracles; aggregate work includes expected rejections."""
import struct
from pixel_exact import need, DEN, GRID
from t_diagonal import Work, CAPS, weight_geometry, target_weights, coefficients, upper_grid, VertexFold

PLAN = [
 ("zero_W", None), ("one_positive_W", None), ("one_negative_W", None),
 ("nonuniform_target", None), ("half_mass", None), ("zero_mass", None),
 ("ceiling_and_accepted_bits", None), ("constant_vertices", None),
 ("single_spike_vertices", None), ("extreme_finite_words", None),
 ("reject_NaN", "finite_saved_IEEE_word"),
 ("reject_W_extent", "complete_W_64_by_32_F64"),
 ("reject_target", "target_in_unit_interval"),
 ("reject_mass", "image_mass_numerator_in_0_DEN"),
 ("reject_511_rows", "complete_fixed_512_T_rows"),
 ("reject_16385_bits", "integer_bit_cap")]


class Account:
    def __init__(self, checkpoint):
        self.checkpoint, self.works = checkpoint, []
        self.attempted = dict.fromkeys(CAPS, 0)

    def new(self, name):
        account = self
        class RegisteredWork(Work):
            def start(self, kind):
                account.attempted[kind] += 1
                if account.attempted[kind] > CAPS[kind]:
                    self.attempted[kind] += 1
                    self.fail("aggregate_T_operation_cap:" + kind)
                super().start(kind)
        work = RegisteredWork(self.checkpoint)
        self.works.append((name, work))
        return work

    def report(self):
        reports = [dict(name=name, work=work.report()) for name, work in self.works]
        returned = {key: sum(row["work"]["returned"][key] for row in reports) for key in CAPS}
        attempted = {key: sum(row["work"]["attempted"][key] for row in reports) for key in CAPS}
        need(attempted == self.attempted, "all_T_work_instances_in_account")
        return dict(caps=CAPS, attempted=attempted, returned=returned, instances=reports)


def zeros():
    return [(0, 0)] * 64


def matrix(value=0):
    values = [0.0] * 2048
    values[1] = float(value)
    return struct.pack("<2048d", *values)


def base(work, weight=0, target=None, mass=DEN):
    g = weight_geometry(matrix(weight), work)
    t = target_weights(zeros() if target is None else target, work)
    return coefficients(g, t, mass, work)


def check_simple(actual, expected, work):
    need(len(actual) == len(expected) == 96, "oracle_96_coordinates")
    for value, pair in zip(actual, expected):
        exact = work.frac(*pair)
        low = work.mul(value, exact.denominator)
        scaled = work.shift(exact.numerator, GRID)
        need(scaled <= low < work.add(scaled, exact.denominator), "independent_fraction_ceiling_oracle")


def case(index, work):
    uniform = [(5, 512)] * 64 + [(0, 1)] * 32
    one = [(15, 512)] + [(5, 512)] * 63 + [(0, 1), (23, 256)] + [(0, 1)] * 30
    if index <= 2:
        check_simple(base(work, (0, 2, -2)[index]), uniform if index == 0 else one, work)
    elif index == 3:
        target = [(1, 0)] + zeros()[1:]
        expected = [(15, 134)] + [(5, 536)] * 63 + [(0, 1), (23, 67)] + [(0, 1)] * 30
        check_simple(base(work, 2, target), expected, work)
    elif index == 4:
        check_simple(base(work, mass=DEN // 2), [(5, 1024)] * 64 + [(0, 1)] * 32, work)
    elif index == 5:
        check_simple(base(work, 2, mass=0), [(0, 1)] * 96, work)
    elif index == 6:
        value = upper_grid(1, 3, work)
        need(work.mul(value, 3) == work.add(1 << GRID, 2), "one_third_upper_grid")
        need(work.integer(1 << 4095).bit_length() == 4096
             and work.integer(1 << 16383).bit_length() == 16384, "accepted_finite_bit_boundaries")
    elif index in (7, 8):
        fold = VertexFold(work)
        for i in range(512):
            fold.add([5 << 151] * 96 if index == 7 else [1 << GRID if i == 0 else 0] + [0] * 95)
        for i, values in fold.vertices():
            expected = [5 << 151] * 96 if index == 7 else [(1023 if i == 0 else 511) << 142] + [0] * 95
            need(values == expected, "independent_same_weight_vertex_oracle")
        expected = [5 << 151] * 96 if index == 7 else [1 << 151] + [0] * 95
        need(fold.mean() == expected, "independent_mean_oracle")
    elif index == 9:
        words = [0x7fefffffffffffff] * 2048
        words[0] = 1
        g = weight_geometry(struct.pack("<2048Q", *words), work)
        target = [work.word(1, 32, True)] + [work.word(0x3f800000, 32, True)] * 63
        t = target_weights(target, work)
        values = coefficients(g, t, DEN, work)
        maximum = work.frac(((1 << 53) - 1) << 971)
        total = work.fop("add", work.frac(253), work.frac(3, 1 << 149))
        S = work.fop("add", work.frac(1), work.fop("mul", work.frac(32), maximum))
        exact = work.fop("div", work.fop("mul", work.frac(5, 2), S), total)
        scaled, product = work.shift(exact.numerator, GRID), work.mul(values[1], exact.denominator)
        need(scaled <= product < work.add(scaled, exact.denominator)
             and g["exponent"] == 1074 and work.maximum_integer_bits < 4800
             and all(v >= 0 and v.bit_length() <= 2220 for v in values), "finite_extreme_T_oracle")
    elif index == 10:
        weight_geometry(struct.pack("<Q", 0x7ff8000000000000) + bytes(2047 * 8), work)
    elif index == 11:
        weight_geometry(bytes(2047 * 8), work)
    elif index == 12:
        target_weights([(2, 0)] + zeros()[1:], work)
    elif index == 13:
        base(work, mass=DEN + 1)
    elif index == 14:
        fold = VertexFold(work)
        for unused in range(511):
            fold.add([0] * 96)
        next(fold.vertices())
    elif index == 15:
        work.integer(1 << 16384)
    else:
        raise ValueError("fixed_sixteen_oracles_only")


def run(account, checkpoint, state):
    state.update(complete=False, expected_returns=10, expected_rejections=6,
        outcomes=[dict(name=name, expected=error, state="not_run") for name, error in PLAN])
    for index, (name, expected) in enumerate(PLAN):
        checkpoint()
        row, work = state["outcomes"][index], account.new("oracle:" + name)
        row["state"] = "started"
        try:
            case(index, work)
        except BaseException as error:
            row["observed_error"] = dict(type=type(error).__name__, message=str(error))
            if type(error) is not ValueError or str(error) != expected:
                row["state"] = "unexpected_failure"
                raise
            row["state"] = "expected_rejection"
        else:
            need(expected is None, "oracle_expected_rejection_did_not_happen")
            row["state"] = "returned"
        finally:
            row["work"] = work.report()
        checkpoint()
        if index == 15:
            need(work.attempted["integer_checks"] == 1 and work.returned["integer_checks"] == 0
                 and work.maximum_integer_bits == 16385 and work.first_failure == "integer_bit_cap",
                 "rejected_integer_attempt_retained")
    need(sum(r["state"] == "returned" for r in state["outcomes"]) == 10
         and sum(r["state"] == "expected_rejection" for r in state["outcomes"]) == 6, "all_fixed_oracles")
    state["complete"] = True
    return state
