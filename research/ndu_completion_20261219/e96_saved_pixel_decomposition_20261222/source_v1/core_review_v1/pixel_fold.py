"""All non-dyadic components are rounded only after a complete input, then aggregated."""
from pixel_exact import GRID, need, record

COMPONENTS = ("image_linear", "image_square", "score_residual", "reference_prediction",
              "image_linear_minus_reference", "actual_minus_reference", "actual_delta",
              "I_linear", "I_square", "TI_linear", "TI_square")


def interval_record(pair):
    lo, hi = pair
    need(type(lo) is type(hi) is int and lo <= hi, "ordered_grid_interval")
    return dict(lo_numerator_hex=hex(lo), hi_numerator_hex=hex(hi), denominator_power=GRID)


def ceil_ratio(numerator, denominator, work):
    return -work.op("floor", -numerator, denominator)


class Fold:
    def __init__(self, work):
        self.work, self.rows, self.ids = work, [], []
        self.sums = {name: [0, 0] for name in COMPONENTS}
        self.exact_sums = {name: work.frac(0) for name in ("before", "after", "actual_delta", "reference_prediction")}
        self.exact_rows = []
        self.finished = False

    def add(self, index, identifier, exact, evidence):
        need(not self.finished and index == len(self.rows) < 512 and type(identifier) is int
             and identifier not in self.ids, "complete_fixed_ID_row_order")
        need(exact["image_square"] >= 0 and exact["I_square"] >= 0 and exact["TI_square"] >= 0,
             "positive_output_square_not_parameter_curvature")
        intervals = {}
        for name in COMPONENTS:
            pair = self.work.grid(exact[name])
            intervals[name] = pair
            self.sums[name][0] = self.work.add(self.sums[name][0], pair[0])
            self.sums[name][1] = self.work.add(self.sums[name][1], pair[1])
        for name in self.exact_sums:
            self.exact_sums[name] = self.work.fop("add", self.exact_sums[name], exact[name])
        self.ids.append(identifier)
        self.exact_rows.append((exact["actual_delta"], exact["reference_prediction"]))
        self.rows.append(intervals)
        return dict(input_index=index, identifier=identifier, evidence=evidence,
            exact={k: record(v) for k, v in exact.items()},
            outward_160={k: interval_record(v) for k, v in intervals.items()},
            parameter_curvature=None, AD_error=None, unknown_bridge_constants_not_zero=True)

    def finish(self, summary, slot):
        need(not self.finished and len(self.rows) == len(set(self.ids)) == 512,
             "all_512_input_components_before_aggregation")
        self.finished = True
        divisor = self.work.frac(512)
        means_exact = {k: self.work.fop("div", v, divisor) for k, v in self.exact_sums.items()}
        for role, key in (("mean_before", "before"), ("mean_after", "after"), ("mean_delta", "actual_delta")):
            expected = self.work.parse(summary[role]["pixel_error"])
            need(expected == means_exact[key], "same_original_512_saved_pixel_mean:" + role)
        need(summary["input_ids"] == self.ids and summary["rows"] == 512, "same_original_summary_contexts")
        means = {k: (self.work.op("floor", v[0], 512), ceil_ratio(v[1], 512, self.work))
                 for k, v in self.sums.items()}
        vertices, exact_vertices = [], []
        weight_mean, weight_row = self.work.frac(511, 512), self.work.frac(1, 512)
        for index, row in enumerate(self.rows):
            result = {}
            for name in COMPONENTS:
                lo = self.work.add(self.work.mul(511, self.sums[name][0]),
                                   self.work.mul(512, row[name][0]))
                hi = self.work.add(self.work.mul(511, self.sums[name][1]),
                                   self.work.mul(512, row[name][1]))
                pair = (self.work.op("floor", lo, 512 * 512),
                        ceil_ratio(hi, 512 * 512, self.work))
                result[name] = interval_record(pair)
            values = []
            for at, name in enumerate(("actual_delta", "reference_prediction")):
                value = self.work.fop("add", self.work.fop("mul", weight_mean, means_exact[name]),
                                     self.work.fop("mul", weight_row, self.exact_rows[index][at]))
                values.append(value)
            old = slot["hard_bounds"][512 + index]
            lower, upper = self.work.parse(old["lo"]), self.work.parse(old["hi"])
            need(lower <= values[1] <= upper, "same_reference_pixel_vertex_inside_original_actual_word_bound")
            vertices.append(dict(input_index=index, identifier=self.ids[index], components=result,
                exact_actual_pixel=record(values[0]), exact_reference_prediction=record(values[1]),
                original_word_pixel_bound=old, original_word_bound_contains_exact_dot=True))
            exact_vertices.append(values[0])
        actual = [v["components"]["actual_delta"] for v in vertices]
        hi_values = [int(v["hi_numerator_hex"], 16) for v in actual]
        lo_values = [int(v["lo_numerator_hex"], 16) for v in actual]
        max_hi, max_lo = max(hi_values), max(lo_values)
        exact_support = max(exact_vertices)
        scaled_support = self.work.fop("mul", exact_support, self.work.frac(1 << GRID))
        need(max_lo <= scaled_support <= max_hi, "outward_support_contains_exact_dyadic_support")
        support = dict(exact=record(exact_support),
                       exact_attaining_indices=[i for i, v in enumerate(exact_vertices) if v == exact_support],
                       exact_nonincrease=exact_support <= 0,
                       lower_numerator_hex=hex(max_lo), upper_numerator_hex=hex(max_hi),
                       denominator_power=GRID,
                       upper_attaining_indices=[i for i, v in enumerate(hi_values) if v == max_hi],
                       lower_attaining_indices=[i for i, v in enumerate(lo_values) if v == max_lo],
                       classification="proved_nonincrease" if max_hi <= 0 else
                                      "proved_violation" if max_lo > 0 else "interval_unresolved")
        return dict(rows=512, ids=self.ids, epsilon=[1, 512], eta=5,
            exact_dyadic_means={k: record(v) for k, v in means_exact.items()},
            mean_components={k: interval_record(v) for k, v in means.items()},
            same_weight_vertices=vertices, actual_pixel_support=support,
            every_row_identity_exact=True, image_square_nonnegative=True,
            scope="Fixed completed selected endpoints only. Maxima of different components are not subtracted. "
                  "Output-space quadratic terms are not parameter-space Hessians.",
            parameter_curvature=None, AD_error=None, new_policy_acceptance=None,
            all_four_actual_robust_gates_recomputed=False)
