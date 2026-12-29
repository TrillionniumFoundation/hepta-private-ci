"""Serialize four already-tested eta/bias arms; no actor or model calls.

Inputs use the original exact-Q96 codec. The 200-byte semantic output prefix
comes from archived candidate scores and unchanged-score substitution. The
native operator requires 232 bytes including 32 bytes of multiplication work
space, which the original codec.decode does not expose.
"""
import hashlib
import importlib.util
import io
import json
import struct
from fractions import Fraction as F
from pathlib import Path


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, expected):
    raw = path.read_bytes()
    assert pin(raw) == expected, str(path)
    return raw


def identity(record):
    return {key: record[key] for key in ("bytes", "sha256")}


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
    path.chmod(0o600)
    return pin(raw)


def choose(scores, mask):
    action = max((i for i, legal in enumerate(mask) if legal), key=lambda i: (scores[i], -i))
    ties = sum(1 << i for i, legal in enumerate(mask) if legal and scores[i] == scores[action])
    return action, ties


def main():
    import numpy as np
    study = Path(__file__).resolve().parent
    previous = study.parent / "continuation159_v1"
    protocol = json.loads((study / "PROTOCOL.json").read_text())
    result_raw = read(study / "results/RESULT.json", {
        "bytes": 2773,
        "sha256": "2b85e28733a81267a42acc7285b1fc1c25ee661873791c073f36ffd8b943050a"})
    result = json.loads(result_raw)
    selected = result["selected"]
    edited = read(study / "results" / selected["file"], selected["parameters"])
    assert [(i, value) for i, value in enumerate(struct.unpack("<159d", edited)) if value] == [(101, float(F(selected["READ_bias"])))]
    rows = json.loads(read(previous / "results/TARGET_ROWS.private.json", protocol["inputs"]["rows"]))
    arrays = read(previous / "results/FIXED_ROWS.private.npz", protocol["inputs"]["arrays"])
    terminal = json.loads(read(study / "results/ETA1_TERMINAL_CHECK.json", identity(result["terminal_check"])))
    checks = json.loads(read(study / "results/CANDIDATE_CHECKS.json", identity(result["candidates"])))
    ablation = json.loads(read(study / "results/ETA_BIAS_FACTORIAL_ABLATION.json", identity(result["ablation"])))
    source_scores = {}
    parameter_bytes = {}
    for label, name in (("zero", "eta1_zero"), ("selected_bias", selected["label"])):
        candidate = next(item for item in checks if item["label"] == name)
        source_scores[label] = json.loads(read(study / "results" / candidate["scores_file"]["file"], identity(candidate["scores_file"])))
        parameter_bytes[label] = read(study / "results" / candidate["parameters_file"]["file"], identity(candidate["parameters_file"]))
    codec_path = previous / "reference/codec.py"
    read(codec_path, protocol["inputs"]["codec_source"])
    spec = importlib.util.spec_from_file_location("eta1_original_codec", codec_path)
    codec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(codec)
    with np.load(io.BytesIO(arrays), allow_pickle=False) as archive:
        old_phi, old_base = archive["phi"].copy(), archive["base"].copy()
        masks, targets = archive["masks"].tolist(), archive["target"].tolist()
    destination = study / "native_fixture_v2"
    destination.mkdir(mode=0o700)
    entries = []
    arms = ("old_eta_zero", "eta1_zero", "old_eta_selected_bias", "eta1_selected_bias")
    for arm in arms:
        new_eta = arm.startswith("eta1_")
        kind = "selected_bias" if arm.endswith("selected_bias") else "zero"
        delta = parameter_bytes[kind]
        observed_mismatches = {item["node"]: item["actual"] for item in ablation[arm]["mismatches"]}
        arm_directory = destination / arm
        arm_directory.mkdir(mode=0o700)
        for i, row in enumerate(rows):
            t, saved = terminal[i], source_scores[kind][i]
            assert row["node"] == t["node"] == saved["node"]
            assert old_phi[i, 48] == 1.0
            phi, base = old_phi[i].astype("<f8").copy(), old_base[i].astype("<f8").copy()
            exact = [F(value) for value in saved["exact_scores"]]
            floats = list(struct.unpack("<6d", bytes.fromhex(saved["F64_scores_hex"])))
            if new_eta:
                phi[51], phi[52] = float(F(t["shift"])), float(F(t["A"]))
                for action in (0, 4, 5):
                    base[action] = float(F(t["F64_scores"][str(action)]))
            else:
                # Delta only uses phi[48], which is unchanged. Consequently
                # continuation scores are exactly the archived scores; only
                # the immutable terminal parent-score words are substituted.
                for action in (0, 4, 5):
                    exact[action], floats[action] = F(float(base[action])), float(base[action])
            exact_action, exact_ties = choose(exact, masks[i])
            float_action, float_ties = choose(floats, masks[i])
            observed_action = observed_mismatches.get(row["node"], targets[i])
            assert float_action == observed_action, "Must match already-recorded original actor ablation"
            mask_word = sum(1 << action for action, legal in enumerate(masks[i]) if legal)
            packed = codec.pack(delta, phi.tobytes(), base.tobytes(), int(row["tick"]), int(mask_word))
            integers = [value * (1 << 192) for value in exact]
            assert all(value.denominator == 1 for value in integers)
            expected = bytes((exact_action, exact_ties)) + bytes(6)
            expected += b"".join(value.numerator.to_bytes(32, "little", signed=True) for value in integers)
            assert len(packed) == 3496 and len(expected) == 200
            name = "row_%03d" % row["node"]
            entries.append({
                "arm": arm, "node": row["node"], "physical_state": row["state"], "tick": row["tick"],
                "mask_u8": mask_word, "target_action": targets[i],
                "expected_exact_action": exact_action, "expected_exact_ties_u8": exact_ties,
                "observed_original_F64_action": observed_action, "derived_F64_ties_u8": float_ties,
                "input_file": arm + "/" + name + ".input.bin",
                "input": write(arm_directory / (name + ".input.bin"), packed),
                "expected_file": arm + "/" + name + ".expected.semantic.bin",
                "expected": write(arm_directory / (name + ".expected.semantic.bin"), expected),
                "phi_f64le_hex": phi.tobytes().hex(), "base_f64le_hex": base.tobytes().hex(),
                "F64_scores_hex": struct.pack("<6d", *floats).hex(),
                "exact_scores": list(map(str, exact))})
    manifest = {
        "schema": "hepta.eta1-native-transport-fixture.v2",
        "purpose": "Four already-evaluated eta/bias arms through original affine159_q96 native operator",
        "input_size": 3496, "output_size": 232, "semantic_output_prefix_size": 200,
        "native_output_trailing_32_bytes": "Multiplication workspace ignored by original codec.decode",
        "input_fraction_bits": 96, "output_score_fraction_bits": 192,
        "arms": list(arms), "new_eta": "1", "original_eta": protocol["original_eta"],
        "beta": "1", "kappa": "5", "call_price": "1/100",
        "root_K32": 427465620, "root_K_is_independent_random_control": True,
        "parameter_shape": [3, 53], "parameter_row_order": ["WAIT", "READ", "REPAIR"],
        "changed_coordinate": 101, "changed_matrix_coordinate": [1, 48],
        "changed_value": selected["READ_bias"], "parameter_file": "../results/" + selected["file"],
        "parameters": selected["parameters"], "scientific_result": pin(result_raw),
        "protocol": result["protocol"], "science_source": result["source"],
        "codec_source": protocol["inputs"]["codec_source"],
        "preparation_source": pin(Path(__file__).read_bytes()),
        "source_feature_arrays": protocol["inputs"]["arrays"],
        "source_target_rows": protocol["inputs"]["rows"],
        "new_scientific_runs": 0, "new_model_or_actor_calls": 0,
        "native_execution_performed_by_preparation": False, "native_execution_qualified": False,
        "expected_output_origin": "Archived exact candidate scores; old eta substitutes only frozen parent terminal scores because the sole nonzero coordinate multiplies the unchanged constant feature",
        "scope": "Eight existing positive-support rows, four recorded arms; transport preparation does not implement production features, RNG, physical costs or an atomic owner",
        "preparation_history": "Initial one-arm serializer rejected an incorrect 232-byte semantic-output assertion before writing fixtures; corrected prefix is 200 bytes plus 32-byte native workspace. One local Python name-shadowing error was then fixed before any fixture write. No scientific rerun.",
        "rows": entries}
    encoded = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    manifest_identity = write(destination / "MANIFEST.private.json", encoded)
    print(json.dumps({"rows": len(entries), "manifest": manifest_identity,
                      "new_scientific_runs": 0, "new_model_or_actor_calls": 0}))


if __name__ == "__main__":
    main()
