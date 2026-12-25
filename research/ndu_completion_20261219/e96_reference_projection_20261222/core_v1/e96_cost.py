"""Exact hidden-block extension of the saved two-action anchored MAC reference."""
from fractions import Fraction as F
import math
from e96_arithmetic import need, record

ROWS, OLD, NEW, Q = 512, 64, 32, 1 << 52
ZERO, ONE = (0, 0), (1, 0)


def table_counts(values, width):
    need(type(values) is list and len(values) == width
         and all(type(v) is int and 0 <= v <= Q for v in values)
         and sum(values) == Q, "complete_integer_probability")
    return values


def fword(value, ar):
    need(type(value) is str and len(value) <= 32, "finite_canonical_word")
    parsed = float.fromhex(value)
    need(math.isfinite(parsed) and parsed.hex() == value, "finite_canonical_word")
    return ar.floating(parsed)


class CostExpansion:
    def __init__(self, seed, saved, weight, arithmetic):
        self.seed, self.saved, self.ar, self.rows = seed, saved, arithmetic, 0
        self.ids, self.anchors, self.finished = set(), 0, False
        self.start_operations = arithmetic.counts["dyadic_operations"]
        self.start_inputs = arithmetic.counts["dyadic_inputs"]
        self.old = [ZERO] * OLD
        self.cross = [[ZERO] * NEW for _ in range(OLD)]
        need(type(seed) is int and seed in (7103, 8207, 9301)
             and type(saved["seed"]) is int and saved["seed"] == seed
             and saved["complete"] is True and type(saved["rows"]) is int and saved["rows"] == ROWS
             and saved["schema"] == "hepta.hard-mac.saved-cost-vector.v1"
             and saved["cost_reference"] == "saved dyadic anchored two-action sigmoid reference",
             "saved_cost_scope")
        need(type(weight) is list and len(weight) == OLD
             and all(type(r) is list and len(r) == NEW for r in weight), "fixed_output_weight_shape")
        self.weight = [[arithmetic.floating(v) for v in r] for r in weight]
        roles = saved["model_roles"]
        alpha, scale = roles["alpha_image_hex"], roles["scale_image_hex"]
        need(type(alpha) is list and type(scale) is list and len(alpha) == len(scale) == OLD,
             "fixed_actor_image_coordinates")
        self.coefficient = []
        floor = arithmetic.floating(float(1e-3))
        for row, item in zip(alpha, scale):
            need(type(row) is list and len(row) == 3, "three_actor_columns")
            values = [fword(v, arithmetic) for v in row]
            divisor = fword(item, arithmetic)
            need(divisor >= floor, "fixed_scale_floor")
            self.coefficient.append(arithmetic.div(arithmetic.sub(values[1], values[0]), divisor))

    def add(self, row, hidden, anchors):
        ar = self.ar
        wanted = {"input_index", "identifier", "p0_counts", "actor0_counts",
                  "actor2_probability_hex", "image_i_hex"}
        need(not self.finished and type(row) is dict and set(row) == wanted and type(row["input_index"]) is int
             and row["input_index"] == self.rows and self.rows < ROWS
             and type(row["identifier"]) is int and row["identifier"] not in self.ids,
             "complete_saved_cost_row")
        need(type(hidden) is list and len(hidden) == 10
             and all(type(r) is list and len(r) == NEW for r in hidden)
             and type(anchors) is list and len(anchors) == 10, "complete_hidden_and_anchors")
        p0 = table_counts(row["p0_counts"], 10)
        for name in ("actor0_counts", "actor2_probability_hex", "image_i_hex"):
            need(type(row[name]) is list and len(row[name]) == 10, "ten_I_prefixes")
        for i in range(10):
            ar.checkpoint()
            first = table_counts(row["actor0_counts"][i], 3)
            raw, image, anchor = row["actor2_probability_hex"][i], row["image_i_hex"][i], anchors[i]
            need(type(raw) is list and len(raw) == 3 and type(image) is list and len(image) == OLD,
                 "complete_saved_probability_image")
            probability = [fword(v, ar) for v in raw]
            need(all(0 <= v <= 1 for v in probability) and probability[2] == 0,
                 "saved_two_action_domain")
            mass = F(0)
            for value in probability:
                mass = ar.add(mass, value)
            need(mass > 0 and ar.absolute(ar.sub(mass, F(1))) <= F(1, 5000000000000),
                 "positive_near_unit_saved_mass")
            normalized = ar.div(probability[1], mass)
            ar.bump("anchor_roundings_attempted")
            rounded = float(normalized)
            ar.bump("anchor_roundings_returned")
            need(type(anchor) is dict and set(anchor) == {"seed", "input_index", "identifier", "prefix",
                 "saved_probability_hex", "normalized_pi", "anchor_hex", "signed_anchor_error"}
                 and all(type(anchor[k]) is int for k in ("seed", "input_index", "identifier", "prefix"))
                 and anchor["seed"] == self.seed and anchor["input_index"] == self.rows
                 and anchor["identifier"] == row["identifier"] and anchor["prefix"] == i
                 and anchor["saved_probability_hex"] == raw and anchor["anchor_hex"] == rounded.hex()
                 and ar.parse(anchor["normalized_pi"]) == normalized, "original_saved_anchor_binding")
            pi = ar.floating(rounded)
            need(ar.sub(pi, normalized) == ar.parse(anchor["signed_anchor_error"]),
                 "same_anchor_rounding_error")
            ar.bump("count_products")
            upstream = ar.dyadic(p0[i] * first[2], 104)
            pi_d = ar.dfloating(rounded)
            common = ar.dmul(ar.dmul(upstream, pi_d), ar.dsub(ONE, pi_d))
            hfactor = []
            for value in hidden[i]:
                need(type(value) is float and math.isfinite(value) and -1 <= value <= 1,
                     "actual_hidden_tanh_range")
                h = ar.dfloating(value)
                hfactor.append(ar.dsub(ONE, ar.dmul(h, h)))
            for j, value in enumerate(image):
                y = ar.dword(value)
                need(0 <= y[0] <= 1 << y[1], "saved_pixel_range")
                term = ar.dmul(common, ar.dmul(y, ar.dsub(ONE, y)))
                self.old[j] = ar.dadd(self.old[j], term)
                for k, factor in enumerate(hfactor):
                    self.cross[j][k] = ar.dadd(self.cross[j][k], ar.dmul(term, factor))
            self.anchors += 1
        self.ids.add(row["identifier"])
        self.rows += 1

    def finish(self):
        ar = self.ar
        need(not self.finished and self.rows == ROWS and len(self.ids) == ROWS
             and self.anchors == 5120, "all_5120_E96_cost_contexts")
        scale = ar.fraction(F(3200, ROWS))
        old = [ar.mul(scale, ar.mul(a, ar.to_fraction(value)))
               for a, value in zip(self.coefficient, self.old)]
        need(type(self.saved["cost_gradient"]) is list and len(self.saved["cost_gradient"]) == OLD
             and old == [ar.parse(v) for v in self.saved["cost_gradient"]],
             "exact_original_64_cost_slice")
        new = []
        for k in range(NEW):
            total = F(0)
            for j in range(OLD):
                term = ar.mul(ar.mul(self.coefficient[j], self.weight[j][k]),
                              ar.to_fraction(self.cross[j][k]))
                total = ar.add(total, term)
            new.append(ar.mul(scale, total))
        need(ar.counts["dyadic_operations"] - self.start_operations == 5120 * 4419
             and ar.counts["dyadic_inputs"] - self.start_inputs == 5120 * 97,
             "complete_registered_cost_dyadics")
        self.finished = True
        matrix = [[dict(numerator_hex=hex(v[0]), denominator_power=v[1]) for v in row]
                  for row in self.cross]
        return tuple(new), dict(schema="hepta.e96.anchored-cost-extension.v1", seed=self.seed,
            rows=self.rows, prefixes=self.anchors, completed=True, old_slice_exact=True,
            old_cost_gradient=[record(v) for v in old], new_cost_gradient=[record(v) for v in new],
            cross_dyadic=matrix, coefficients=[record(v) for v in self.coefficient],
            output_weight=[[record(v) for v in row] for row in self.weight],
            hidden_anchor_scope="New original-model reference batch I hidden; not old row-wise hidden.",
            reference_scope="Exact derivative of explicitly extended saved anchored function.",
            physical_qplus_derivative_claimed=False, new_models_here=0, new_AD_here=0)
