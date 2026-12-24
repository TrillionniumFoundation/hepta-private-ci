"""Exact old-proof admission, same-root aggregation and new-block dual projection."""
from fractions import Fraction as F
from e96_arithmetic import need, record

NAMES = ("moment", "quality", "pixel_error")
ROOT_NAMES = ("root_net_CE", "mean_quality", "minus_mean_pixel_error")


def vector(value, length, ar):
    need(type(value) is list and len(value) == length, "complete_exact_vector")
    return tuple(ar.parse(v) for v in value)


def dot(left, right, ar):
    need(len(left) == len(right), "same_vector_length")
    total = F(0)
    for a, b in zip(left, right):
        total = ar.add(total, ar.mul(a, b))
    return total


def admit_old(seed, weak, cost, proposal, ar):
    need(type(seed) is int and seed in (7103, 8207, 9301)
         and all(type(v["seed"]) is int and v["seed"] == seed for v in (weak, cost, proposal))
         and weak["schema"] == "hepta.hard-mac.direction-certificate.v1"
         and proposal["schema"] == "hepta.root-law-bias.proposal.v1"
         and proposal["risk_parameter"] == 5 and proposal["rows"] == 512, "fixed_old_sources")
    need(weak["original_bias_hex"] == cost["original_bias_hex"] == proposal["original_bias_hex"]
         and type(weak["gradients"]) is list and len(weak["gradients"]) == 3,
         "same_original_bias_and_three_rows")
    rows = tuple(vector(row, 64, ar) for row in weak["gradients"])
    need(rows == tuple(vector(cost["gradients"][i], 64, ar) for i in range(3))
         == tuple(vector(proposal["gradients"][name], 64, ar) for name in ROOT_NAMES),
         "same_saved_three_reference_rows")
    c = vector(weak["cost_gradient"], 64, ar)
    need(c == vector(cost["cost_gradient"], 64, ar), "same_saved_cost_reference")
    rows += (tuple(ar.neg(v) for v in c),)
    lp = weak["LP"]
    need(lp["complete"] is True and lp["profile"] == "weak_quality_pixel_cost"
         and vector(lp["margins"], 3, ar) == (F(0),) * 3, "old_weak_zero_margin_problem")
    radius, direction, weights = ar.parse(lp["radius"]), vector(lp["primal"], 64, ar), vector(lp["dual"], 3, ar)
    need(radius == F(1, 16) and all(ar.absolute(v) <= radius for v in direction)
         and all(v >= 0 for v in weights), "old_primal_dual_domains")
    products = tuple(dot(row, direction, ar) for row in rows)
    need(all(v >= 0 for v in products[1:]), "old_weak_primal_feasible")
    combined, norm = [], F(0)
    for k in range(64):
        value = rows[0][k]
        for j in range(3):
            value = ar.add(value, ar.mul(weights[j], rows[j+1][k]))
        combined.append(value)
        norm = ar.add(norm, ar.absolute(value))
    upper = ar.mul(radius, norm)
    need(products[0] == upper == ar.parse(lp["certificate"]["optimal_value"])
         == ar.parse(lp["certificate"]["dual_upper"]), "old_exact_optimality_same_value")
    means = {n: ar.parse(proposal["mean_reference_moments"][n]) for n in NAMES}
    sums = {n: vector(proposal["moment_derivative_sums"][n], 64, ar) for n in NAMES}
    need(means["moment"] > 0 and means["quality"] >= 0 and means["pixel_error"] >= 0,
         "old_reference_moment_domain")
    return dict(seed=seed, rows=rows, weights=weights, radius=radius, value=upper,
                means=means, sums=sums, combined=tuple(combined))


