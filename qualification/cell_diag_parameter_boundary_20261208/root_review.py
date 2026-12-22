"""Independent reading of recorded boundary arrays; no model execution."""
from pathlib import Path
import hashlib
import json
import math

import numpy as np


root = Path(__file__).resolve().parent
source = root / "cloud/originals/source"
results = source / "results"
manifest = json.loads((source / "PRE_EXECUTION_SOURCE_MANIFEST.json").read_text())
for name, entry in manifest["files"].items():
    body = (source / name).read_bytes()
    assert len(body) == entry["bytes"]
    assert hashlib.sha256(body).hexdigest() == entry["sha256"]
artifacts = json.loads((results / "ARTIFACT_MANIFEST.json").read_text())
for name, entry in artifacts.items():
    body = (results / name).read_bytes()
    assert len(body) == entry["bytes"]
    assert hashlib.sha256(body).hexdigest() == entry["sha256"]


def arrays(path):
    with np.load(path, allow_pickle=False) as values:
        return {name: values[name].copy() for name in values.files}


checks = []
fd_pairs = 0
for case in ("analytic_kernel_switch", "actual_readout_only_fit", "actual_full_fit"):
    directory = results / case
    data = arrays(directory / "diagnostics.npz")
    before = arrays(directory / "update_before.npz")
    after = arrays(directory / "update_after.npz")
    coords = json.loads((directory / "coordinates.json").read_text())
    encoder_coords = [i for i, (name, _) in enumerate(coords) if name in ("Wx", "bx", "decay")]
    expected_bias = (data["teacher"] * data["alpha"] * data["old_e"]).ravel()
    actual_bias = (data["stale_invalid"] - data["detach_gradient"])[encoder_coords]
    np.testing.assert_allclose(actual_bias, expected_bias, atol=5e-12, rtol=5e-11)
    np.testing.assert_allclose(data["e"] - data["detach_e"], data["alpha"] * data["old_e"], atol=5e-12, rtol=5e-11)
    np.testing.assert_allclose(data["replay_gradient"], data["bptt"], atol=5e-12, rtol=5e-11)
    changed = [name for name in before if before[name].tobytes() != after[name].tobytes()]
    if case == "actual_readout_only_fit":
        assert all("p_" + name not in changed for name in ("Wx", "bx", "decay"))
        assert any("p_" + name in changed for name in ("Wh", "Wy", "bh", "by"))
    journal = [json.loads(line) for line in (directory / "fd-events.jsonl").read_text().splitlines()]
    paired = {}
    for item in journal:
        key = (item["mode"], item["grid"], item["parameter"], tuple(item["index"]))
        assert item["sign"] not in paired.setdefault(key, {})
        paired[key][item["sign"]] = item
    assert len(paired) == 60
    for (mode, grid, name, index), signs in paired.items():
        assert set(signs) == {-1, 1}
        positive, negative = signs[1], signs[-1]
        assert positive["step_hex"] == negative["step_hex"]
        finite_difference = (float.fromhex(positive["loss_hex"]) - float.fromhex(negative["loss_hex"])) / (2 * float.fromhex(positive["step_hex"]))
        position = next(i for i, (p, ix) in enumerate(coords) if p == name and tuple(ix) == index)
        assert finite_difference == data[mode + "_fd"][grid, position]
        fd_pairs += 1
    if case == "analytic_kernel_switch":
        teaching = -2 / (1 + math.exp(2 * math.tanh(0.125))) * (1 - math.tanh(0.125) ** 2)
        assert math.isclose(data["teacher"].item(), teaching, rel_tol=5e-15, abs_tol=5e-15)
        assert data["old_h"].item() == 0.25
        assert data["h"].item() == data["detach_h"].item() == 0.125
        assert data["replay_h"].item() == 0
        assert data["old_e"][0, 0] == 3 / 8
        assert data["e"][0, 0] == 11 / 16
        assert data["detach_e"][0, 0] == 1 / 2
        assert data["replay_e"][0, 0] == 3 / 4
        assert math.isclose(data["stale_invalid"][2], 11 / 16 * teaching, rel_tol=5e-15)
        assert math.isclose(data["detach_gradient"][2], 1 / 2 * teaching, rel_tol=5e-15)
        assert data["bptt"][2] == -3 / 4
    checks.append({"case": case, "encoder_bias_identity_max_error": float(np.max(np.abs(actual_bias - expected_bias))), "replay_bptt_max_error": float(np.max(np.abs(data["replay_gradient"] - data["bptt"]))), "changed_array_names": changed, "fd_pairs_reconstructed": len(paired)})
record = {"schema": "hepta.parameter-boundary.root-readonly-review.v1", "passed": True, "source_files_hashed": len(manifest["files"]), "output_files_hashed": len(artifacts), "fd_pairs_reconstructed": fd_pairs, "fd_sign_evaluations_reconstructed": 2 * fd_pairs, "checks": checks, "new_source_model_calls": 0, "scope": "Independent byte checks, closed-form analytic case, all encoder stale-minus-detached bias identities, and retained finite-difference sign journals. No model imports, construction, forward, loss, gradients, optimizer or new objective evaluation."}
(root / "ROOT_READONLY_REVIEW.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record, indent=2))
