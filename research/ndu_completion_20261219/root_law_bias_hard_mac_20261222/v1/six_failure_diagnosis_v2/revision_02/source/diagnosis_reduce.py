"""Retain all 512 rows and all signs; success here is evidence closure, never candidate acceptance."""
from diagnosis_math import need, sign, Dyadic, Q

METRICS = ("quality", "reward", "correct", "pixel_error", "macs")
NEGATIVE = {"quality_decreases": ("quality", -1), "reward_decreases": ("reward", -1),
            "correctness_decreases": ("correct", -1), "pixel_error_increases": ("pixel_error", 1),
            "MAC_increases": ("macs", 1)}


class Trial:
    def __init__(self, seed, k, ids, summary, decision, products, step, arithmetic):
        self.seed, self.k, self.ids, self.summary, self.decision = seed, k, ids, summary, decision
        self.products, self.step, self.a, self.rows = products, step, arithmetic, 0
        a = arithmetic
        need(summary["seed"] == seed and summary["rows"] == 512 and summary["input_ids"] == ids
             and summary["accepted_for_retained_training_domain"] is False
             and summary["integer_MAC_identity_verified"] is True,
             "original_complete_rejected_trial_summary")
        self.means = {phase: {name: a.integer(0) for name in METRICS}
                      for phase in ("before", "after", "delta")}
        self.prediction = {name: a.integer(0) for name in
                           ("quality", "pixel_error", "root_CE_contribution")}
        self.negatives = {name: [] for name in NEGATIVE}
        self.groups = {name: dict(ids=[], pixel_sum=a.integer(0), MAC_sum=a.integer(0),
            pixel_positive_sum=a.integer(0), pixel_negative_sum=a.integer(0),
            MAC_positive_sum=a.integer(0), MAC_negative_sum=a.integer(0))
            for name in ("both_increase", "pixel_only", "MAC_only", "neither_increases")}
        self.matrices = {name: {str(i) + ":" + str(j): [] for i in (-1, 0, 1)
                               for j in (-1, 0, 1)} for name in ("pixel_error", "quality", "conditional_CE")}
        self.ce = {}
        for key in ("CE_lower_nonpositive", "CE_upper_negative"):
            saved = summary["negative_rows"][key]
            need(type(saved) is list and saved == sorted(saved, key=lambda x: x["input_index"])
                 and len({v["input_index"] for v in saved}) == len(saved)
                 and all(set(v) == {"input_index", "identifier"} and
                         0 <= v["input_index"] < 512 and ids[v["input_index"]] == v["identifier"] for v in saved)
                 and len(saved) == summary["negative_counts"][key], "saved_conditional_CE_sign_lists")
            self.ce[key] = {v["input_index"] for v in saved}
        need(self.ce["CE_upper_negative"] <= self.ce["CE_lower_nonpositive"], "conditional_CE_interval_sign_order")
        self.hybrid, self.projection = Dyadic(a), Dyadic(a)
        self.projection_bound = a.integer(0)
        self.pixel_routes = {name: a.integer(0) for name in ("pixel_I_delta", "pixel_TI_delta")}
        self.bridge = {name: {part: a.integer(0) for part in
            ("saved_reduction_roundoff", "score_word_bridge", "mass_and_normalization_bridge", "total_baseline_bridge")}
            for name in ("quality", "pixel_error")}
        self.changed = {}

    def add(self, index, metrics, prediction, route, bridge):
        a = self.a
        need(index == self.rows and index < 512, "all_rows_once_in_original_order")
        item = dict(input_index=index, identifier=self.ids[index])
        for phase in self.means:
            for name in METRICS:
                self.means[phase][name] = a.add(self.means[phase][name], metrics[name][phase])
        for name in self.prediction:
            self.prediction[name] = a.add(self.prediction[name], prediction[name])
        for flag, (name, direction) in NEGATIVE.items():
            if sign(metrics[name]["delta"]) == direction:
                self.negatives[flag].append(item)
        pixel, mac = metrics["pixel_error"]["delta"], metrics["macs"]["delta"]
        group_name = ("both_increase" if pixel > 0 and mac > 0 else "pixel_only" if pixel > 0
                      else "MAC_only" if mac > 0 else "neither_increases")
        group = self.groups[group_name]
        group["ids"].append(item)
        for name, value in (("pixel", pixel), ("MAC", mac)):
            group[name + "_sum"] = a.add(group[name + "_sum"], value)
            if value:
                label = name + ("_positive_sum" if value > 0 else "_negative_sum")
                group[label] = a.add(group[label], value)
        for name in ("pixel_error", "quality"):
            key = str(sign(prediction[name])) + ":" + str(sign(metrics[name]["delta"]))
            self.matrices[name][key].append(item)
        ce_sign = (-1 if index in self.ce["CE_upper_negative"] else
                   0 if index in self.ce["CE_lower_nonpositive"] else 1)
        key = str(sign(prediction["conditional_CE"])) + ":" + str(ce_sign)
        self.matrices["conditional_CE"][key].append(item)
        self.hybrid.add(route["normalized_actor2_hybrid_MAC_delta"])
        self.projection.add(route["actor2_projection_delta"])
        self.projection_bound = a.add(self.projection_bound, route["projection_abs_bound"])
        for name in self.pixel_routes:
            self.pixel_routes[name] = a.add(self.pixel_routes[name], route[name])
        for name in self.bridge:
            for part in self.bridge[name]:
                self.bridge[name][part] = a.add(self.bridge[name][part], bridge["metrics"][name][part])
        for family, counts in route["changed_nodes"].items():
            target = self.changed.setdefault(family, dict.fromkeys(counts, 0))
            for name, value in counts.items():
                target[name] += value
        self.rows += 1
        return dict(input_index=index, identifier=self.ids[index], conditional_CE_saved_sign=ce_sign,
            conditional_CE_zero_label="Unresolved interval, including possible exact zero.",
            actual=metrics, reference_prediction=prediction,
            prediction_residuals={name: a.sub(metrics[name]["delta"], prediction[name])
                                  for name in ("quality", "pixel_error")},
            route=route, baseline_reference_bridge=bridge, increase_group=group_name)

    def finish(self):
        a = self.a
        need(self.rows == 512, "all_512_rows_complete")
        means = {phase: {name: a.div(v, a.integer(512)) for name, v in values.items()}
                 for phase, values in self.means.items()}
        for phase in means:
            need(all(means[phase][name] == a.number(self.summary["mean_" + phase][name]) for name in METRICS),
                 "all_saved_endpoint_metric_means_match")
        for flag, values in self.negatives.items():
            need(values == self.summary["negative_rows"][flag]
                 and len(values) == self.summary["negative_counts"][flag], "all_saved_negative_rows_match")
        need(self.prediction["root_CE_contribution"] == self.products[0]
             and a.div(self.prediction["quality"], a.integer(512)) == self.products[1]
             and a.neg(a.div(self.prediction["pixel_error"], a.integer(512))) == self.products[2],
             "per_input_saved_gradients_match_global_actual_products")
        gain = self.summary["root_net_CE_gain"]
        need(type(gain["denominator_power"]) is int and gain["denominator_power"] == 160,
             "original_root_interval_scale")
        lo = a.div(a.integer(int(gain["lo"])), a.integer(1 << 160))
        hi = a.div(a.integer(int(gain["hi"])), a.integer(1 << 160))
        need(lo <= hi, "original_root_interval_order")
        gates = dict(root_net_CE_strict_increase=lo > 0,
            mean_quality_nondecrease=means["delta"]["quality"] >= 0,
            mean_pixel_error_nonincrease=means["delta"]["pixel_error"] <= 0,
            actual_reference_Armijo_quarter=lo >= a.div(self.products[0], a.integer(4)),
            mean_path_MAC_nonincrease=means["delta"]["macs"] <= 0)
        need(gates == self.decision["checks"] and self.decision["accepted"] is False
             and not all(gates.values()) and self.decision["actual_root_gain"] == gain,
             "original_five_gates_and_rejection_preserved")
        h0, h1 = self.hybrid.interval(512)
        c = self.products[3]
        t = a.div(a.integer(1), a.integer(1 << self.k))
        t2 = a.mul(t, t)
        norm = max(a.absolute(v) for v in self.step)
        need(norm > 0, "nonzero_original_saved_step")
        pixel_residual = a.add(means["delta"]["pixel_error"], self.products[2])
        return dict(schema="hepta.six-failure.saved-row-diagnosis.v1", seed=self.seed, k=self.k,
            complete=True, rows=512, original_actual_gates=gates, original_accepted=False,
            original_root_gain=gain, original_negative_rows=self.summary["negative_rows"],
            original_negative_counts=self.summary["negative_counts"], saved_reference_products=self.products,
            means=means, groups={k: dict(v, count=len(v["ids"])) for k, v in self.groups.items()},
            sign_matrices=self.matrices,
            sign_matrix_convention="prediction:actual; CE actual 0 means the saved interval is unresolved",
            changed_count_families=self.changed,
            pixel_route_mean={k: a.div(v, a.integer(512)) for k, v in self.pixel_routes.items()},
            baseline_reference_bridge_mean={k: {p: a.div(v, a.integer(512)) for p, v in values.items()}
                                            for k, values in self.bridge.items()},
            normalized_actor2_hybrid_MAC_mean=self.hybrid.record(512),
            actor2_projection_mean=self.projection.record(512),
            actor2_projection_mean_abs_bound=a.div(self.projection_bound, a.integer(512)),
            hybrid_minus_linear_cost_prediction=dict(lo=a.sub(h0, c), hi=a.sub(h1, c)),
            pixel_actual_minus_linear_prediction=pixel_residual,
            nominal_scale=t, actual_step_norm_inf=norm,
            t_square_normalized_pixel_residual=a.div(pixel_residual, t2),
            t_square_normalized_hybrid_cost_residual=dict(lo=a.div(a.sub(h0, c), t2),
                                                        hi=a.div(a.sub(h1, c), t2)),
            pure_projection_uniform_bounds=dict(MAC=a.div(a.integer(9600), a.integer(Q)),
                                                pixel=a.div(a.integer(63), a.integer(Q))),
            MAC_delta_exceeds_pure_projection_bound=means["delta"]["macs"] > a.div(a.integer(9600), a.integer(Q)),
            pixel_delta_exceeds_pure_projection_bound=means["delta"]["pixel_error"] > a.div(a.integer(63), a.integer(Q)),
            new_gradient_calls=0, new_LP_solves=0, new_model_calls=0, new_exp_log_calls=0,
            no_curvature_or_F64_gradient_bridge_claim=True)