class Aggregate:
    def __init__(self, ar):
        self.ar, self.rows, self.finished = ar, 0, False
        self.values = {n:F(0) for n in NAMES}
        self.derivatives = {n:[F(0)] * 96 for n in NAMES}

    def add(self, index, values, gradients):
        ar = self.ar
        need(not self.finished and type(index) is int and index == self.rows and index < 512
             and set(values) == set(gradients) == set(NAMES), "complete_E96_reference_row")
        need(values["moment"] > 0 and values["quality"] >= 0 and values["pixel_error"] >= 0,
             "reference_moment_domain")
        for name in NAMES:
            need(type(gradients[name]) is list and len(gradients[name]) == 96, "all_96_returned_derivatives")
            self.values[name] = ar.add(self.values[name], ar.floating(values[name]))
            for k, value in enumerate(gradients[name]):
                self.derivatives[name][k] = ar.add(self.derivatives[name][k], ar.floating(value))
        self.rows += 1

    def finish(self, old, new_cost, cost_proof):
        ar = self.ar
        need(not self.finished and self.rows == 512 and self.values["moment"] > 0
             and type(new_cost) is tuple and len(new_cost) == 32, "complete_E96_aggregation")
        need(cost_proof["schema"] == "hepta.e96.anchored-cost-extension.v1"
             and cost_proof["seed"] == old["seed"] and cost_proof["completed"] is True
             and cost_proof["old_slice_exact"] is True and cost_proof["rows"] == 512
             and cost_proof["prefixes"] == 5120
             and vector(cost_proof["new_cost_gradient"], 32, ar) == new_cost
             and vector(cost_proof["old_cost_gradient"], 64, ar)
                 == tuple(ar.neg(v) for v in old["rows"][3]), "same_completed_cost_extension")
        means = {n: ar.div(self.values[n], F(512)) for n in NAMES}
        need(means == old["means"]
             and all(tuple(self.derivatives[n][:64]) == old["sums"][n] for n in NAMES),
             "same_original_moments_and_derivative_sums")
        denominator = ar.mul(F(5), self.values["moment"])
        full = (
            tuple(ar.neg(ar.div(v, denominator)) for v in self.derivatives["moment"]),
            tuple(ar.div(v, F(512)) for v in self.derivatives["quality"]),
            tuple(ar.neg(ar.div(v, F(512))) for v in self.derivatives["pixel_error"]))
        need(all(v[:64] == old["rows"][i] for i, v in enumerate(full)), "exact_original_64_reference_slices")
        new = tuple(v[64:] for v in full) + (tuple(ar.neg(v) for v in new_cost),)
        combined, residuals, norm = [], [], F(0)
        for k in range(32):
            value = new[0][k]
            charges = [ar.mul(old["weights"][j], new[j+1][k]) for j in range(3)]
            for charge in charges:
                value = ar.add(value, charge)
            check = ar.sub(value, new[0][k])
            for charge in charges:
                check = ar.sub(check, charge)
            need(check == 0, "exact_new_dual_projection_identity")
            residuals.append(check)
            combined.append(value)
            norm = ar.add(norm, ar.absolute(value))
        self.finished = True
        return dict(schema="hepta.e96.new-block-reference-projection.v1", seed=old["seed"], complete=True,
            coordinate_order=["theta.image_refiner__2__bias[64]", "theta.image_refiner__0__bias[32]"],
            baseline="original_STEP600", rows=512, old_64_exact=True, old_MAC_slice_exact=True,
            means={n:record(v) for n,v in means.items()},
            old_rows=[[record(v) for v in row] for row in old["rows"]],
            new_rows=[[record(v) for v in row] for row in new],
            old_dual=[record(v) for v in old["weights"]], old_value=record(old["value"]),
            new_dual_projection=[record(v) for v in combined], new_projection_L1=record(norm),
            projection_identity_residuals=[record(v) for v in residuals],
            dual_upper_formula="V_old + rho * new_projection_L1; rho not selected here",
            saved_dual_annihilates_new_block=norm == 0,
            all_old_optimal_duals_tested=False, positive_reference_gain_proved=False,
            new_LPs=0, formed_candidates=0, endpoint_gates_evaluated=False,
            real_holdout_qualified=False, production_adopted=False)
