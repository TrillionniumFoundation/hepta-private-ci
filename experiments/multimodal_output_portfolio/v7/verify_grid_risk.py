"""Cross-check published GRID aggregates without the underlying restricted data."""
import json
from pathlib import Path

base = Path(__file__).resolve().parent / "results"
old = json.loads((base / "grid.json").read_bytes())
new = json.loads((base / "grid_risk.json").read_bytes())
if not __debug__:
    raise SystemExit("Assertions required")
assert all(new["input_hashes"][k] == v for k, v in old["files"].items())
assert new["fit_sha256"] == "7f012e8f74c63b25c27fc98b7c1bb39e9958f6256b85a4659d1677b3e824cc84"
proof = new["fit_bounds"]
q0, slope, curve = proof["risk_curve"]
assert 0 < proof["beta"][1] < proof["beta"][0] < 1
assert curve > 0 and slope + 2 * curve < 0
assert min(proof[k] for k in ["strict_j0", "strict_q", "min_support_margin"]) > 0
# Reconstruct the mixing fraction from published means, independently of q.
fit = new["fit"]["means"]
t = (fit["mid55"][2] - fit["legacy"][2]) / (fit["risk55"][2] - fit["legacy"][2])
assert 0 < t < 1 and abs(q0 + t * (slope + t * curve) - proof["midpoint_cap"]) < 1e-13
reference = {"static9": "static", "dynamic54": "dynamic", "legacy": "legacy",
             "no_legacy45": "no_legacy", "equal": "uniform"}
for split in ("fit", "selection", "external", "replica"):
    part = new[split]
    rows = part["means"]
    assert part["n"] == old["replay"][split]["n"] and part["seven_arm_max_error"] < 1e-10
    assert rows["safe55"] == rows["legacy"]
    for key, name in reference.items():
        before = old["replay"][split]["means"][name]
        assert max(abs(rows[key][i] - before[i]) for i in range(3)) < 1e-13
    for j0, q, mu, j, cross, z, utility, sigma in rows.values():
        assert abs(j0 - (q - mu / 6)) < 1e-13 and abs(j - (q - utility / 6)) < 1e-13
        assert cross >= j - 1e-13 and sigma >= 1 - 1e-13
    for i, (a, b) in enumerate(zip(part["edge_delta_linear"], part["edge_delta_quadratic"])):
        for policy, s in [("mid55", t), ("risk55", 1)]:
            diff = rows[policy][i] - rows["legacy"][i]
            assert abs(s * (a + s * b) - diff) < 1e-13
        if split in ("external", "replica"):
            sign = (1, -1, -1, 1)[i]
            assert min(sign * a, sign * (a + b)) > 0
print("Verified 4 aggregate panels, 5 reference policies, 2 external frontier directions")
