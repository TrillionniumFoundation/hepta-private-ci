"""Read-only independent row-wise objective/gradient and transcript checks."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np


def independent_value_gradient(b, data, mu):
    loss, grad = mu * float(np.sum(b * b)) / 2, mu * b.copy()
    for prefix in ("", "anchor_"):
        features, base, weights = data[prefix + "phi"], data[prefix + "base"], data[prefix + "weights"]
        for index, (phi, z0, weight) in enumerate(zip(features, base, weights)):
            z = z0 + b @ phi
            shifted = z - float(max(z))
            probability = np.array([math.exp(float(v)) for v in shifted])
            denominator = math.fsum(float(v) for v in probability)
            probability /= denominator
            logp = shifted - math.log(denominator)
            if prefix:
                target = data["anchor_probs"][index]
                terms = [float(q) * (math.log(float(q)) - float(p)) for q, p in zip(target, logp) if q > 0]
                loss += float(weight) * math.fsum(terms)
            else:
                target = np.zeros(len(z))
                target[int(data["labels"][index])] = 1
                loss -= float(weight) * float(logp[int(data["labels"][index])])
            grad += float(weight) * np.outer(probability - target, phi)
    return loss, grad


def encoded_frame_bytes(meta, shape=None):
    """Reconstruct canonical frame length without importing the wire encoder."""
    record = {"meta": meta}
    if shape is not None:
        count = math.prod(shape) * 8
        record["array"] = {"shape": list(shape), "f64le": "A" * (4 * ((count + 2) // 3))}
    return 4 + len(json.dumps(record, separators=(",", ":"), allow_nan=False).encode())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run_directory")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    root, destination = Path(args.run_directory), Path(args.out)
    if destination.exists():
        raise ValueError("OUTPUT_ALREADY_EXISTS")
    checks, failures = {}, []

    def check(name, value):
        checks[name] = bool(value)
        if not value:
            failures.append(name)

    original = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir() if p.is_file()}
    manifest = json.loads((root / "MANIFEST.json").read_text())
    for name, identity in manifest.items():
        if Path(name).name != name or name in ("", ".", ".."):
            raise ValueError("INVALID_MANIFEST_PATH")
        raw = (root / name).read_bytes()
        check("manifest-bytes-" + name, len(raw) == identity["bytes"])
        check("manifest-hash-" + name, hashlib.sha256(raw).hexdigest() == identity["sha256"])
    check("manifest-complete", set(original) == set(manifest) | {"MANIFEST.json"})
    result = json.loads((root / "RESULTS.json").read_text())
    protocol = json.loads((root / "BOUND_PROTOCOL.json").read_text())
    check("protocol-exact", protocol == result["protocol"])
    registered_raw = Path(__file__).with_name("PROTOCOL.json").read_bytes()
    registered = json.loads(registered_raw)
    check("registered-protocol-schema",
          registered.get("schema") == "pft.persistent-owner.registered-design.0bf8.v1")
    check("registered-protocol-identity",
          protocol.get("registered_protocol_sha256") == hashlib.sha256(registered_raw).hexdigest())
    source_names = ("run.py", "owner_core.py")
    check("source-key-set", set(protocol["source"]) == set(source_names))
    for name in source_names:
        check("source-identity-" + name,
              hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
              == protocol["source"].get(name))
    binding_names = ("schema", "input_sha", "mu", "owners", "steps", "source",
                     "registered_protocol_sha256")
    binding = {name: protocol[name] for name in binding_names}
    model_id = hashlib.sha256(json.dumps(binding, sort_keys=True).encode()).hexdigest()
    check("model-binding-identity", protocol["model_id"] == model_id)
    for name, registered_name in (("mu", "mu"), ("owners", "owners"),
                                  ("steps", "iterations"), ("repeats", "repeats")):
        check("registered-" + name, protocol[name] == registered[registered_name])
    fixture = registered["default_data"]
    expected_shape = (fixture["softmax_classes"], fixture["features"])
    check("registered-fixture", protocol.get("fixture") is True)
    check("registered-single-host", protocol.get("same_host_only") is True)
    check("registered-shape", tuple(protocol["shape"]) == expected_shape)
    check("registered-training-rows", protocol["rows"] == fixture["training_rows"])
    check("registered-anchor-rows", protocol["anchor_rows"] == fixture["anchor_rows"])
    check("registered-thread-request",
          protocol["blas_threads_requested"] == registered["blas_threads_requested"])
    check("registered-arms", registered["arms"] == ["central", "restart", "persistent"])
    expected_order = [{"mode": mode, "repeat": repeat}
                      for repeat, modes in enumerate(registered["order"]) for mode in modes]
    check("registered-arm-order", [{"mode": row["mode"], "repeat": row["repeat"]}
                                   for row in result["records"]] == expected_order)
    with np.load(root / "DATA.npz", allow_pickle=False) as z:
        data = {key: z[key] for key in z.files}
    with np.load(root / "TRAJECTORIES.npz", allow_pickle=False) as z:
        paths = {key: z[key] for key in z.files}
    mu, count = registered["mu"], registered["owners"]
    steps, repeats = registered["iterations"], registered["repeats"]
    check("positive-mu", math.isfinite(mu) and mu > 0)
    check("normalized-training-weights",
          abs(math.fsum(data["weights"]) - fixture["training_weight_sum"]) < 1e-13)
    check("registered-anchor-weight-sum",
          abs(math.fsum(data["anchor_weights"]) - fixture["anchor_weight_sum"]) < 1e-13)
    check("data-training-rows", len(data["phi"]) == fixture["training_rows"])
    check("data-anchor-rows", len(data["anchor_phi"]) == fixture["anchor_rows"])
    for prefix in ("", "anchor_"):
        check(prefix + "finite-nonnegative-weights",
              np.isfinite(data[prefix + "weights"]).all()
              and np.all(data[prefix + "weights"] >= 0))
        check(prefix + "registered-feature-norm",
              all(math.fsum(float(v) * float(v) for v in row)
                  <= fixture["feature_norm_at_most"] ** 2 + 1e-13
                  for row in data[prefix + "phi"]))
    training_curvature = math.fsum(
        float(weight) * math.fsum(float(v) * float(v) for v in row)
        for weight, row in zip(data["weights"], data["phi"]))
    anchor_curvature = math.fsum(
        float(weight) * math.fsum(float(v) * float(v) for v in row)
        for weight, row in zip(data["anchor_weights"], data["anchor_phi"]))
    lipschitz = mu + 0.5 * (training_curvature + anchor_curvature)
    step = 1 / lipschitz
    check("independent-lipschitz",
          math.isclose(protocol["lipschitz_upper"], lipschitz, rel_tol=1e-13, abs_tol=1e-14))
    check("independent-step",
          math.isclose(protocol["step"], step, rel_tol=1e-13, abs_tol=1e-14))
    check("input-bound", hashlib.sha256((root / "DATA.npz").read_bytes()).hexdigest() == protocol["input_sha"])
    names = {mode + "_" + str(r) for r in range(repeats) for mode in ("central", "restart", "persistent")}
    check("all-arms-retained", set(paths) == names)
    check("all-records-retained", len(result["records"]) == len(names))
    check("each-record-once", {r["mode"] + "_" + str(r["repeat"]) for r in result["records"]} == names)
    for owner in range(count):
        with np.load(root / ("shard_" + str(owner) + ".npz"), allow_pickle=False) as z:
            check("shard-keys-" + str(owner), set(z.files) == set(data))
            for key in data:
                check("shard-" + str(owner) + "-" + key, np.array_equal(z[key], data[key][owner::count]))
    max_step_error, max_loss_error, max_gradient_error = 0., 0., 0.
    recomputed = {}
    for record in result["records"]:
        name = record["mode"] + "_" + str(record["repeat"])
        trajectory = paths[name]
        check(name + "-shape", trajectory.shape == (steps + 1, *expected_shape))
        check(name + "-zero-initial", np.array_equal(trajectory[0], np.zeros(expected_shape)))
        prior_loss = float("inf")
        for iteration, b in enumerate(trajectory):
            loss, gradient = independent_value_gradient(b, data, mu)
            check(name + "-descent-" + str(iteration), loss <= prior_loss + 3e-12)
            prior_loss = loss
            if iteration + 1 < len(trajectory):
                error = float(np.max(np.abs(trajectory[iteration + 1] - (b - step * gradient))))
                max_step_error = max(max_step_error, error)
                check(name + "-step-" + str(iteration), error <= 1e-11)
        grad_norm = float(np.linalg.norm(gradient))
        max_loss_error = max(max_loss_error, abs(loss - record["final_objective"]))
        max_gradient_error = max(max_gradient_error, abs(grad_norm - record["gradient_norm"]))
        check(name + "-final-objective", abs(loss - record["final_objective"]) <= 1e-11)
        check(name + "-stationarity", grad_norm <= 1e-6)
        check(name + "-residual-agrees", abs(grad_norm - record["gradient_norm"]) <= 1e-11)
        diagnostic = grad_norm ** 2 / (2 * mu)
        recorded_norm, recorded_gap = record["gradient_norm"], record["stationarity_gap_diagnostic"]
        check(name + "-stationarity-gap-formula",
              math.isfinite(recorded_gap) and recorded_gap >= 0
              and math.isclose(recorded_gap, recorded_norm ** 2 / (2 * mu),
                               rel_tol=1e-12, abs_tol=1e-30))
        gap_slack = (grad_norm + abs(recorded_norm)) * 1e-11 / (2 * mu) + 1e-30
        check(name + "-independent-stationarity-gap", abs(recorded_gap - diagnostic) <= gap_slack)
        expected = 0 if record["mode"] == "central" else count * (steps if record["mode"] == "restart" else 1)
        check(name + "-starts", record["process_starts"] == expected)
        check(name + "-ipc", record["request_bytes"] == record["response_bytes"] == 0 if expected == 0 else record["request_bytes"] > 0 and record["response_bytes"] > 0)
        check(name + "-finite-timing", all(np.isfinite(record[k]) and record[k] >= 0 for k in ("full_wall", "total_cpu", "startup_wall", "shutdown_wall", "iteration_wall")))
        check(name + "-trajectory-equivalence", np.max(np.abs(trajectory - paths["central_0"])) <= 1e-11)
        recomputed[name] = {"objective": loss, "gradient_norm": grad_norm,
                            "stationarity_gap_diagnostic": diagnostic}
    expected_probe_keys = {"exact_repeat_cached_once", "rejections_preserve_round_and_calls",
                           "missing_owner", "duplicate_owner", "stale_result"}
    expected_probe_keys.update("request_rejection_" + str(i) for i in range(5))
    check("protocol-probe-exact-key-set", set(result["protocol_probe"]) == expected_probe_keys)
    for key in sorted(expected_probe_keys):
        check("recorded-protocol-probe-" + key, result["protocol_probe"].get(key) is True)
    probe = result["protocol_probe_receipts"]
    common = {"owner": 0, "model_id": model_id, "session": "protocol-probe"}
    ready = probe["ready_meta"]
    check("probe-process-starts", probe["process_starts"] == 1)
    check("probe-worker-exit", probe["worker_exit_code"] == 0)
    check("probe-ready-identity", ready.get("status") == "ready"
          and all(ready.get(key) == value for key, value in common.items()))
    check("probe-ready-shard", ready.get("shard_sha")
          == hashlib.sha256((root / "shard_0.npz").read_bytes()).hexdigest())
    check("probe-ready-pid", type(ready.get("pid")) is int and ready["pid"] > 0)
    check("probe-ready-byte-count", probe["ready_response_bytes"] == encoded_frame_bytes(ready))
    check("probe-stop-byte-count",
          probe["stop_request_bytes"] == encoded_frame_bytes({**common, "command": "stop"}))
    exchanges = probe["exchanges"]
    exchange_names = ["first", "exact_repeat"] + ["request_rejection_" + str(i) for i in range(5)] + ["next_round"]
    check("probe-exchange-sequence", [entry["name"] for entry in exchanges] == exchange_names)
    zero = np.zeros(expected_shape, dtype="<f8")
    zero_sha = hashlib.sha256(zero.tobytes()).hexdigest()
    changed_sha = hashlib.sha256((zero + .01).tobytes()).hexdigest()
    requests = [
        {"command": "evaluate", "round": 0},
        {"command": "evaluate", "round": 0},
        {"command": "evaluate", "round": 0},
        {"command": "evaluate", "round": 2},
        {"command": "evaluate", "round": 1, "model_id": "wrong-version"},
        {"command": "evaluate", "round": 1, "session": "old-session"},
        {"command": "unknown", "round": 1},
        {"command": "evaluate", "round": 1},
    ]
    rejection_reasons = ("ROUND_CONFLICT", "ROUND_ORDER", "IDENTITY_MISMATCH",
                         "IDENTITY_MISMATCH", "BAD_COMMAND")
    for index, (entry, fields) in enumerate(zip(exchanges, requests)):
        name = "probe-exchange-" + str(index)
        request, response = entry["request_meta"], entry["response_meta"]
        check(name + "-request-identity", request == {**common, **fields})
        check(name + "-request-payload", entry["request_parameter"] == {
            "shape": list(expected_shape), "bytes": zero.nbytes,
            "sha256": changed_sha if index == 2 else zero_sha})
        check(name + "-response-identity",
              all(response.get(key) == value for key, value in common.items()))
        check(name + "-request-frame-bytes",
              entry["request_frame_bytes"] == encoded_frame_bytes(request, expected_shape))
        if 2 <= index <= 6:
            check(name + "-rejection", response.get("status") == "rejected"
                  and response.get("reason") == rejection_reasons[index - 2]
                  and entry["response_array"] is None)
            response_shape = None
        else:
            check(name + "-accepted-state", response.get("status") == "ok"
                  and response.get("round") == (1 if index == 7 else 0)
                  and response.get("input_sha") == zero_sha
                  and response.get("compute_calls") == (2 if index == 7 else 1)
                  and response.get("cached") is (index == 1))
            array = entry["response_array"]
            check(name + "-response-array-shape", array["shape"] == list(expected_shape)
                  and array["bytes"] == zero.nbytes)
            check(name + "-response-numerics",
                  all(math.isfinite(response[key]) and response[key] >= 0 for key in ("wall", "cpu"))
                  and math.isfinite(response["loss"]))
            response_shape = expected_shape
        check(name + "-response-frame-bytes",
              entry["response_frame_bytes"] == encoded_frame_bytes(response, response_shape))
        check(name + "-finite-round-trip",
              math.isfinite(entry["round_trip_wall"]) and entry["round_trip_wall"] >= 0)
    first, duplicate = exchanges[0], exchanges[1]
    check("probe-cached-response-array-identity", first["response_array"] == duplicate["response_array"])
    check("probe-cached-response-meta-identity",
          {key: value for key, value in first["response_meta"].items() if key != "cached"}
          == {key: value for key, value in duplicate["response_meta"].items() if key != "cached"})
    check("probe-request-byte-sum", probe["request_bytes"] == probe["stop_request_bytes"]
          + sum(entry["request_frame_bytes"] for entry in exchanges))
    check("probe-response-byte-sum", probe["response_bytes"] == probe["ready_response_bytes"]
          + sum(entry["response_frame_bytes"] for entry in exchanges))
    computed = [entry["response_meta"] for entry in exchanges
                if entry["response_meta"].get("status") == "ok"
                and entry["response_meta"].get("cached") is False]
    check("probe-compute-count", probe["computed_responses"] == len(computed) == 2)
    for suffix in ("wall", "cpu"):
        check("probe-compute-" + suffix,
              math.isclose(probe["worker_compute_" + suffix + "_sum"],
                           math.fsum(meta[suffix] for meta in computed),
                           rel_tol=1e-12, abs_tol=1e-12))
    check("probe-finite-timing",
          all(math.isfinite(probe[key]) and probe[key] >= 0
              for key in ("full_wall", "startup_wall", "shutdown_wall", "controller_cpu",
                          "child_cpu_full", "total_cpu", "worker_compute_wall_sum", "worker_compute_cpu_sum")))
    check("probe-cpu-sum", math.isclose(probe["total_cpu"],
          probe["controller_cpu"] + probe["child_cpu_full"], rel_tol=1e-12, abs_tol=1e-12))
    check("probe-timing-enclosure", probe["startup_wall"] + probe["shutdown_wall"]
          + math.fsum(entry["round_trip_wall"] for entry in exchanges) <= probe["full_wall"] + 1e-9)
    for name, digest in original.items():
        check("unchanged-" + name, hashlib.sha256((root / name).read_bytes()).hexdigest() == digest)
    output = {"schema": "pft.persistent-owner.independent.v1", "completed": True,
              "checks": len(checks), "failed": failures, "all_passed": not failures,
              "maximum_step_error": max_step_error, "maximum_objective_error": max_loss_error,
              "maximum_gradient_norm_error": max_gradient_error, "recomputed": recomputed,
              "registered_protocol_sha256": hashlib.sha256(registered_raw).hexdigest(),
              "independent_lipschitz_upper": lipschitz, "independent_step": step,
              "scope": "independent scalar-row objective/gradient, registered protocol/source identity, curvature step, all saved iterates and probe receipt/byte-count consistency; live process identity, clocks and IPC counts remain retained observations, not independently reexecuted; synthetic single-host scope remains",
              "model_calls": 0, "sample_draws": 0, "original_files_modified": False}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({"checks": len(checks), "all_passed": not failures}))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
