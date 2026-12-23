"""One-time immutable policy preparation; shared NumPy/native generation."""
import ctypes
import hashlib
import importlib.util
import json
import platform
import tempfile
from pathlib import Path
from types import MappingProxyType
import numpy as np
ACTIONS = ("", "T", "I")
def immutable_float64(value, shape):
    array = np.asarray(value, dtype=np.float64)
    if array.shape != shape or not np.isfinite(array).all():
        raise ValueError("Invalid frozen coefficient array")
    result = np.frombuffer(array.tobytes(order="C"), dtype=np.float64).reshape(shape)
    if result.flags.writeable or result.tobytes() != array.tobytes(order="C"):
        raise AssertionError("Coefficient identity or immutability failed")
    return result
def prepare_policy(policy):
    width, margin = int(policy["width"]), float(policy["margin"])
    if width != 100 or not np.isfinite(margin):
        raise ValueError("The benchmark is fixed to V2 width100")
    result = dict(width=width, margin=margin)
    for name, outputs in (("root", 2), ("after_t", 1), ("after_i", 1)):
        result[name] = MappingProxyType({
            "weight": immutable_float64(policy[name]["weight"], (10, width, outputs)),
            "bias": immutable_float64(policy[name]["bias"], (10, outputs))})
    return MappingProxyType(result)
def encode_native(adapter, scores, margin, remaining, state, width):
    st, si = ((float(scores[0]), float(scores[1])) if state == 0 else
              (margin, float(scores[0])) if state == 1 else (float(scores[0]), margin))
    if not 0 <= remaining <= 18000:
        raise ValueError("Invalid remaining budget")
    return (adapter.quantize(st), adapter.quantize(si), adapter.quantize(margin),
            int(remaining), int(state), int(width))
class FastNativeGate:
    """Fixed image; no oracle, counter or inner timer in the timed decide."""
    def __init__(self, root, expected):
        root = Path(root)
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            raise RuntimeError("The fixed gate requires Linux x86-64")
        for name, digest in expected.items():
            if hashlib.sha256((root/name).read_bytes()).hexdigest() != digest:
                raise ValueError("Frozen HIA identity differs: " + name)
        proof = json.loads((root/"verification.json").read_text())
        checks = {item["claim"]: item for item in proof["checks"]}
        if set(checks) != {"core_admission", "encoding_check", "lowering_refinement"}:
            raise ValueError("Missing HIA verification claim")
        if any(item["status"] != "proved" for item in checks.values()):
            raise ValueError("HIA verification did not prove the image")
        refinement = checks["lowering_refinement"]
        if (refinement["checker"]["method"] != "independent_safe_core_machine_validation"
                or refinement["subject"]["native_artifact"]["sha256"] != expected["gate.so"]
                or refinement["subject"]["candidate_core_sha256"] != expected["gate.core.json"]):
            raise ValueError("HIA proof subject differs")
        spec = importlib.util.spec_from_file_location("bench_fixed_hia_adapter", root/"adapter.py")
        self.adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.adapter)
        self.temp = tempfile.TemporaryDirectory(prefix="ndu-bench-hia-")
        self.image_path = Path(self.temp.name)/"gate.so"
        self.image_path.write_bytes((root/"gate.so").read_bytes())
        self.image_path.chmod(0o500)
        self.image_sha256 = expected["gate.so"]
        self.library = ctypes.CDLL(str(self.image_path))
        self.choose = self.library.choose
        self.choose.argtypes = [ctypes.c_uint32]*6
        self.choose.restype = ctypes.c_uint32
    def decide(self, scores, margin, remaining, state, width):
        arguments = encode_native(self.adapter, scores, margin, remaining, state, width)
        action = int(self.choose(*arguments))
        if action not in (0, 1, 2):
            raise ArithmeticError("Native gate returned an invalid action")
        return action
    def audit(self, record, policy):
        """Called only after the benchmark's common outer timer has stopped."""
        arguments, mismatches, changes, max_error = [], 0, 0, 0.0
        state, margin, width = 0, policy["margin"], policy["width"]
        for entry in record["trace"]:
            remaining = 18000-entry["spent_before"]-entry["controller_macs"]
            args = encode_native(self.adapter, entry["scores"], margin, remaining, state, width)
            observed = ("STOP", "T", "I").index(entry["action"])
            mismatches += observed != self.adapter.integer_reference(*args)
            available = (1, 2) if state == 0 else ((2,) if state == 1 else (1,))
            index = int(np.argmax(entry["scores"]))
            floating = available[index] if entry["scores"][index] > margin else 0
            changes += observed != floating
            values = ([*entry["scores"], margin] if state == 0 else
                      [margin, entry["scores"][0], margin] if state == 1 else
                      [entry["scores"][0], margin, margin])
            max_error = max(max_error, max(abs((encoded-self.adapter.OFFSET)/self.adapter.SCALE-value)
                                          for encoded, value in zip(args[:3], values)))
            arguments.append(args)
            state = observed if state == 0 else 3
        return dict(integer_mismatches=mismatches, quantized_float_action_changes=changes,
                    max_quantization_error=max_error, arguments=arguments)
    def close(self):
        if hashlib.sha256(self.image_path.read_bytes()).hexdigest() != self.image_sha256:
            raise RuntimeError("Native image changed during benchmark")
        self.temp.cleanup()
