"""Reduction of already saved reverse derivatives, never a new differentiation pass."""
from diagnosis_math import need, f64s
from diagnosis_layouts import integers, slice_row


class Reference:
    def __init__(self, seed, values, proposal, certificate, ids, arithmetic, checkpoint):
        self.seed, self.values, self.a = seed, values, arithmetic
        self.proposal, self.certificate = proposal, certificate
        a = arithmetic
        need(integers(values["ids.npy"]) == ids and len(ids) == len(set(ids)) == 512,
             "complete_original_reference_ID_order")
        need(proposal["schema"] == "hepta.root-law-bias.proposal.v1"
             and proposal["seed"] == seed and proposal["rows"] == 512
             and proposal["risk_parameter"] == 5
             and certificate["schema"] == "hepta.hard-mac.direction-certificate.v1"
             and certificate["seed"] == seed, "original_reference_and_weak_certificate")
        self.original = tuple(a.word(x) for x in proposal["original_bias_hex"])
        need(len(self.original) == 64 and proposal["original_bias_hex"] ==
             certificate["original_bias_hex"], "same_original_64_bias_words")
        totals = [a.integer(0) for _ in range(3)]
        derivatives = [[a.integer(0) for _ in range(64)] for _ in range(3)]
        for i in range(512):
            checkpoint()
            moments = self.moments(i)
            need(moments[0] > 0 and 0 <= moments[1] <= 1 and 0 <= moments[2] <= 1,
                 "finite_original_reference_moments")
            grads = self.gradients(i)
            for j in range(3):
                totals[j] = a.add(totals[j], moments[j])
                for k in range(64):
                    derivatives[j][k] = a.add(derivatives[j][k], grads[j][k])
        self.moment_sum = totals[0]
        names = ("moment", "quality", "pixel_error")
        for j, name in enumerate(names):
            need(a.div(totals[j], a.integer(512)) ==
                 a.number(proposal["mean_reference_moments"][name]),
                 "saved_reference_moment_reduction")
            need(tuple(derivatives[j]) == a.vector(proposal["moment_derivative_sums"][name]),
                 "saved_reverse_derivative_reduction")
        self.grad = (
            tuple(a.div(a.neg(v), a.mul(a.integer(5), totals[0])) for v in derivatives[0]),
            tuple(a.div(v, a.integer(512)) for v in derivatives[1]),
            tuple(a.div(a.neg(v), a.integer(512)) for v in derivatives[2]))
        names = ("root_net_CE", "mean_quality", "minus_mean_pixel_error")
        need(all(self.grad[j] == a.vector(proposal["gradients"][name]) ==
                 a.vector(certificate["gradients"][j]) for j, name in enumerate(names)),
             "all_three_saved_reference_vectors_exact")
        self.cost = a.vector(certificate["cost_gradient"])
        point = a.vector(certificate["LP"]["primal"])
        self.weak_products = [a.dot(g, point) for g in self.grad + (self.cost,)]
        need(self.weak_products[2] == self.weak_products[3] == 0,
             "original_weak_pixel_and_cost_faces_are_exact_zero")

    def moments(self, index):
        return f64s(slice_row(self.values["moments.npy"], index, 3, 512), self.a)

    def gradients(self, index):
        v = f64s(slice_row(self.values["gradients.npy"], index, 192, 512), self.a)
        return [v[j * 64:(j + 1) * 64] for j in range(3)]

    def step(self, proposal, k):
        a = self.a
        need(proposal["schema"] == "hepta.root-law-bias.hard-mac-candidate.v1"
             and proposal["seed"] == self.seed and proposal["k"] == k
             and proposal["qualified"] is True and proposal["new_gradient_calls"] == 0
             and proposal["original_bias_hex"] == self.proposal["original_bias_hex"],
             "original_six_actual_candidates_only")
        words = proposal["proposed_bias_hex"]
        need(type(words) is list and len(words) == 64, "complete_actual_candidate_words")
        step = tuple(a.sub(a.word(v), b) for v, b in zip(words, self.original))
        need(step == a.vector(proposal["actual_steps"])
             and max(a.absolute(x) for x in step) <= a.div(a.integer(1), a.integer(16 * (1 << k))),
             "same_original_saved_actual_step")
        products = [a.dot(g, step) for g in self.grad + (self.cost,)]
        need(products == list(a.vector(proposal["actual_directional_products"], 4))
             == list(a.vector(proposal["actual_products"], 4)), "actual_saved_four_reference_products")
        need(a.div(products[0], a.integer(4)) == a.number(proposal["armijo_reference_threshold"]),
             "original_quarter_reference_threshold")
        return step, products

    def prediction(self, index, step):
        a = self.a
        moment, _, _ = self.moments(index)
        dot = [a.dot(g, step) for g in self.gradients(index)]
        return dict(moment=dot[0], quality=dot[1], pixel_error=dot[2],
                    root_CE_contribution=a.div(a.neg(dot[0]), a.mul(a.integer(5), self.moment_sum)),
                    conditional_CE=a.div(a.neg(dot[0]), a.mul(a.integer(5), moment)))

    def baseline_bridge(self, index, actual_scores, actual_means):
        a = self.a
        probability = f64s(slice_row(self.values["probability.npy"], index, 320, 512), a)
        need(all(0 <= x <= 1 for x in probability), "saved_reference_F64_mass_range")
        mass = a.total(probability)
        need(mass > 0, "positive_raw_saved_reference_mass")
        moments = self.moments(index)
        result = dict(raw_reference_F64_mass_sum=mass, metrics={})
        for name, refname, j in (("quality", "quality", 1), ("pixel_error", "pixel", 2)):
            score = f64s(slice_row(self.values[refname + ".npy"], index, 320, 512), a)
            need(all(0 <= x <= 1 for x in score), "saved_reference_score_range")
            raw = a.dot(probability, score)
            row_score_with_ref_mass = a.dot(probability, actual_scores[name])
            reduction = a.sub(raw, moments[j])
            score_bridge = a.sub(row_score_with_ref_mass, raw)
            mass_bridge = a.sub(actual_means[name], row_score_with_ref_mass)
            total = a.sub(actual_means[name], moments[j])
            need(a.total((reduction, score_bridge, mass_bridge)) == total,
                 "exact_baseline_reference_to_row_bridge")
            result["metrics"][name] = dict(saved_reference_moment=moments[j],
                raw_reference_dot=raw, saved_reduction_roundoff=reduction,
                score_word_bridge=score_bridge, mass_and_normalization_bridge=mass_bridge,
                total_baseline_bridge=total,
                changed_score_values=sum(x != y for x, y in zip(score, actual_scores[name])))
        return result

    def report(self):
        return dict(seed=self.seed, original_weak_products=self.weak_products,
                    reference_values_rows=512, stored_gradients_reduced=512 * 3 * 64,
                    new_gradient_calls=0, new_LP_solves=0,
                    per_input_cost_gradient_available=False,
                    per_input_cost_note="Only the already saved aggregate c is used; no new c is derived.")
