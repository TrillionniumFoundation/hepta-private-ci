"""One fixed FINAL100 test endpoint, followed by an externally frozen output mix.

No validation forward, gradient, optimizer, parameter selection, or training.
The validation policy must be accepted before this module loads test tensors.
"""
import hashlib
import io
from fractions import Fraction
import time

import torch

from fixed_test_contract import MIXING, PARENT_PINS, SUBSET_PIN, parse, pin, read_bound_inputs
from local_motion_hcsn import copy_last
from motion_runtime import CountedMotion, Meter, decode_split, paired_metrics, parameter_identities, tensor_identity
from upstream.config import HCSNConfig
from upstream.model import HCSNStem
from video_data import load_subset
from video_io import canonical
from VIDEO_WORKER import read_regular

EXPECTED = {
    "model_allocation_entered": 1, "model_allocation_returned": 1,
    "stem_entered": 20, "stem_site_tokens": 243712,
    "flow_head_entered": 20, "flow_head_sites": 139264,
    "decode_entered": 20, "decode_returned": 20, "decoded_frame_presentations": 136,
    "advance_entered": 15, "advance_returned": 15,
    "initialize_entered": 5, "initialize_returned": 5,
    "rollout_entered": 5, "rollout_returned": 5,
    "forward_entered": 5, "forward_returned": 5,
    "backward_entered": 0, "backward_returned": 0,
    "optimizer_step_entered": 0, "optimizer_step_returned": 0,
}


class TestMeter(Meter):
    def __init__(self):
        super().__init__()
        self.phase = "fixed_test_once"
        self.counts = {name: 0 for name in EXPECTED}

    def add(self, name, amount=1):
        if type(amount) is not int or amount < 0:
            raise ValueError("nonnegative integer operation accounting")
        requested = self.counts.get(name, 0) + amount
        if name not in EXPECTED or requested > EXPECTED[name]:
            if self.limit_refusal is None:
                self.limit_refusal = {"name": name, "requested": requested, "phase": self.phase}
            raise ValueError("fixed five-batch inference ceiling")
        self.counts[name] = requested

    def event(self, name):
        if name != "predict:normal" or len(self.events) >= 5:
            raise ValueError("exactly five normal endpoint calls at most")
        return super().event(name)


