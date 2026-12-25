"""All 512 cheap rows precede optional original row-wise CE/root aggregation."""
from fractions import Fraction as F
import hashlib
import struct
import time
import traceback
import numpy as np
from exact_law import DENOMINATOR, fraction_hex
from forward_ledger import need
from hard_mac_actual import live
from interval_math import ZERO, ce
from root_acceptance import METRICS, FLAGS, actual_moment
from row_metrics import interval_score
from staged_metrics import CHEAP_FLAGS, CE_FLAGS

ROLES = ("baseline", "candidate")
PAYLOAD_BYTES = 512 * 2 * (320 * 8 + 320 * 4 * 8)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def numerators(raw):
    need(type(raw) is bytes and len(raw) == 320 * 4 * 8, "staged_complete_qplus_words")
    words = tuple(v[0] for v in struct.iter_unpack("<Q", raw))
    values = tuple(sum(words[4*i+j] << (64*j) for j in range(4)) for i in range(320))
    need(all(0 <= n <= DENOMINATOR for n in values) and sum(values) == DENOMINATOR,
         "staged_complete_joint_integer_law")
    return values


def payload(arrays, metrics):
    need(arrays["reward"].dtype == np.float64 and arrays["reward"].shape == (320,)
         and np.isfinite(arrays["reward"]).all()
         and arrays["qplus_numerators_u64"].dtype == np.uint64
         and arrays["qplus_numerators_u64"].shape == (320, 4), "staged_same_saved_arrays")
    result = dict(reward=arrays["reward"].astype("<f8", copy=False).tobytes(),
                  numerators=arrays["qplus_numerators_u64"].astype("<u8", copy=False).tobytes())
    need(numerators(result["numerators"]) == metrics["law"][1], "staged_actual_law_binding")
    return result


