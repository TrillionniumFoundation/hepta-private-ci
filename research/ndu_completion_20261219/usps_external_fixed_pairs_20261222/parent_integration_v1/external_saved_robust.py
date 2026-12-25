"""Independent fixed-external eight predicates from the same checked rows; no Armijo."""
from saved_error_budget import Work
from saved_error_math import robust
from paired_predicates import assess_external


class Checker:
    def __init__(self, boot, arithmetic):
        self.boot, self.fraction = boot, arithmetic[0]
        self.work, self.data, self.results = Work(boot.checkpoint), {}, {}
        self.parse_attempted = self.parse_returned = 0
        self.complete = False

    def parse(self, value):
        self.parse_attempted += 1
        result = self.fraction(self.boot, value)
        self.parse_returned += 1
        return result

    def collect(self, name, row):
        parts = name.split("/")
        if len(parts) != 3 or not parts[1].startswith("k"):
            return
        key = (int(parts[0]), int(parts[1][1:]))
        value = self.data.setdefault(key, dict(cheap=[], moments=[]))
        if parts[2].startswith("TRACE_"):
            self.boot.need(row["input_index"] == len(value["cheap"]), "new_robust_cheap_saved_order")
            value["cheap"].append({role: {n: self.parse(row["endpoints"][role]["metrics"]["expected"][n])
                for n in ("quality", "pixel_error", "macs")} for role in ("baseline", "candidate")})
        elif parts[2].startswith("CE_TRACE_"):
            self.boot.need(row["input_index"] == len(value["moments"]), "new_robust_moment_saved_order")
            value["moments"].append({role: row["endpoints"][role]["root_mixture_row_moment"]
                                     for role in ("baseline", "candidate")})

    def finish_trial(self, trial, inner, helper, binding):
        key, summary = (trial["seed"], trial["k"]), trial["summary"]
        data, w = self.data.pop(key), self.work
        enabled = summary["CE_evaluation_status"] == "evaluated"
        self.boot.need(len(data["cheap"]) == 512 and len(data["moments"]) == 512*int(enabled)
                       and summary["robust_arithmetic_before"] == w.report(),
                       "whole_saved_trial_before_robust_refold")
        signed = {n: [] for n in ("negative_quality_delta", "pixel_delta", "MAC_delta")}
        for pair in data["cheap"]:
            before, after = pair["baseline"], pair["candidate"]
            signed["negative_quality_delta"].append(w.sub(before["quality"], after["quality"]))
            signed["pixel_delta"].append(w.sub(after["pixel_error"], before["pixel_error"]))
            signed["MAC_delta"].append(w.sub(after["macs"], before["macs"]))
        moments = [{role: w.grid(pair[role], positive=True) for role in ("baseline", "candidate")}
                   for pair in data["moments"]]
        certificate = robust(moments if enabled else None, signed, w)
        joined = assess_external(summary, certificate, binding)
        prefix = str(key[0])+"/k"+str(key[1])+"/"
        self.boot.need(summary["robust_fixed_epsilon"] == certificate
            and summary["robust_arithmetic_after"] == w.report()
            and summary["original_mean_cheap_then_CE_unchanged"] is True
            and helper.read_json(inner/(prefix+"DECISION.json")) == trial["decision"] == joined,
            "independent_same_weight_four_gates_and_exact_child_arithmetic")
        self.results[prefix[:-1]] = joined
        self.boot.checkpoint()
        return joined

    def finish(self, result):
        self.boot.need(not self.data and len(self.results) == len(result["trials"])
            and result["actual_work"]["robust_arithmetic"] == self.work.report()
            and self.work.first_failure is None, "all_new_robust_trials_and_actual_arithmetic")
        self.boot.need(self.parse_attempted == self.parse_returned == 3072*len(result["trials"]),
                       "all_additional_saved_fraction_parses_accounted")
        self.complete = True
        return self.report()

    def report(self):
        return dict(complete=self.complete, decisions=dict(self.results), arithmetic=self.work.report(),
            saved_fraction_parse_attempts=self.parse_attempted,
            saved_fraction_parse_returns=self.parse_returned,
            pending_trial_rows={str(s)+"/k"+str(k): {n: len(v) for n, v in data.items()}
                                for (s, k), data in self.data.items()},
            new_exp_log_model_calls=0, three_mean_cheap_and_joint_root_refolded_by_parent=True,
            new_domain_Armijo_status="not_evaluated", real_holdout_qualified=False)
