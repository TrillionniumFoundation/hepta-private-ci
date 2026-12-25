"""Independent finite parity of HCSNC001 against original NPZ and lazy QVI.

No model/policy fitting, mode selection, labels or dataset rows. Action equality
is exact on these frozen inputs; this is not a global near-tie error guarantee.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

import infer_qvi_policy as inference
import joint_model as model
import qvi_batch as q
from visible_state import ActionCost, visible_batch

TOLERANCE = 2e-11


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def lazy_with_spies(parameters, mean, observed, critics):
    """Count actual reference calls, including zero-row head matmuls separately."""
    counts = {"qvi_step_calls": 0, "qvi_tick_rows": 0, "critic_choose_calls": 0,
              "head_matmul_invocations": 0, "head_nonempty_calls": 0, "head_rows": 0}
    original_step = q.step

    def step(*args, **kwargs):
        counts["qvi_step_calls"] += 1
        counts["qvi_tick_rows"] += len(args[1].boundary)
        return original_step(*args, **kwargs)

    class HeadWeights(np.ndarray):
        __array_priority__ = 1000

        def __rmatmul__(self, left):
            counts["head_matmul_invocations"] += 1
            counts["head_nonempty_calls"] += int(len(left) > 0)
            counts["head_rows"] += len(left)
            return np.asarray(left) @ np.asarray(self)

    class Critic:
        def __init__(self, original):
            self.original = original

        def choose(self, *args, **kwargs):
            counts["critic_choose_calls"] += 1
            return self.original.choose(*args, **kwargs)

    observed_parameters = dict(parameters, head_w=parameters["head_w"].view(HeadWeights))
    q.step = step
    try:
        result = inference.infer_dynamic(observed_parameters, mean, observed, [Critic(c) for c in critics])
    finally:
        q.step = original_step
    return result, counts


def verify_binary(policy_checkpoint, model_checkpoint, arm, directory):
    """Parse bytes independently; no exporter is called to construct expectations."""
    parameters, mean = inference.load_model(model_checkpoint, arm)
    model_blob = (directory / "model.hcsno").read_bytes()
    model_sha, policy_sha = sha(model_checkpoint.read_bytes()), sha(policy_checkpoint.read_bytes())
    assert len(model_blob) == 7176
    assert model_blob[:48] == b"HCSNO001" + struct.pack(">II", 1, int(arm == "conditioned")) + bytes.fromhex(model_sha)
    adapter = parameters.get("adapter", np.zeros((8, 6)))
    arrays = (mean, parameters["encoder_w"], parameters["encoder_b"], parameters["body"],
              adapter, parameters["head_w"], parameters["head_b"])
    assert model_blob[48:] == b"".join(np.asarray(a, dtype="<f8").tobytes() for a in arrays)
    blob = (directory / "policy.hcsnc").read_bytes()
    assert 160 <= len(blob) <= 65536 and blob[:8] == b"HCSNC001"
    version, ridge_index = struct.unpack(">II", blob[8:16])
    assert version == 1 and ridge_index in (0, 1, 2)
    assert blob[16:112] == bytes.fromhex(sha(model_blob) + model_sha + policy_sha)
    assert struct.unpack("<ddd", blob[112:136]) == (4., -.0355, 1.)
    assert struct.unpack(">II", blob[136:144]) == (71, 64)
    assert struct.unpack("<d", blob[144:152]) == (.0005,)
    assert struct.unpack(">II", blob[152:160]) == (1, 4)
    position, words, identities, targets = 160, 0, [], []
    with np.load(policy_checkpoint, allow_pickle=False) as data:
        assert float(data["ridge"]) == (0.1, 1., 10.)[ridge_index]
        for index, depth in enumerate(model.DEPTHS):
            d, actions, length = struct.unpack(">III", blob[position:position+12]); position += 12
            assert (d, actions) == (depth, 1 if index == 3 else 2) and 1 <= length <= 512
            target_bytes = blob[position:position+length]; position += length
            target = target_bytes.decode("utf-8")
            assert target == str(data[f"target_policy_id_d{depth}"].item())
            payload = b""
            for name, shape in (("center", (415,)), ("scale", (415,)), ("coefficients", (416, actions))):
                original = data[f"{name}_d{depth}"]
                assert original.shape == shape and original.dtype.kind == "f" and original.dtype.itemsize == 8
                size = original.size * 8
                raw = blob[position:position+size]; position += size
                assert raw == np.asarray(original, dtype="<f8").tobytes(), f"changed F64 words: {depth}/{name}"
                payload += raw; words += original.size
            targets.append(target); identities.append(sha(target_bytes + payload))
        for index, depth in enumerate(model.DEPTHS):
            child = identities[index+1] if index < 3 else "terminal-Emit"
            assert targets[index] == f"model:{model_sha};depth:{depth};ridge:{float(data['ridge'])};child:{child}"
    assert position == len(blob) and words == 6232
    manifest = json.loads((directory / "EXPORT_MANIFEST.json").read_text())
    assert (manifest["model_sha256"], manifest["policy_sha256"], manifest["policy_checkpoint_sha256"]) == (
        sha(model_blob), sha(blob), policy_sha)
    return parameters, mean, manifest, identities


def verify(model_checkpoint, arm, policy_checkpoint, directory, static_directory):
    p, mean, manifest, identities = verify_binary(policy_checkpoint, model_checkpoint, arm, directory)
    critics, policy_sha = inference.load_policy(policy_checkpoint, model_checkpoint)
    count, maximum, scaled_maximum, records = 0, 0., 0., []

    def compare(actual, expected, name):
        nonlocal count, maximum, scaled_maximum
        a, b = np.asarray(actual, dtype=np.float64), np.asarray(expected, dtype=np.float64)
        assert a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), name
        error = np.abs(a-b); scaled = error/(1+np.abs(b))
        count += a.size
        maximum = max(maximum, float(error.max()))
        scaled_maximum = max(scaled_maximum, float(scaled.max()))
        assert scaled.max() <= TOLERANCE, (name, float(scaled.max()), TOLERANCE)

    assert len(manifest["synthetic_requests"]) == 4
    assert {r["name"] for r in manifest["synthetic_requests"]} == {f"case{i:02d}.hcsni" for i in range(4)}
    for request in manifest["synthetic_requests"]:
        name = request["name"]
        raw = (directory / "requests" / name).read_bytes()
        assert len(raw) == 564 and raw[:12] == b"HCSNI001\x00\x00\x00\x00"
        assert sha(raw) == request["sha256"]
        pixels = np.frombuffer(raw, dtype="<f8", count=64, offset=44)
        uniform = struct.unpack("<d", raw[556:564])[0]
        native_path = directory / "native_outputs" / (Path(name).stem + ".json")
        native = json.loads(native_path.read_bytes())
        assert native["schema"] == "hepta.hcsn.qvi.control-native-probe.v1"
        assert native["profile"] == "hepta.hcsn.qvi.control.v1.HCSNC001.f64le.visible-415.eta-4.budget-71.emit-continue"
        assert native["authority"] == "deny_all" and native["model_f64_roundtrip"] and native["policy_f64_roundtrip"]
        assert (native["model_digest"], native["policy_digest"], native["policy_checkpoint_digest"]) == (
            manifest["model_sha256"], manifest["policy_sha256"], policy_sha)
        assert native["checkpoint_digest"] == sha(model_checkpoint.read_bytes())
        assert native["source_digest"] == raw[12:44].hex() and native["request_digest"] == sha(raw)
        assert native["input_digest"] == sha(b"hepta.hcsn.qvi.observed-checkerboard.v1" + raw[44:556])
        assert np.asarray(native["observed_pixels"], dtype="<f8").tobytes() == raw[44:556]
        assert native["unit_uniform"] == uniform
        lazy, spies = lazy_with_spies(p, mean, pixels[None], critics)
        depth, calls, work = (int(lazy[k][0]) for k in ("exit_depth", "controller_calls", "charged_work"))
        assert (native["exit_depth"], native["executed_ticks"], native["controller_calls"], native["charged_units"]) == (
            depth, depth, calls, work)
        assert work == 3+depth+calls <= 71 and native["head_projection_calls"] == 1
        assert lazy["qvi_tick_examples"] == depth and len(native["decisions"]) == calls
        assert (spies["qvi_tick_rows"], spies["critic_choose_calls"], spies["head_rows"], spies["head_nonempty_calls"]) == (
            depth, calls, 1, 1)
        assert spies["head_matmul_invocations"] == calls
        assert native["unit_price"] == .0005 and native["tariff_unit"] == "abstract_encoder_tick_controller_head"
        encoded = inference.input_features(p, pixels[None], mean)
        trace = q.rollout(p["body"], encoded, depth, adapter=p.get("adapter"))
        for index, decision in enumerate(native["decisions"]):
            d = model.DEPTHS[index]; remaining = 71-(1+d+index)
            visible = visible_batch(trace, d, remaining, encoded)[0]
            costs = [ActionCost("Emit", 2, 0)]
            if index < 3:
                costs.append(ActionCost("Continue", model.DEPTHS[index+1]-d, 3))
            chosen = critics[index].choose(visible, costs, 1)
            moments, values = critics[index].predict([visible])
            assert (decision["depth"], decision["action"], decision["charged_units"], decision["remaining_after"]) == (
                d, chosen.action, chosen.charged_units, chosen.remaining_after)
            assert decision["target_policy_id"] == critics[index].target_policy_id
            assert decision["critic_digest"] == identities[index]
            assert decision["legal_actions"] == [1+c.spend+c.reserve_after <= remaining for c in costs]
            compare(decision["visible_features"], visible.features(64, 71), name + " visible")
            compare(decision["moments"], moments[0], name + " moments")
            compare(decision["values"], values[0], name + " values")
        state = trace.state(depth)
        features = trace.features(depth)[0]
        logits = features @ p["head_w"] + p["head_b"]
        tokens, missing = model.probabilities(logits)
        image = pixels.copy(); image[model.MISSING] = missing
        image_u8 = np.rint(255*image).astype(np.uint8)
        total = sum((2*(tick.state.boundary[0, 4:]-q.LOW)/q.SPAN-1 for tick in trace.steps), np.zeros(4))
        events = sum((tick.events[0] for tick in trace.steps), np.zeros(8))
        for key in ("boundary", "active", "age", "escape"):
            compare(native["state"][key], getattr(state, key)[0], name + " " + key)
        for key, reference in (("encoded", encoded[0]), ("readout_sum", total),
                               ("features", features), ("logits", logits),
                               ("token_probabilities", tokens), ("image", image), ("event_count", events)):
            compare(native[key], reference, name + " " + key)
        compare(native["logits"], lazy["outputs"][0], name + " independent lazy head")
        assert (native["image_mode"], native["image_size"]) == ("L", [8, 8])
        assert np.array_equal(np.asarray(native["image_u8"], dtype=np.uint8), image_u8)
        assert np.array_equal(np.asarray(native["image"])[model.VISIBLE], pixels[model.VISIBLE])
        assert native["sampled_token"] == min(9, int(np.searchsorted(np.cumsum(tokens), uniform, side="right")))
        assert abs(sum(native["token_probabilities"])-1) <= 1e-13 and native["maximum_mass_error"] <= 1e-9
        # Previously executed static native output is a second, bit-level prefix oracle.
        # It contains no labels and is never used to select the dynamic action.
        static_path = static_directory / "native_outputs" / f"{Path(name).stem}_depth{depth:02d}.json"
        previous = json.loads(static_path.read_bytes())
        assert previous["model_digest"] == native["model_digest"]
        assert previous["source_digest"] == native["source_digest"]
        for key in ("initial_identity", "input_digest", "encoded", "state", "readout_sum", "features",
                    "logits", "token_probabilities", "image", "image_u8", "event_count", "maximum_mass_error"):
            assert native[key] == previous[key], (name, "static native prefix changed", key)
        records.append({"request": name, "request_sha256": sha(raw),
            "native_output_sha256": sha(native_path.read_bytes()),
            "previous_static_output_sha256": sha(static_path.read_bytes()),
            "exit_depth": depth, "controller_calls": calls, "charged_units": work,
            "head_projection_calls": 1, "static_native_prefix_exact": True,
            "actions_exact": True, "image_u8_exact": True,
            "reference_execution_spies": spies,
            "actions": [d["action"] for d in native["decisions"]]})
    return {"schema": "hepta.hcsn.qvi.control-native-parity.v1", "status": "pass",
        "arm": arm, "model_sha256": manifest["model_sha256"], "policy_sha256": manifest["policy_sha256"],
        "model_checkpoint_sha256": sha(model_checkpoint.read_bytes()), "policy_checkpoint_sha256": policy_sha,
        "numbers_compared": count, "maximum_absolute_error": maximum, "maximum_scaled_error": scaled_maximum,
        "tolerance": TOLERANCE, "all_model_policy_f64_words_exact": True, "records": records,
        "source_sha256": {n: sha(Path(__file__).with_name(n).read_bytes()) for n in (
            "verify_native_moment_control.py", "infer_qvi_policy.py", "visible_state.py",
            "visible_moment_critic.py", "moment_profile.py", "joint_model.py", "qvi_batch.py")},
        "qualification_inputs": "synthetic observed-only; no dataset targets",
        "scientific_effect_claim": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-checkpoint", type=Path, required=True)
    parser.add_argument("--arm", choices=("fixed", "conditioned"), required=True)
    parser.add_argument("--policy-checkpoint", type=Path, required=True)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--static-export-dir", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = verify(args.model_checkpoint, args.arm, args.policy_checkpoint,
                        args.export_dir, args.static_export_dir)
    except Exception as error:
        args.receipt.write_text(json.dumps({"status": "fail", "error": repr(error), "tolerance": TOLERANCE}, indent=2)+"\n")
        raise
    args.receipt.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k: result[k] for k in ("status", "numbers_compared", "maximum_scaled_error")}))
