"""First qualification of the cost harness; no loss/target/selection computation."""
import hashlib
import json
import struct
import numpy as np
from cost_models import words


class Checks:
    def __init__(self):
        self.errors, self.failures = {}, []

    def equal(self, name, expected, actual):
        if expected != actual or type(expected) is not type(actual):
            self.failures.append({"field": name, "kind": "exact mismatch"})

    def close(self, name, expected, actual):
        a, b = np.asarray(expected, dtype=np.float64), np.asarray(actual, dtype=np.float64)
        if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
            self.failures.append({"field": name, "kind": "nonfinite or shape mismatch"})
            return
        scaled = float(np.max(np.abs(a-b)/np.maximum(1., np.maximum(np.abs(a), np.abs(b))))) if a.size else 0.
        self.errors[name] = {"coordinates": int(a.size), "maximum_scaled": scaled}
        if scaled > 1e-10:
            self.failures.append({"field": name, "kind": "scaled tolerance exceeded", "maximum_scaled": scaled})

    def pixels(self, name, expected, actual):
        a, b = np.asarray(expected), np.asarray(actual)
        if a.shape != b.shape or not np.array_equal(a, b):
            self.failures.append({"field": name, "kind": "pixel mismatch"})


def native_results(path, panel, mode):
    name = panel.split("_")[0]
    index = 0 if name == "cold" else 1
    result, initial = {}, {}
    count = 0
    with path.open() as stream:
        for line in stream:
            record = json.loads(line)
            if record["case_id"] != count or record["phase"] != "qualify":
                raise ValueError("Native qualification must be complete and in case order")
            count += 1
            if record["model"] == index:
                if record["mode"] == mode:
                    result[record["row"]] = record["result"]
                if record["mode"] == 2:
                    initial[record["row"]] = record["result"]
    if count != 2560 or set(result) != set(range(256)) or set(initial) != set(range(256)):
        raise ValueError("Native reference matrix is incomplete")
    return result, initial


def compare(model, row, result, trace, native, initial):
    check, arrays, margins = Checks(), {}, {}
    if model["kind"] == "direct":
        reference = model["references"]
        for name, actual in (("outputs", result["outputs"][0]), ("encoded", result["encoded"][0]),
                             ("features", result["features"][0]), ("probability", result["token_probabilities"][0])):
            check.close(name, reference[name][row].reshape(-1), actual.reshape(-1))
            arrays[name] = actual.copy()
        check.pixels("image_u8", reference["image_u8"][row], result["image_u8"][0])
        request = model["requests"][row]
        expected_token = int(np.minimum((request["token"][0] >= np.cumsum(reference["probability"][row])).sum(), 9))
        check.equal("token_from_retained_law", expected_token, int(result["sampled_tokens"][0]))
        arrays["image_u8"] = result["image_u8"][0].copy()
        return check, arrays, margins
    support, q = model["support"], model["q"]
    request = model["requests"][row]
    generation = int(result["generations"][0])
    calls = int(result["controller_calls"][0])
    fee = int(result["charged_work"][0])
    expected = {"binding": model["binding"], "mode": model["mode"], "authority": "deny_all",
                "source_digest": request["raw"][12:44].hex(),
                "request_digest": hashlib.sha256(request["raw"]).hexdigest(),
                "input_digest": hashlib.sha256(b"hepta.hcsn.qvi.observed-checkerboard.v1" + words(request["observed"][0])).hexdigest(),
                "route": result["routes"][0, :generation].tolist(), "executed_ticks": 16*generation,
                "inner_base_charged_units": 3+16*generation, "charged_units": fee,
                "remaining_units": 38-fee, "controller_calls": calls,
                "initialization_calls": 1, "paired_head_calls": 1,
                "sampled_token": int(result["sampled_tokens"][0])}
    for name, value in expected.items():
        check.equal(name, value, native[name])
    for key, value in {"initial_calls": 1, "tick_calls": 16*generation,
                       "head_calls": 1, "actor_calls": calls}.items():
        check.equal("actual_reference_" + key, value, trace[key])
    values = {"encoded": trace["encoded"], "state": result["terminal_state"][0],
              "boundary_features": 2*(result["terminal_state"][0, :8]-q.LOW)/q.SPAN-1,
              "logits": result["outputs"][0], "token_probabilities": result["token_probabilities"][0],
              "image": result["continuous_images"][0], "event_count": trace["events"],
              "maximum_mass_error": np.asarray(result["maximum_mass_error"])}
    for name, value in values.items():
        actual = support.state_flat(native[name]) if name == "state" else native[name]
        check.close(name, value, actual)
        arrays[name] = np.asarray(value).copy()
    native_initial = support.state_flat(initial["state"])
    check.close("initial400", trace["initial"], native_initial)
    check.equal("same_initial_digest", initial["initial_state_digest"], native["initial_state_digest"])
    check.equal("native_initial_word_digest", hashlib.sha256(
        b"hepta.hcsn.qvi.initial-state-words.v1" + words(native_initial)).hexdigest(), native["initial_state_digest"])
    check.pixels("image_u8", result["image_u8"][0], native["image_u8"])
    check.equal("decision_count", calls, len(native["decisions"]))
    arrays.update(initial400=trace["initial"].copy(), image_u8=result["image_u8"][0].copy())
    for i, (decision, captured, actual) in enumerate(zip(result["decisions"], trace["decisions"], native["decisions"])):
        action, before = int(decision["actions"][0]), int(decision["budget_before_controller"][0])
        for key, value in {"generation": i, "action": action, "budget_before_controller": before,
                           "budget_after_action": before-1-(2 if action == 0 else 16),
                           "refinement_ticks": 0 if action == 0 else 16}.items():
            check.equal(f"decision{i}_{key}", value, actual[key])
        check.close(f"decision{i}_state", captured["state"], support.state_flat(actual["state_before"]))
        for source, destination in (("features", "actor_features"), ("logits", "logits"), ("probabilities", "probabilities")):
            check.close(f"decision{i}_{source}", captured[source], actual[destination])
        arrays.update({f"decision{i}_{key}": value.copy() for key, value in captured.items()})
        if model["mode"] == 0 and i < 2:
            margins[f"control{i}"] = support.cdf_record(captured["probabilities"], actual["probabilities"], float(request["controls"][0, i]))
    margins["token"] = support.cdf_record(result["token_probabilities"][0], native["token_probabilities"], float(request["token"][0]))
    return check, arrays, margins


def fingerprint(value):
    """Timing fields are excluded; every deterministic returned field is retained."""
    def convert(item):
        if isinstance(item, np.ndarray):
            return {"dtype": item.dtype.str, "shape": item.shape, "words": item.tobytes(order="C").hex()}
        if isinstance(item, np.generic):
            return convert(item.item())
        if isinstance(item, float):
            return {"f64le": struct.pack("<d", item).hex()}
        if isinstance(item, dict):
            return {key: convert(val) for key, val in item.items() if key != "wall_seconds"}
        if isinstance(item, (tuple, list)):
            return [convert(val) for val in item]
        return item
    raw = json.dumps(convert(value), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()