def rollout(model, weights, x1, policy, rng, gate=None):
    """Shared arithmetic, trace and budget checks; only choice differs."""
    x1 = np.asarray(x1, dtype=np.float32)
    if x1.shape == (128,):
        x1 = x1[None, :]
    if x1.shape != (1, 128):
        raise ValueError("Rollout requires exactly one observed input")
    width, margin = policy["width"], policy["margin"]
    h, tl, il = model._draft(weights, x1)
    h, tl, il = h[0], tl[0], il[0]
    probabilities = model._softmax(tl).astype(np.float64)
    probabilities /= probabilities.sum()
    token = int(rng.choice(10, p=probabilities))
    spent, route, trace = model.BASE_MACS, "", []
    while len(route) < 2:
        context = model._context(h, token, model._sigmoid(il))
        before = spent
        name = {"": "root", "T": "after_t", "I": "after_i"}[route]
        state = {"": 0, "T": 1, "I": 2}[route]
        features = np.concatenate((context, model._softmax(tl)))
        weight, bias = policy[name]["weight"][token], policy[name]["bias"][token]
        scores = features @ weight + bias
        spent += width*(2 if not route else 1)
        available = ("T", "I") if not route else (("I",) if route == "T" else ("T",))
        if gate is None:
            index = int(np.argmax(scores))
            action = available[index] if scores[index] > margin else ""
        else:
            action = ACTIONS[gate.decide(scores, margin, model.BUDGET-spent, state, width)]
        cost = model.TEXT_MACS if action == "T" else model.IMAGE_MACS if action == "I" else 0
        reserve = width if action and not route else 0
        if (action and action not in available) or spent+cost+reserve > model.BUDGET:
            raise ValueError("Chosen action violates reserved state/budget")
        trace.append({"token": token, "action": action or "STOP", "spent_before": before,
                      "controller_macs": spent-before, "scores": scores.tolist()})
        if not action:
            break
        if action == "T":
            tl = tl + model._refine(weights, "text_refiner", context)
            probabilities = model._softmax(tl).astype(np.float64)
            probabilities /= probabilities.sum()
            token = int(rng.choice(10, p=probabilities))
        else:
            il = il + model._refine(weights, "image_refiner", context)
        spent += cost
        route += action
    return {"route": route, "token": token, "image": model._sigmoid(il), "macs": spent,
            "trace": trace, "forced_stop": len(route) == 2}