def rational_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def saved_fp32_exact_gain(copy, delivered, target, ids, captures):
    """Exact observed FP32 COPY-minus-delivered MSE, using integer dyadic words."""
    tensors = (copy, delivered, target)
    if any(value.dtype != torch.float32 or tuple(value.shape) != (34, 4, 3, 32, 32)
           or not bool(torch.isfinite(value).all()) for value in tensors):
        raise ValueError("complete finite FP32 test endpoints")
    scale = 1 << 149
    words = [value.detach().cpu().contiguous().reshape(34, -1).tolist() for value in tensors]
    rows, pooled_copy, pooled_delivered = [], 0, 0
    for index, (cs, ms, ts) in enumerate(zip(*words)):
        copy_total, delivered_total = 0, 0
        for c, m, t in zip(cs, ms, ts):
            integers = []
            for word in (c, m, t):
                numerator, denominator = float(word).as_integer_ratio()
                if scale % denominator:
                    raise ValueError("saved FP32 word on the fixed dyadic lattice")
                integers.append(numerator * (scale // denominator))
            ci, mi, ti = integers
            copy_total += (ci - ti) ** 2
            delivered_total += (mi - ti) ** 2
        total = copy_total - delivered_total
        pooled_copy += copy_total
        pooled_delivered += delivered_total
        rows.append({"index": index, "capture": captures[int(ids[index])],
                     "window_start": index % 17, "scalar_count": 12288,
                     "copy_mse": rational_record(Fraction(copy_total, 12288 * scale * scale)),
                     "delivered_mse": rational_record(Fraction(delivered_total, 12288 * scale * scale)),
                     "copy_minus_delivered_mse": rational_record(Fraction(total, 12288 * scale * scale)),
                     "sign": (total > 0) - (total < 0)})
    groups = {}
    for capture in captures:
        values = [row["copy_minus_delivered_mse"] for row in rows if row["capture"] == capture]
        value = sum((Fraction(int(x["numerator"]), int(x["denominator"])) for x in values), Fraction()) / 17
        groups[capture] = rational_record(value)
    return {"method": "exact integer arithmetic on the saved FP32 words; no NDU optimization",
            "per_window": rows, "per_capture": groups,
            "pooled": rational_record(Fraction(pooled_copy-pooled_delivered, 34 * 12288 * scale * scale)),
            "pooled_copy_mse": rational_record(Fraction(pooled_copy, 34 * 12288 * scale * scale)),
            "pooled_delivered_mse": rational_record(Fraction(pooled_delivered, 34 * 12288 * scale * scale)),
            "pooled_sign": (pooled_copy > pooled_delivered) - (pooled_copy < pooled_delivered),
            "actual_runtime_bound": "finite 34*12288 triples; integer operands derived from binary32"}


def run(config, evidence, report, retained):
    began = time.perf_counter()
    report.update(schema="hepta.video-fixed-ndu-output-test.v1", phase="frozen_validation_policy",
                  completed=False, training_updates=0, validation_forward_calls=0,
                  frozen_policy_is_external_root_review=True, production_activation=False,
                  previously_observed_dataset=True, net_terminal_or_fee_claim=False)
    raws, identities, decision, exact_weight = read_bound_inputs(config, read_regular)
    report["bound_inputs_before"] = identities
    report["frozen_decision"] = evidence.write("VALIDATION_POLICY.original.json", raws["validation_decision"])
    report["policy_received_before_test_tensor_creation"] = True
    w64 = float(exact_weight)
    report["weight"] = {"exact": rational_record(exact_weight), "binary64_hex": w64.hex(),
                        "binary64_exact": rational_record(Fraction.from_float(w64)),
                        "conversion_error": rational_record(Fraction.from_float(w64) - exact_weight)}
    report["mixing"] = MIXING
    report["objective"] = decision["objective"]
    original = parse(raws["original_result"])
    if (original.get("status") != "COMPLETE" or original.get("first_error") is not None
            or original.get("updates_completed") != 100
            or {k: original["final100_checkpoint"][k] for k in ("bytes", "sha256")} != PARENT_PINS["final100"]):
        raise ValueError("original completed hundred-update checkpoint identity")
    expected_ids = original["final100_parameter_identities"]
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.manual_seed(2973)
    meter = TestMeter()
    retained["meter"] = meter
    evidence.open_progress()  # Historical filename TRAIN_PROGRESS.jsonl; every row is inference-only.
    report["phase"] = "restore_final100"
    state = torch.load(io.BytesIO(raws["final100"]), map_location="cpu", weights_only=True)
    if (type(state) is not dict or set(state) != set(expected_ids)
            or any(type(k) is not str or not isinstance(v, torch.Tensor) for k, v in state.items())):
        raise ValueError("full model state dictionary")
    state_ids = {name: tensor_identity(value) for name, value in state.items()}
    report["checkpoint_tensor_identities"] = state_ids
    if state_ids != expected_ids:
        raise ValueError("every FINAL100 parameter tensor matches original result")
    model = CountedMotion((HCSNConfig, HCSNStem), meter)
    retained["model"] = model
    model.load_state_dict(state, strict=True)
    model.eval()
    before_ids = parameter_identities(model)
    report["restored_parameter_identities"] = before_ids
    if before_ids != expected_ids:
        raise ValueError("strict complete FINAL100 model restoration")
    report["parameters"] = model.parameter_manifest()
    generation_source = {"source_freeze_sha256": config["source_freeze_sha256"],
                         "checkpoint": PARENT_PINS["final100"], "subset": SUBSET_PIN,
                         "policy": pin(raws["validation_decision"]), "weight_hex": w64.hex(), "mixing": MIXING}
    report["new_output_policy_generation"] = hashlib.sha256(canonical(generation_source)).hexdigest()
    report["generation_inputs"] = generation_source
    evidence.document("POLICY.FROZEN_BEFORE_NEW_TEST.json", generation_source)
    manifest, payload = load_subset(config["subset"], SUBSET_PIN["sha256"])
    if canonical(manifest) != raws["data_manifest"]:
        raise ValueError("exact original full data manifest")
    evidence.document("DATA_MANIFEST.json", manifest)
    report["phase"] = "one_final100_test_endpoint"
    context, target, ids = decode_split(payload, manifest, "test")
    del payload
    captures = manifest["splits"]["test"]["captures"]
    if captures != ["camel", "goat"] or tuple(context.shape) != (34, 4, 3, 32, 32):
        raise ValueError("fixed original thirty-four test windows")
    evidence.tensor("TEST.CONTEXT_TARGET.pt", {"context": context, "target": target, "capture_ids": ids,
                     "window_starts": torch.arange(17).repeat(2)})
    predictions, copies = [], []
    with torch.no_grad():
        for start in range(0, 34, 8):
            row = meter.event("predict:normal")
            row.update(start=start, batch=min(8, 34-start))
            evidence.progress({"phase": "fixed_test_once", "event": "entered", "call": dict(row)})
            value = model(context[start:start+8])["prediction"]
            row.update(returned=True, shape=list(value.shape))
            predictions.append(value)
            copies.append(copy_last(context[start:start+8]))
            row["prediction"] = evidence.tensor("TEST.FINAL100.BATCH.%02d.pt" % (start//8), value)
            evidence.progress({"phase": "fixed_test_once", "event": "returned", "call": dict(row)})
        endpoint, copy = torch.cat(predictions), torch.cat(copies)
        report["artifacts"] = {}
        for name, value in (("FINAL100", endpoint), ("COPY", copy)):
            report["artifacts"][name] = evidence.tensor("TEST." + name + ".FP32.pt", value)
        report["phase"] = "fixed_output_mixing"
        difference64 = endpoint.double() - copy.double()
        report["artifacts"]["difference64"] = evidence.tensor("TEST.DIFFERENCE.FP64.pt", difference64)
        scaled64 = difference64 * w64
        report["artifacts"]["scaled64"] = evidence.tensor("TEST.SCALED.FP64.pt", scaled64)
        mixture64 = copy.double() + scaled64
        report["artifacts"]["mixture64"] = evidence.tensor("TEST.MIXTURE.FP64.pt", mixture64)
        delivered32 = mixture64.float()
        report["artifacts"]["delivered32"] = evidence.tensor("TEST.DELIVERED.FP32.pt", delivered32)
    report["phase"] = "saved_output_metrics"
    report["test"] = {name: paired_metrics(value, context, target, ids, captures)
                      for name, value in (("FINAL100", endpoint), ("MIXTURE64", mixture64),
                                          ("DELIVERED32", delivered32))}
    report["delivery_rounding"] = {
        "max_abs_float32_minus_float64": float((delivered32.double() - mixture64).abs().max()),
        "changed_scalar_count": int((delivered32.double() != mixture64).sum()),
        "exact_ideal_rational_interpolation_claim": False}
    report["exact_delivered_gain"] = saved_fp32_exact_gain(copy, delivered32, target, ids, captures)
    evidence.document("EXACT_DELIVERED_GAIN.json", report["exact_delivered_gain"])
    report["parameter_identities_after"] = parameter_identities(model)
    if report["parameter_identities_after"] != before_ids:
        raise ValueError("test cannot change any FINAL100 parameter")
    after_raws, after_ids, _, _ = read_bound_inputs(config, read_regular)
    if after_raws != raws or after_ids != identities:
        raise ValueError("frozen policy or immutable parent input changed")
    report["bound_inputs_after"] = after_ids
    report["count_contract"] = {"expected": EXPECTED, "actual": dict(meter.counts)}
    if meter.counts != EXPECTED or len(meter.events) != 5 or not all(x["returned"] for x in meter.events):
        raise ValueError("exact one-endpoint five-batch call menu")
    report["meter"] = meter.snapshot()
    report.update(completed=True, phase="COMPLETE", elapsed_seconds=time.perf_counter()-began,
                  result_can_be_negative=True, new_test_selection=False,
                  direct_test_NDU_or_learned_motion_causality_claim=False)
    return report
