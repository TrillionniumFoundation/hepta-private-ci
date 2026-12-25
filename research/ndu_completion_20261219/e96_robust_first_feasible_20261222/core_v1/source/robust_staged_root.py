"""Original mean-gated CE plus the fixed same-context contamination certificate."""
from staged_root import StagedAcceptance as OriginalAcceptance
from saved_error_math import robust
from saved_error_budget import need

SIGNS = ("negative_quality_delta", "pixel_delta", "MAC_delta")


class StagedAcceptance(OriginalAcceptance):
    def __init__(self, seed, work):
        super().__init__(seed, work)
        self.robust_work = work.robust_arithmetic
        self.robust_before = self.robust_work.report()
        self.signed = {name: [] for name in SIGNS}
        self.paired_moments = []

    def add(self, index, identifier, arrays, metrics, pair):
        packet = super().add(index, identifier, arrays, metrics, pair)
        w = self.robust_work
        before, after = metrics["baseline"]["means"], metrics["candidate"]["means"]
        self.signed["negative_quality_delta"].append(w.sub(before["quality"], after["quality"]))
        self.signed["pixel_delta"].append(w.sub(after["pixel_error"], before["pixel_error"]))
        self.signed["MAC_delta"].append(w.sub(after["macs"], before["macs"]))
        need(all(len(v) == self.rows for v in self.signed.values()), "complete_robust_cheap_prefix")
        return packet

    def _ce_row(self, index, output, checkpoint):
        moments, gain, flags = super()._ce_row(index, output, checkpoint)
        need(index == len(self.paired_moments), "same_actual_CE_order_for_robust_root")
        self.paired_moments.append({
            role: self.robust_work.grid(moments[role].record(), positive=True)
            for role in ("baseline", "candidate")})
        return moments, gain, flags

    def finish(self, ce_output, checkpoint):
        report = super().finish(ce_output, checkpoint)
        enabled = report["CE_evaluation_status"] == "evaluated"
        need(len(self.paired_moments) == 512 * int(enabled)
             and all(len(v) == 512 for v in self.signed.values()),
             "all_actual_contexts_without_inventing_skipped_CE")
        report["robust_fixed_epsilon"] = robust(
            self.paired_moments if enabled else None, self.signed, self.robust_work)
        report["robust_arithmetic_before"] = self.robust_before
        report["robust_arithmetic_after"] = self.robust_work.report()
        report["original_mean_cheap_then_CE_unchanged"] = True
        checkpoint()
        return report
