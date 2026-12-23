"""Run the frozen V2 generator with HIA choosing each action before refinement.

Generation receives observations, frozen weights/policy and RNG only. It is
sealed before archived traces or targets are opened. Scoring is a later phase.
The float heads and generator remain NumPy; only the choice kernel is native.
"""
import argparse
from collections import Counter
import ctypes
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import resource
import tempfile
import time

import numpy as np

from adapter import ACTIONS, OFFSET, SCALE, integer_reference, quantize

REFERENCE_COMMIT = "d215b4eb4595fc53379b8e3577704c262d8c8871"
SOURCE_SHA = {
    "numpy_model.py": "fa688d20e359122d236275f44f74b67e4ad4d9846a65c66287c9fcda5ce4c921",
    "fit_policy.py": "4bbbabf3e97983bdae624cbda18b99cb8aa8200c5aed49ef767a649340d26905",
    "runner.py": "6bfe88ba076812385fb4f0b9c8777aae19614fc8e122f59e26ae8baf5dba1730",
    "PROTOCOL.json": "f75d0606345bacc6623f48092bcd41cb862a324b9ac468c23e79f1849181590c",
}
POLICY_SHA = "a1ccf6576e3d567011dc6e548fb4a6363bbba66de840072103fa2c5b12416b8b"
INPUT_SHA = "ac532a4762e0f831b630e8d38462f7aacdbeed14f907d3724cea6624fbbac3bf"
TARGET_SHA = "db01b75891df567b4b074e06beff3ca26fae4ac356a47614c26c33d1f66dbf73"
NATIVE_SHA = "acc7232f5521078f51ff2bd03f7c01c8b3bfc0f4fee79008f38a0ad5d4ce7679"
CORE_SHA = "85e70cb20a49c118e9a66bce6d93217374ee608c8ea2d757ca31ee1f6cff4c1d"
ADAPTER_SHA = "61a68637febc6a46c31f1561cf4a561df13ae1a17edf8c20bcbc92bef3723861"
SEEDS = (1103, 2207, 3301)
TOLERANCE = {"image": 2e-6, "score": 2e-6, "utility": 2e-6}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def serial(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def write(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, allow_nan=False, default=serial)
        handle.write("\n")


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}


