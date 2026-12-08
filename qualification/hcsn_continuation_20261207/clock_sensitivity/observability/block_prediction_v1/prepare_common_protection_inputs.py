"""Pin supplemental original arrays using JSON metadata only; never open NPZ."""
import hashlib
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
ADDITIONS = {"lower": ("raw_cholesky_L", [75, 75]),
             "tangent": ("fixed_horizontal_T", [84, 75]),
             "cached_total_gradient": ("original_horizontal_gradient", [75])}
reads = []


def read(name, expected=None):
    raw = (ROOT / name).read_bytes()
    pin = {"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    reads.append(pin)
    if expected and any(pin[k] != expected[k] for k in ("bytes", "sha256")):
        raise ValueError("original complete metadata identity differs")
    return json.loads(raw)


def prepare():
    old = read("GN_DIRECTION_PROTECTION_INPUTS.json", {"bytes": 297432,
        "sha256": "d17a35a109ba0846d2c2afddee20a3210061d426117533a2203d9d30ef20cc6d"})
    diagnostic = read("GN_PROTECTION_COLLECTION.json", {"bytes": 257251,
        "sha256": "9ed173688e62c6475e96d3e18b90992bb1ffab417cde82d306f0b11960f168ed"})
    history = read("JOINT_STEP_COLLECTION.json", {"bytes": 629921,
        "sha256": "cd9d3709678d1ae9bfd007bf45a141650bfc05d60c3be1527283a1751bec9cc5"})
    diagnostic_rows = {r["point"]: r for r in diagnostic["all_eight_points"]}
    history_rows = {r["point"]: r for r in history["all_eight_points"]}
    points = []
    for original in old["points"]:
        pin = original["checkpoints"]["direction"]["metadata"]["RECORD.json"]
        record = read(pin["path"], pin)
        index = {item["key"]: item for item in record["array_index"]}
        selected = []
        for alias, (key, shape) in ADDITIONS.items():
            desc = index[key]
            if desc["shape"] != shape or desc["dtype"] != "float64":
                raise ValueError("exact original supplemental array required")
            selected.append({"alias": alias, "checkpoint": "direction", **desc})
        row = diagnostic_rows[original["point"]]["raw_result"]
        if [r["name"] for r in row["protected_components"]] != ["view0_L", "view0_N", "view1_L", "view1_N", "weighted_mesh"]:
            raise ValueError("six original diagnostic items in fixed order required")
        before = original["original_initial"]
        baseline = [before["J"], *before["risk_per_view_family"][0], *before["risk_per_view_family"][1], before["mesh"]]
        points.append({"point": original["point"], "additional_arrays": selected,
            "original_direction_checkpoint": original["checkpoints"]["direction"],
            "baseline_six_items": baseline,
            "original_six_directionals": [row["total_J"]["raw_directional"], *[r["raw_directional"] for r in row["protected_components"]]],
            "original_directional_status": row["status"],
            "historical_joint_selection_not_a_new_start": history_rows[original["point"]]["selected_alpha"]})
    return {"schema": "hepta.common-protection-gradient-original-inputs.v1", "status": "PREPARED_NOT_EXECUTED",
        "base_input": reads[0], "old_direction_diagnostic": reads[1], "latest_complete_cost_history": reads[2],
        "points": points, "original_NPZ_files": 32, "original_complete_NPZ_bytes": 48806968,
        "selected_arrays": 88, "selected_raw_array_bytes": 22764992,
        "new_fits_or_array_decodes": 0, "new_direction_execution": 0, "new_future": 0,
        "metadata_reads": reads, "preparation_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


if __name__ == "__main__":
    began, cpu = time.monotonic(), time.process_time()
    prepared = prepare()
    raw = (json.dumps(prepared, indent=2, allow_nan=False) + "\n").encode()
    output = ROOT / "COMMON_PROTECTION_INPUTS.json"
    with output.open("xb") as stream:
        stream.write(raw)
    receipt = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "metadata_reads": reads,
        "NPZ_opened": 0, "arrays_decoded": 0, "fits": 0, "new_directions": 0,
        "wall_seconds": time.monotonic() - began, "CPU_seconds": time.process_time() - cpu}
    with (ROOT / "COMMON_PROTECTION_INPUTS_PREPARATION.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: v for k, v in receipt.items() if k != "metadata_reads"}))
