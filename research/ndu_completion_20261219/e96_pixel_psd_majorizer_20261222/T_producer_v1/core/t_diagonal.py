"""Nonnegative diagonal PSD coefficients from fixed saved bytes; no model or AD."""
from pixel_exact import Work as OriginalWork, BITS, GRID, DEN, need, scale, common_exponent
from pixel_row import float_pairs

CAPS = dict(integer_operations=20000000, integer_checks=26000000,
            fraction_operations=10000, IEEE_words=200000)
COEFFICIENT_BITS = 2220
ORDER = ["theta.image_refiner__2__bias[64]", "theta.image_refiner__0__bias[32]"]


class Work(OriginalWork):
    def start(self, kind):
        self.attempted[kind] += 1
        if self.attempted[kind] > CAPS[kind]:
            self.fail("T_operation_cap:" + kind)
        if self.attempted[kind] & 4095 == 0:
            self.checkpoint()

    def report(self):
        result = super().report()
        result["caps"] = dict(CAPS)
        result["scope"] += " T producer and finite oracles share this declared profile."
        return result


def upper_integer(numerator, denominator, work, coefficient=False):
    need(type(numerator) is type(denominator) is int and numerator >= 0 and denominator > 0,
         "nonnegative_ratio_positive_denominator")
    answer = -work.op("floor", -numerator, denominator)
    product = work.mul(answer, denominator)
    need(numerator <= product < work.add(numerator, denominator), "exact_ceiling_witness")
    if coefficient:
        need(answer.bit_length() <= COEFFICIENT_BITS, "T_coefficient_output_bits")
    return answer


def upper_grid(numerator, denominator, work):
    return upper_integer(work.shift(numerator, GRID), denominator, work, True)


def weight_geometry(raw, work):
    need(type(raw) is bytes and len(raw) == 64 * 32 * 8, "complete_W_64_by_32_F64")
    pairs = float_pairs(raw, work)
    exponent = common_exponent(pairs)
    need(0 <= exponent <= 1074, "finite_W_common_exponent")
    unit = work.shift(1, exponent)
    absolute = []
    for value, power in pairs:
        magnitude = work.sub(0, value) if value < 0 else value
        absolute.append(scale((magnitude, power), exponent, work))
    row_sum, d, c = [], [], []
    eight_unit = work.mul(8, unit)
    for j in range(64):
        row = absolute[32*j:32*(j+1)]
        total = work.add(unit, work.total(row))
        factor = work.mul(5, total)
        row_sum.append(total)
        d.append(factor)
        factor = work.add(factor, eight_unit)
        c.append([work.mul(a, factor) for a in row])
    return dict(exponent=exponent, unit=unit, row_sum=row_sum, d=d, c=c)


def target_weights(pairs, work):
    need(type(pairs) is list and len(pairs) == 64, "sixty_four_original_f32_targets")
    exponent = common_exponent(pairs)
    need(0 <= exponent <= 149, "original_f32_target_grid")
    unit = work.shift(1, exponent)
    omega = []
    for pair in pairs:
        value = scale(pair, exponent, work)
        need(0 <= value <= unit, "target_in_unit_interval")
        omega.append(work.add(unit, work.mul(3, value)))
    total = work.total(omega)
    need(total > 0 and all(v > 0 for v in omega), "positive_target_weights")
    return dict(exponent=exponent, omega=omega, total=total)


def coefficients(geometry, target, mass, work):
    need(type(mass) is int and 0 <= work.integer(mass) <= DEN, "image_mass_numerator_in_0_DEN")
    need(len(geometry["d"]) == len(geometry["c"]) == len(target["omega"]) == 64
         and all(len(v) == 32 for v in geometry["c"]), "T_geometry_dimensions")
    denominator_d = work.mul(8, work.mul(DEN, work.mul(target["total"], geometry["unit"])))
    denominator_u = work.mul(denominator_d, geometry["unit"])
    result = []
    for omega, factor in zip(target["omega"], geometry["d"]):
        numerator = work.mul(mass, work.mul(omega, factor))
        result.append(upper_grid(numerator, denominator_d, work))
    for k in range(32):
        numerator = work.total(work.mul(target["omega"][j], geometry["c"][j][k]) for j in range(64))
        numerator = work.mul(mass, numerator)
        result.append(upper_grid(numerator, denominator_u, work))
    need(len(result) == 96 and all(type(v) is int and v >= 0 for v in result),
         "nonnegative_PSD_diagonal")
    return result


class VertexFold:
    def __init__(self, work):
        self.work, self.rows = work, []
        self.totals = [0] * 96

    def add(self, values):
        need(len(self.rows) < 512 and type(values) is list and len(values) == 96
             and all(type(v) is int and 0 <= v and v.bit_length() <= COEFFICIENT_BITS for v in values),
             "bounded_pointwise_T_diagonal")
        self.totals = [self.work.add(a, b) for a, b in zip(self.totals, values)]
        self.rows.append(tuple(values))

    def vertices(self):
        need(len(self.rows) == 512, "complete_fixed_512_T_rows")
        for index, row in enumerate(self.rows):
            self.work.checkpoint()
            values = []
            for total, value in zip(self.totals, row):
                numerator = self.work.add(self.work.mul(511, total), self.work.mul(512, value))
                values.append(upper_integer(numerator, 512 * 512, self.work, True))
            yield index, values

    def mean(self):
        need(len(self.rows) == 512, "complete_mean_T")
        return [upper_integer(v, 512, self.work, True) for v in self.totals]


def grid_record(values):
    need(len(values) == 96 and all(type(v) is int and 0 <= v
         and v.bit_length() <= COEFFICIENT_BITS for v in values), "bounded_T_grid_record")
    return dict(grid_bits=GRID, coordinate_order=ORDER, diagonal_upper_hex=[hex(v) for v in values])
