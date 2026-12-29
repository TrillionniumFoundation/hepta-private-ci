"""Post-hoc fixed-Q analysis of already saved development results; no replay."""

from dataclasses import asdict
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

from action_portfolio_solver import normalized_log_ce, solve_bounded_logit_ce


def main():
    root = Path(__file__).resolve().parent
    saved = root.parent / "hard_lower_paired_29c216_v2" / "actual_v1"
    packed = (saved / "CONTROL.original.zip.gz").read_bytes()
    if len(packed) != 738309 or hashlib.sha256(packed).hexdigest() != (
        "113be3e528b51c7d05501c82b1c6e42cca10282d54311ad6624fdb2e944b1e97"
    ):
        raise ValueError("Complete retained control transport identity")
    raw = gzip.decompress(packed)
    if len(raw) != 2639403 or hashlib.sha256(raw).hexdigest() != (
        "f4426396c69cba022613ba689aa7e9369a313da849288eeae190c411abb518e1"
    ):
        raise ValueError("Complete original control ZIP identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        result_raw = archive.read("joint.RESULT.original.json")
    if result_raw != (saved / "joint.RESULT.original.json").read_bytes():
        raise ValueError("Published result differs from the original archive member")
    original = json.loads(result_raw)
    if original["source_manifest_sha256"] != (
        "aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe"
    ) or original["arm"] != "joint":
        raise ValueError("Original paired Joint source/arm")
    rows = []
    for phase in ("hard_before", "hard_after"):
        if len(original[phase]["rows"]) != 2:
            raise ValueError("Exactly the two exposed development rows")
        for index, row in enumerate(original[phase]["rows"]):
            values = tuple(row["action_values"])
            probability = tuple(row["routing_policy"])
            if len(values) != 5 or len(probability) != 5 or not all(p > 0 for p in probability):
                raise ValueError("Original full-support five-action law")
            if abs(math.fsum(probability) - 1) > 1e-12:
                raise ValueError("Retained law is not normalized")
            logs = tuple(math.log(p) for p in probability)
            if max(logs) - min(logs) > 5.4 + 1e-12:
                raise ValueError("Current law outside declared pointwise relaxation")
            current = normalized_log_ce(values, logs)
            optimum = solve_bounded_logit_ce(values)
            rows.append({
                "phase": phase, "row_index": index, "row_identity": row["row_identity"],
                "saved_action_values": values, "saved_routing_policy": probability,
                "normalized_fixed_Q_CE": current, "pointwise_relaxation": asdict(optimum),
                "local_fixed_Q_gain": optimum.value - current,
                "full_simplex_best_action": max(range(5), key=values.__getitem__),
                "shared_network_attainability_verified": False,
                "new_external_quality_measured": False,
            })
    result = {
        "schema": "ndu.saved-action.posthoc-local-relaxation.v1",
        "original_job": "1a2b9edeecc-49c7-1bbb",
        "original_result_sha256": hashlib.sha256(result_raw).hexdigest(),
        "original_control_zip_sha256": hashlib.sha256(raw).hexdigest(),
        "rows": rows, "new_generator_native_encoder_target_calls": 0,
        "new_training_or_policy_adoption": False, "new_holdout": False,
        "scope": "Fixed saved action values only; no changed-child continuation or global new policy result",
    }
    body = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    with (root / "SAVED_ACTION_DIAGNOSTIC.json").open("xb") as output:
        output.write(body)
    print(json.dumps({"rows": len(rows), "sha256": hashlib.sha256(body).hexdigest(),
                      "local_fixed_Q_gains": [r["local_fixed_Q_gain"] for r in rows],
                      "best_actions": [r["full_simplex_best_action"] for r in rows]}))


if __name__ == "__main__":
    main()
