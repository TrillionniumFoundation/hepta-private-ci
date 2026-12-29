"""Check source identities, the complete saved cover, and exact corollaries."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
binding = (ROOT / "SOURCE_BINDING.json").read_bytes()
assert hashlib.sha256(binding).hexdigest() == "d9e151e49f7e761b4386795c3fd9082391655b625182a985ef744d14453e2ce9"
manifest = json.loads(binding)
for path, spec in manifest["files"].items():
    raw = (ROOT / "source" / path).read_bytes()
    assert len(raw) == spec["bytes"]
    assert hashlib.sha256(raw).hexdigest() == spec["sha256"]
raw = (ROOT / "Q40_SHARED_DRIVE_BOUND_RESULT.json").read_bytes()
assert hashlib.sha256(raw).hexdigest() == "425310bd7e77354c3c11eef09b2c9ac1b5031cfd23d4ddd0dd12cfa912449bdb"
result = json.loads(raw)
assert result["proof_script_sha256"] == hashlib.sha256(
    (ROOT / "prove_q40_shared_drive_bounds.py").read_bytes()).hexdigest()
assert result["source_binding_sha256"] == hashlib.sha256(binding).hexdigest()
Q = 1 << 40
low = round(Fraction(1, 20) * Q)
previous = low - 1
maximum = 0
rows = result["coefficient_boxes"]
assert len(rows) == 128
for i, row in enumerate(rows):
    assert row["cell"] == i
    left, right = row["dt_inclusive_raw"]
    assert left == previous + 1 and left <= right <= Q
    assert row["hit_inclusive_raw"] == [0, Q]
    for name in ("db", "da", "phi", "g", "row_sum_db_g"):
        assert 0 <= row[name][0] <= row[name][1]
    assert row["row_sum_db_g"] == [row["db"][j] + row["g"][j] for j in (0, 1)]
    bound = max(row["row_sum_db_g"][1], row["da"][1])
    assert bound == row["max_row_sum_raw"] and 41 * bound < 40 * Q
    maximum = max(maximum, bound)
    previous = right
assert previous == Q and maximum == result["max_row_sum_upper_raw"]
n = 0
while 40**n * (Q - 82) > 82 * 41**n:
    n += 1
assert n == 945
assert 40**29 * (Q - 82) + 82 * 41**29 <= Q * 41**29 // 2
out = {
    "schema": "hepta.q40.shared-drive-rational-corollary.v1",
    "status": "passed",
    "original_coefficient_result_sha256": hashlib.sha256(raw).hexdigest(),
    "all_eight_source_files_match": True,
    "complete_integer_control_cover_verified": True,
    "boxes": 128,
    "max_row_sum_numerator": maximum,
    "max_row_sum_denominator": Q,
    "strict_margin_for_40_over_41": 40 * Q - 41 * maximum,
    "rational_row_sum_bound": [40, 41],
    "per_event_additive_raw_bound": 2,
    "asymptotic_raw_bound": 82,
    "normalized_floor": [82, Q],
    "full_initial_range_half_bound_events": 29,
    "full_initial_range_to_164_raw_bound_events": n,
    "new_native_or_model_calls": 0,
    "independent_trajectory_replay": False,
    "full_cascade_or_compiler_refinement": False,
}
target = ROOT / "Q40_SHARED_DRIVE_RATIONAL_COROLLARY.json"
assert not target.exists()
target.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
print(json.dumps(out, sort_keys=True))
