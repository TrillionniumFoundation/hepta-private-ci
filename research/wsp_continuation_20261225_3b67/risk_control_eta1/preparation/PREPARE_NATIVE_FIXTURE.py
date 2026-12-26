"""Serialize the eight already-qualified eta1 rows; no actor or model calls.

This is a post-result transport artifact, not an additional scientific run.
The expected exact output comes exclusively from archived candidate scores.
"""
import hashlib
import importlib.util
import json
from fractions import Fraction
from pathlib import Path


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, expected):
    raw = path.read_bytes()
    assert pin(raw) == expected, str(path)
    return raw


def write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
    path.chmod(0o600)
    return pin(raw)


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
    delta = read(study / "results" / selected["file"], selected["parameters"])
    rows = json.loads(read(previous / "results/TARGET_ROWS.private.json", protocol["inputs"]["rows"]))
    arrays = read(previous / "results/FIXED_ROWS.private.npz", protocol["inputs"]["arrays"])
    terminal = json.loads(read(study / "results/ETA1_TERMINAL_CHECK.json", {
        key: result["terminal_check"][key] for key in ("bytes", "sha256")}))
    checks = json.loads(read(study / "results/CANDIDATE_CHECKS.json", {
        key: result["candidates"][key] for key in ("bytes", "sha256")}))
    chosen = next(item for item in checks if item["label"] == selected["label"])
    scores = json.loads(read(study / "results" / chosen["scores_file"]["file"], {
        key: chosen["scores_file"][key] for key in ("bytes", "sha256")}))
    codec_path = previous / "reference/codec.py"
    read(codec_path, protocol["inputs"]["codec_source"])
    spec = importlib.util.spec_from_file_location("eta1_original_codec", codec_path)
    codec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(codec)
    import io
    with np.load(io.BytesIO(arrays), allow_pickle=False) as archive:
        phi, base = archive["phi"].copy(), archive["base"].copy()
        mask, targets = archive["masks"].tolist(), archive["target"].tolist()
    destination = study / "native_fixture_v1"
    destination.mkdir(mode=0o700)
    entries = []
    for i, row in enumerate(rows):
        t, score = terminal[i], scores[i]
        assert row["node"] == t["node"] == score["node"]
        assert row["target"] == targets[i] == score["exact_action"] == score["F64_action"]
        # These are precisely the F64 conversions already used by SOURCE.py.
        phi[i, 51] = float(Fraction(t["shift"]))
        phi[i, 52] = float(Fraction(t["A"]))
        for action in (0, 4, 5):
            base[i, action] = float(Fraction(t["F64_scores"][str(action)]))
        mask_word = sum(1 << action for action, legal in enumerate(mask[i]) if legal)
        packed = codec.pack(delta, phi[i].astype("<f8").tobytes(),
                            base[i].astype("<f8").tobytes(), int(row["tick"]), int(mask_word))
        integers = [Fraction(value) * (1 << 192) for value in score["exact_scores"]]
        assert all(value.denominator == 1 for value in integers)
        expected = bytes((score["exact_action"], score["exact_ties"])) + bytes(6)
        expected += b"".join(value.numerator.to_bytes(32, "little", signed=True) for value in integers)
        assert len(packed) == 3496 and len(expected) == 232
        name = "row_%03d" % row["node"]
        entries.append({
            "node": row["node"], "physical_state": row["state"], "tick": row["tick"],
            "mask_u8": mask_word, "expected_action": score["exact_action"],
            "expected_ties_u8": score["exact_ties"],
            "input_file": name + ".input.bin", "input": write(destination / (name + ".input.bin"), packed),
            "expected_file": name + ".expected.bin", "expected": write(destination / (name + ".expected.bin"), expected),
            "phi_f64le_hex": phi[i].astype("<f8").tobytes().hex(),
            "base_f64le_hex": base[i].astype("<f8").tobytes().hex(),
            "source_F64_scores_hex": score["F64_scores_hex"]})
    manifest = {
        "schema": "hepta.eta1-native-transport-fixture.v1",
        "purpose": "Replay the eight frozen eta1 plus one READ bias rows through the original affine159_q96 native operator",
        "input_size": 3496, "output_size": 232, "input_fraction_bits": 96,
        "output_score_fraction_bits": 192,
        "eta": "1", "beta": "1", "kappa": "5", "call_price": "1/100",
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
        "native_execution_performed_by_preparation": False,
        "native_execution_qualified": False,
        "expected_output_origin": "Previously recorded exact Fraction candidate scores, encoded at Q192; no new score calculation",
        "scope": "Eight existing positive-support rows only; transport preparation does not implement production feature assembly, RNG, physical costs or an atomic owner",
        "rows": entries}
    encoded = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    identity = write(destination / "MANIFEST.private.json", encoded)
    print(json.dumps({"rows": len(entries), "manifest": identity,
                      "new_scientific_runs": 0, "new_model_or_actor_calls": 0}))


if __name__ == "__main__":
    main()