class StagedAcceptance:
    def __init__(self, seed, work):
        need(seed in (7103, 8207, 9301), "fixed_seed")
        self.seed, self.work, self.rows, self.ids = seed, work, 0, []
        self.finished, self.ce_rows, self.byte_count = False, 0, 0
        self.means = {role: {k: F(0) for k in METRICS} for role in ROLES}
        self.negatives = {k: [] for k in CHEAP_FLAGS}
        self.integer_MAC_sum, self.last_MAC_identity = F(0), None
        self.staged = []

    def add(self, index, identifier, arrays, metrics, pair):
        need(not self.finished and type(index) is int and index == self.rows < 512
             and type(identifier) is int and identifier not in self.ids
             and set(arrays) == set(metrics) == set(ROLES), "root_context_order")
        packets = {}
        for role in ROLES:
            need(metrics[role]["readiness"] == "cheap_ready" and metrics[role]["interval"] is None
                 and set(metrics[role]["means"]) == set(METRICS)
                 and all(type(v) is F for v in metrics[role]["means"].values()),
                 "complete_actual_cheap_metrics")
            packets[role] = payload(arrays[role], metrics[role])
            for key in METRICS:
                self.means[role][key] += metrics[role]["means"][key]
        count = sum(len(v) for packet in packets.values() for v in packet.values())
        need(count == 2 * 320 * (8 + 4 * 8)
             and self.byte_count + count <= PAYLOAD_BYTES, "fixed_CE_payload_bytes")
        self.staged.append(packets)
        self.byte_count += count
        self.work.proof["CE_staged_payload_bytes"] += count
        cost_proof, cost_delta = live(index, identifier, arrays, metrics)
        self.integer_MAC_sum += cost_delta
        self.last_MAC_identity = cost_proof
        self.work.proof["mac_integer_identity_rows"] += 1
        self.work.proof["mac_integer_prefix_terms"] += 10
        flags = pair["record"]["negative_or_unresolved"]
        need(set(flags) == set(FLAGS) and all(flags[k] is None for k in CE_FLAGS)
             and all(type(flags[k]) is bool for k in CHEAP_FLAGS), "explicit_unevaluated_CE_rows")
        for name in CHEAP_FLAGS:
            if flags[name]:
                self.negatives[name].append(dict(input_index=index, identifier=identifier))
        self.ids.append(identifier)
        self.rows += 1
        return {role: {k: pin(v) for k, v in packet.items()} for role, packet in packets.items()}

    def _ce_row(self, index, output, checkpoint):
        packet, cache = self.staged[index], {}
        result = dict(input_index=index, identifier=self.ids[index], seed=self.seed,
                      complete=False, endpoints={}, CE_evaluation_status="started")
        moments, intervals, error = {}, {}, None
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            for role in ROLES:
                checkpoint()
                member = packet[role]
                n = numerators(member["numerators"])
                rewards = np.frombuffer(member["reward"], dtype="<f8")
                values = tuple(F.from_float(float(v)) for v in rewards)
                interval = interval_score(n, values, cache, self.work.proof)
                metrics = dict(law=((), n), interval=interval)
                moment = actual_moment(dict(reward=rewards), metrics, cache)
                intervals[role], moments[role] = interval, moment
                result["endpoints"][role] = dict(qplus_CE=interval.record(),
                    root_mixture_row_moment=moment.record(),
                    payload={key: pin(raw) for key, raw in member.items()})
            gain = intervals["candidate"] - intervals["baseline"]
            result.update(paired_CE_gain=gain.record(), CE_evaluation_status="evaluated",
                negative_or_unresolved=dict(CE_upper_negative=gain.hi < 0,
                                            CE_lower_nonpositive=gain.lo <= 0), complete=True)
            checkpoint()
        except BaseException as caught:
            error = caught
            result.update(complete=False, failure=dict(type=type(caught).__name__,
                message=str(caught), traceback=traceback.format_exc()))
        finally:
            result.update(wall_before_trace_ns=time.perf_counter_ns()-wall,
                          cpu_before_trace_ns=time.process_time_ns()-cpu)
            try:
                output.append("CE_TRACE_" + str((index // 32) * 32).zfill(3) + ".jsonl.gz", result)
            except BaseException as caught:
                if error is None:
                    error = caught
        if error is not None:
            raise error
        need(result["complete"], "complete_optional_CE_row")
        self.ce_rows += 1
        self.work.proof["CE_rows_completed"] += 1
        return moments, gain, result["negative_or_unresolved"]

    def finish(self, ce_output, checkpoint):
        need(not self.finished and self.rows == 512 and len(set(self.ids)) == 512
             and len(self.staged) == 512 and self.byte_count == PAYLOAD_BYTES,
             "all_contexts_before_any_mean_gate")
        self.finished = True
        means = {role: {k: v / 512 for k, v in values.items()} for role, values in self.means.items()}
        delta = {k: means["candidate"][k] - means["baseline"][k] for k in METRICS}
        need(delta["macs"] == self.integer_MAC_sum / 512, "full_mean_integer_MAC_identity")
        cheap = dict(mean_quality_nondecrease=delta["quality"] >= 0,
                     mean_pixel_error_nonincrease=delta["pixel_error"] <= 0,
                     mean_path_MAC_nonincrease=delta["macs"] <= 0)
        report = dict(schema="hepta.root-law-bias.staged-actual-acceptance.v1",
            seed=self.seed, rows=512, input_ids=list(self.ids),
            context_law="uniform over all 512 retained training IDs before revelation",
            mean_before={k: fraction_hex(v) for k, v in means["baseline"].items()},
            mean_after={k: fraction_hex(v) for k, v in means["candidate"].items()},
            mean_delta={k: fraction_hex(v) for k, v in delta.items()},
            cheap_actual_checks=cheap, integer_MAC_identity_verified=True,
            mean_integer_MAC_delta=fraction_hex(self.integer_MAC_sum / 512),
            MAC_scope="Actual q+ mean selected-path Linear MAC; evaluator work is separate.",
            root_moment=None, root_net_CE=None, root_net_CE_gain=None,
            mean_conditional_net_CE_gain=None, CE_evaluation_status="not_evaluated",
            CE_rows_completed=0, CE_staged_payload_bytes=self.byte_count,
            independent_acceptance_checks=None, accepted_for_retained_training_domain=None,
            negative_rows={**self.negatives, **{k: None for k in CE_FLAGS}},
            negative_counts={**{k: len(v) for k, v in self.negatives.items()},
                             **{k: None for k in CE_FLAGS}},
            pointwise_quality_nondecrease=not self.negatives["quality_decreases"],
            pointwise_pixel_error_nonincrease=not self.negatives["pixel_error_increases"],
            real_holdout_qualified=False, production_adopted=False)
        if not all(cheap.values()):
            self.staged.clear()
            return report
        moments, conditional = {role: ZERO for role in ROLES}, ZERO
        negatives = {k: [] for k in CE_FLAGS}
        for index in range(512):
            row_moments, gain, flags = self._ce_row(index, ce_output, checkpoint)
            for role in ROLES:
                moments[role] = moments[role] + row_moments[role]
            conditional = conditional + gain
            for key, value in flags.items():
                if value:
                    negatives[key].append(dict(input_index=index, identifier=self.ids[index]))
            if index % 32 == 31:
                name = "CE_TRACE_" + str(index-31).zfill(3) + ".jsonl.gz"
                ce_output.close_stream(name)
                need(not ce_output.errors and ce_output.records[name] == 32,
                     "optional_CE_volume_closed")
        need(self.ce_rows == 512, "complete_root_CE_rows")
        moments = {role: value.over(512) for role, value in moments.items()}
        roots = {role: ce(value) for role, value in moments.items()}
        gain = roots["candidate"] - roots["baseline"]
        original = dict(root_net_CE_strict_increase=gain.lo > 0,
            mean_quality_nondecrease=cheap["mean_quality_nondecrease"],
            mean_pixel_error_nonincrease=cheap["mean_pixel_error_nonincrease"])
        report.update(root_moment={k: v.record() for k, v in moments.items()},
            root_net_CE={k: v.record() for k, v in roots.items()}, root_net_CE_gain=gain.record(),
            mean_conditional_net_CE_gain=conditional.over(512).record(),
            CE_evaluation_status="evaluated", CE_rows_completed=512,
            independent_acceptance_checks=original, accepted_for_retained_training_domain=all(original.values()))
        report["negative_rows"].update(negatives)
        report["negative_counts"].update({k: len(v) for k, v in negatives.items()})
        self.staged.clear()
        checkpoint()
        return report