def frozen_model(source):
    if any(digest(source / name) != expected for name, expected in SOURCE_SHA.items()):
        raise ValueError("The source differs from the published fixed V2 commit")
    spec = importlib.util.spec_from_file_location("ndu_fixed_v2_numpy", source / "numpy_model.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class NativeGate:
    """Load the exact proved image. No float decision or fallback is returned."""

    def __init__(self, root):
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise RuntimeError("The fixed native image requires Linux x86-64")
        proof = json.loads((root / "verification.json").read_text())
        checks = {item["claim"]: item for item in proof["checks"]}
        if set(checks) != {"core_admission", "encoding_check", "lowering_refinement"}:
            raise ValueError("Incomplete verification records")
        if any(item["status"] != "proved" for item in checks.values()):
            raise ValueError("Required proof did not succeed")
        refinement = checks["lowering_refinement"]
        if refinement["checker"]["method"] != "independent_safe_core_machine_validation":
            raise ValueError("Missing independent supplied-image refinement")
        subject = refinement["subject"]
        if (digest(root / "gate.so") != NATIVE_SHA
                or subject["native_artifact"]["sha256"] != NATIVE_SHA
                or digest(root / "gate.core.json") != CORE_SHA
                or subject["candidate_core_sha256"] != CORE_SHA
                or digest(root / "adapter.py") != ADAPTER_SHA):
            raise ValueError("Native image, Core, proof subject or quantizer identity changed")
        self.image = (root / "gate.so").read_bytes()
        self.temp = tempfile.TemporaryDirectory(prefix="ndu-hia-live-")
        image_path = Path(self.temp.name) / "gate.so"
        image_path.write_bytes(self.image)
        image_path.chmod(0o500)
        began = time.perf_counter_ns()
        self.library = ctypes.CDLL(str(image_path))
        self.choose = self.library.choose
        self.choose.argtypes = [ctypes.c_uint32] * 6
        self.choose.restype = ctypes.c_uint32
        self.load_ns = time.perf_counter_ns() - began
        self.calls = self.quantization_ns = self.ffi_ns = 0
        self.max_quantization_error = 0.0

    def decide(self, scores, margin, remaining, state, width):
        began = time.perf_counter_ns()
        st, si = ((float(scores[0]), float(scores[1])) if state == 0 else
                  (margin, float(scores[0])) if state == 1 else (float(scores[0]), margin))
        values = (st, si, margin)
        args = [quantize(value) for value in values] + [remaining, state, width]
        if not 0 <= remaining <= 18000:
            raise ValueError("Invalid remaining budget before native dispatch")
        self.quantization_ns += time.perf_counter_ns() - began
        began = time.perf_counter_ns()
        action = int(self.choose(*args))
        self.ffi_ns += time.perf_counter_ns() - began
        self.calls += 1
        if action not in (0, 1, 2):
            raise RuntimeError("Native kernel returned an invalid action")
        error = max(abs((encoded - OFFSET) / SCALE - value)
                    for encoded, value in zip(args[:3], values))
        self.max_quantization_error = max(error, self.max_quantization_error)
        # This check can reject a bad native result; it never substitutes one.
        if integer_reference(*args) != action:
            raise ArithmeticError("Native result differs from the integer contract")
        return action, args

    def close(self):
        if hashlib.sha256((Path(self.temp.name) / "gate.so").read_bytes()).hexdigest() != NATIVE_SHA:
            raise RuntimeError("Loaded image changed during execution")
        self.temp.cleanup()


def rollout(model, weights, observed, policy, rng, gate):
    """Execute only refiners chosen by the native return at each reached state."""
    x = np.asarray(observed, dtype=np.float32).reshape(1, 128)
    width, margin = int(policy["width"]), float(policy["margin"])
    if width != 100 or not np.isfinite(margin):
        raise ValueError("This replay is fixed to the selected V2 width100 policy")
    for name, outputs in (("root", 2), ("after_t", 1), ("after_i", 1)):
        weight, bias = np.asarray(policy[name]["weight"]), np.asarray(policy[name]["bias"])
        if (weight.shape != (10, width, outputs) or bias.shape != (10, outputs)
                or not np.isfinite(weight).all() or not np.isfinite(bias).all()):
            raise ValueError("Invalid frozen token-conditioned head")
    h, tl, il = (value[0] for value in model._draft(weights, x))
    probabilities = model._softmax(tl).astype(np.float64)
    probabilities /= probabilities.sum()
    token = int(rng.choice(10, p=probabilities))
    route, spent, trace, executed = "", model.BASE_MACS, [], []
    while len(route) < 2:
        context = model._context(h, token, model._sigmoid(il))
        name, state = {"": ("root", 0), "T": ("after_t", 1), "I": ("after_i", 2)}[route]
        features = np.concatenate((context, model._softmax(tl)))
        weight = np.asarray(policy[name]["weight"])[token]
        bias = np.asarray(policy[name]["bias"])[token]
        scores = features @ weight + bias
        before, controller = spent, width * (2 if not route else 1)
        spent += controller
        code, arguments = gate.decide(scores, margin, model.BUDGET - spent, state, width)
        action = "" if code == 0 else ACTIONS[code]
        cost = model.TEXT_MACS if code == 1 else model.IMAGE_MACS if code == 2 else 0
        reserve = width if action and not route else 0
        if (action and action in route) or spent + cost + reserve > model.BUDGET:
            raise ArithmeticError("Native choice violates the state or reserved budget")
        trace.append({"token": token, "action": action or "STOP", "scores": scores.tolist(),
                      "spent_before": before, "controller_macs": controller,
                      "native_action": code, "native_arguments": arguments})
        if not action:
            break
        # No reference trace or float argmax reaches this branch: the actual
        # HIA return above decides which refiner is executed now.
        if code == 1:
            tl = tl + model._refine(weights, "text_refiner", context)
            probabilities = model._softmax(tl).astype(np.float64)
            probabilities /= probabilities.sum()
            token = int(rng.choice(10, p=probabilities))
        else:
            il = il + model._refine(weights, "image_refiner", context)
        executed.append(action)
        route += action
        spent += cost
    return {"route": route, "token": token, "image": model._sigmoid(il), "macs": spent,
            "trace": trace, "forced_stop": len(route) == 2, "executed_refiners": executed}


def compare(actual, expected, margin):
    """Comparison runs after every native-controlled trajectory is sealed."""
    discrete = ("id", "route", "token", "macs", "forced_stop")
    discrete_mismatches = sum(actual[key] != expected[key] for key in discrete)
    discrete_mismatches += len(actual["trace"]) != len(expected["trace"])
    score_error = image_error = 0.0
    fresh_float_mismatches = archived_action_mismatches = encoded_changes = 0
    max_encoded_change = 0
    for a, b in zip(actual["trace"], expected["trace"]):
        discrete_mismatches += sum(a[key] != b[key] for key in
                                  ("token", "action", "spent_before", "controller_macs"))
        score_error = max(score_error, float(np.max(np.abs(np.array(a["scores"]) - b["scores"]))))
        state = a["native_arguments"][4]
        menu = ("T", "I") if state == 0 else (("I",) if state == 1 else ("T",))
        index = int(np.argmax(a["scores"]))
        fresh_action = menu[index] if a["scores"][index] > margin else "STOP"
        fresh_float_mismatches += fresh_action != a["action"]
        archived_action_mismatches += a["action"] != b["action"]
        old = ([b["scores"][0], b["scores"][1]] if state == 0 else
               [margin, b["scores"][0]] if state == 1 else [b["scores"][0], margin])
        diffs = [abs(x - quantize(y)) for x, y in zip(a["native_arguments"][:3], old + [margin])]
        encoded_changes += sum(x != 0 for x in diffs)
        max_encoded_change = max(max_encoded_change, max(diffs))
    image_error = float(np.max(np.abs(np.array(actual["image"], dtype=np.float64) - expected["image"])))
    return {"discrete_mismatches": discrete_mismatches, "maximum_score_error": score_error,
            "maximum_image_error": image_error, "fresh_float_action_mismatches": fresh_float_mismatches,
            "archived_action_mismatches": archived_action_mismatches,
            "encoded_score_coordinates_changed": encoded_changes,
            "maximum_encoded_score_change": max_encoded_change}


def score_completed(records, truth):
    """Target-dependent evaluation only; no action, head, or refiner is called."""
    image = np.asarray([r["image"] for r in records], dtype=np.float64)
    target = truth["target"].astype(np.float64)
    weight = 1 + 3 * target
    mse = ((image - target) ** 2 * weight).sum(-1) / weight.sum(-1)
    correct = np.asarray([r["token"] for r in records]) == truth["label"]
    cost = np.asarray([r["macs"] for r in records])
    utility = correct * (1 - mse) - (0.05 / 10000.0) * cost
    return utility, {"utility": float(utility.mean()), "accuracy": float(correct.mean()),
                     "pixel_error": float(mse.mean()), "macs": float(cost.mean())}


def run(bundle, results, output, source):
    root = Path(__file__).resolve().parent
    started = time.perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    model = frozen_model(source)
    policy_path = results / "policies.json"
    seal = json.loads((results / "SELECTION_FIXED_BEFORE_TEST.json").read_text())
    if digest(policy_path) != POLICY_SHA or seal["policies_sha256"] != POLICY_SHA:
        raise ValueError("The selected V2 policy seal changed")
    if digest(results / "training_split.json") != seal["training_split_sha256"]:
        raise ValueError("The training split seal changed")
    choices = json.loads(policy_path.read_text())
    input_path = bundle / "data/test_inputs.npz"
    if digest(input_path) != INPUT_SHA:
        raise ValueError("Observed test input identity differs from the fixed V2 data")
    inputs = arrays(input_path)
    if set(inputs) != {"x", "id"} or len(inputs["id"]) != 360 or len(np.unique(inputs["id"])) != 360:
        raise ValueError("Unexpected target-blind input schema or population")
    generated, checkpoints, timings = {}, {}, {}
    gate = NativeGate(root)
    try:
        for seed in SEEDS:
            selected = choices[str(seed)]
            checkpoint = bundle / f"run/training/seed_{seed}/joint.npz"
            checkpoints[str(seed)] = digest(checkpoint)
            if checkpoints[str(seed)] != selected["checkpoint_sha256"]:
                raise ValueError("The generator differs from the sealed checkpoint")
            weights = model.load_weights(checkpoint)
            records = []
            began = time.perf_counter()
            for i, sample_id in enumerate(inputs["id"]):
                rng = np.random.default_rng(np.random.SeedSequence([20261223, seed, int(sample_id), 0]))
                record = rollout(model, weights, inputs["x"][i], selected["policies"]["100"], rng, gate)
                record["id"] = int(sample_id)
                records.append(record)
            timings[str(seed)] = time.perf_counter() - began
            generated[str(seed)] = records
    finally:
        gate.close()
    write(output / "native_generated.json", generated)
    generation_sha = digest(output / "native_generated.json")
    write(output / "GENERATION_SEALED_BEFORE_REFERENCE_AND_TARGETS.json", {
        "generated_sha256": generation_sha, "policy_sha256": POLICY_SHA,
        "observed_inputs_sha256": INPUT_SHA, "checkpoint_sha256": checkpoints,
        "native_sha256": NATIVE_SHA, "source_sha256": SOURCE_SHA,
        "generation_complete": True, "reference_traces_read": False, "targets_read": False})
    # These are the first accesses to archived paths and clean targets.
    references, comparisons, reference_hashes = {}, {}, {}
    for seed in SEEDS:
        key = str(seed)
        path = results / f"rollouts_{seed}.json"
        reference_hashes[path.name] = digest(path)
        records = json.loads(path.read_text())["dynamic"]
        if [r["id"] for r in records] != inputs["id"].tolist():
            raise ValueError("Reference identity or ordering mismatch")
        references[key] = records
        comparisons[key] = [compare(a, b, float(choices[key]["policies"]["100"]["margin"]))
                            for a, b in zip(generated[key], records)]
    target_path = bundle / "data/test_targets.npz"
    if digest(target_path) != TARGET_SHA:
        raise ValueError("Scoring target identity changed")
    truth = arrays(target_path)
    if not np.array_equal(inputs["id"], truth["id"]):
        raise ValueError("Scoring target identities differ")
    summaries, all_checks = {}, [c for rows in comparisons.values() for c in rows]
    result_summary = json.loads((results / "results.json").read_text())
    for seed in SEEDS:
        key = str(seed)
        actual_u, actual_score = score_completed(generated[key], truth)
        original_u, original_score = score_completed(references[key], truth)
        summaries[key] = {"native_generated": actual_score, "reference_rescored_float64": original_score,
            "maximum_per_image_utility_difference": float(np.max(np.abs(actual_u - original_u))),
            "reference_rescore_vs_original_report_utility_difference": original_score["utility"] -
                result_summary["seeds"][key]["sampled_dynamic"]["utility"],
            "routes": dict(Counter(r["route"] or "STOP" for r in generated[key])),
            "actual_refiner_calls": dict(Counter(a for r in generated[key] for a in r["executed_refiners"]))}
    maxima = {name: max(c.get(name, float("inf")) for c in all_checks) for name in
              ("maximum_score_error", "maximum_image_error", "maximum_encoded_score_change")}
    counts = {name: sum(c.get(name, 1) for c in all_checks) for name in
              ("discrete_mismatches", "fresh_float_action_mismatches", "archived_action_mismatches",
               "encoded_score_coordinates_changed")}
    passed = (counts["discrete_mismatches"] == counts["fresh_float_action_mismatches"] ==
              counts["archived_action_mismatches"] == 0 and maxima["maximum_image_error"] <= TOLERANCE["image"]
              and maxima["maximum_score_error"] <= TOLERANCE["score"]
              and all(s["maximum_per_image_utility_difference"] <= TOLERANCE["utility"] for s in summaries.values()))
    if any(digest(source / n) != h for n, h in SOURCE_SHA.items()):
        raise RuntimeError("Frozen source changed during execution")
    receipt = {"schema": "hepta.ndu.hia-gate.live-generator.v1", "status": "passed" if passed else "failed",
        "reference_commit": REFERENCE_COMMIT, "policy_sha256": POLICY_SHA,
        "native_sha256": NATIVE_SHA, "core_sha256": CORE_SHA,
        "verification_sha256": digest(root / "verification.json"),
        "script_sha256": digest(Path(__file__)), "adapter_sha256": ADAPTER_SHA,
        "frozen_source_sha256": SOURCE_SHA, "checkpoint_sha256": checkpoints,
        "observed_inputs_sha256": INPUT_SHA, "scoring_targets_sha256": TARGET_SHA,
        "reference_trace_sha256": reference_hashes, "generated_sha256": generation_sha,
        "seal_sha256": digest(output / "GENERATION_SEALED_BEFORE_REFERENCE_AND_TARGETS.json"),
        "python": platform.python_version(), "numpy": np.__version__, "target": "Linux x86-64 SysV",
        "rollout_count": 1080, "native_decision_calls": gate.calls,
        "actions_chosen_by_native_before_refiner_execution": True,
        "generation_sealed_before_reference_and_targets_read": True,
        "targets_read_by_rollout": False, "floating_heads_and_generator": "frozen NumPy",
        "neural_heads_executed_in_hia": False, "generator_updated": False,
        "budget": 18000, "maximum_actual_macs": max(r["macs"] for rows in generated.values() for r in rows),
        "maximum_observed_quantization_error": gate.max_quantization_error,
        "quantization_error_bound": 0.5 / SCALE, "comparison_tolerances": TOLERANCE,
        "comparison": dict(counts, **maxima), "seeds": summaries,
        "timing_seconds": {"native_library_load": gate.load_ns / 1e9,
            "quantization_and_argument_preparation": gate.quantization_ns / 1e9,
            "ctypes_native_calls": gate.ffi_ns / 1e9, "generation_by_seed": timings,
            "complete_run_including_artifacts_comparison_scoring": time.perf_counter() - started},
        "timing_scope": "Instrumented local calls; includes Python/FFI/timer overhead; no speedup conclusion or paired benchmark",
        "performance_speedup_claimed": False, "service_slot_adopted": False}
    write(output / "comparison_rows.json", comparisons)
    write(output / "receipt.json", receipt)
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    result = run(args.bundle, args.results, args.output, args.source)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    if result["status"] != "passed":
        raise SystemExit("Native-controlled generator differs from the fixed V2 reference")
