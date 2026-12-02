"""Artifact-only FC_ONLY history check; no model import, forward, fit or new world."""
import time
CPU0, WALL0 = time.process_time(), time.monotonic()
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile
import numpy as np

F = Path("/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-babyai-gauge-v1/epsilon_profile_v1/fc_only_ablation_v1")
U = Path("/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-methods-recovery-20261202-v1/h_cpu_rowwise_qualification_v1")
OUT = U / "FC_ONLY_HISTORY_AUDIT.neuron_recovery.json"
PINS = {
 str(F / "evidence_v1/Hepta_BabyAI_Fixed_Epsilon_Weight_Only_20261202.zip"): "03025316c875f8d521021626faa53e2d29ea70188f8fcc714df4af140e8fd52a",
 str(F / "execution_v1/RESULT.json"): "2595f4a161e3a39300e71ba945e02c54366b0c034efcbb6b87fd1113e8d08c55",
 str(F / "execution_v1/DEVELOPMENT_PER_EPISODE.npz"): "09e4105e70010e21865eccd3de1c919d6d2ea16bb54d0c911511a17f8dca4306",
 str(F / "execution_v1/CANDIDATE_F32_IDENTICAL_COPY.npz"): "7d62914c2cdad4829c859eaf8a1b268074c6f2f3dd9173021bf1cd950b3c2f86",
 str(U / "execution_v1/work/output/RESULT.json"): "42a4b6d3b22690122e33c541193f8f7fffcc2dafa4d96fc289242c2be8a106fb",
 str(U / "execution_v1/work/output/fc_only_torch_f16/DEVELOPMENT.npz"): "cee21892f2ef3551af00edb8b8b664ec6e24bc34f3570aa38819088977dee3d9",
 str(U / "execution_v1/work/output/fc_only_torch_f32/DEVELOPMENT.npz"): "cee21892f2ef3551af00edb8b8b664ec6e24bc34f3570aa38819088977dee3d9",
}
HASHES = {}
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def read(path):
    path = Path(path)
    raw = path.read_bytes()
    HASHES[str(path)] = {"bytes": len(raw), "sha256": sha(raw)}
    if str(path) in PINS:
        assert sha(raw) == PINS[str(path)], str(path)
    return raw
def same_words(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()

def main():
    expected_source = sys.argv[1]
    source = Path(__file__).read_bytes()
    assert sha(source) == expected_source and not OUT.exists()
    originals = {path: read(path) for path in PINS}
    old_result = json.loads(originals[str(F / "execution_v1/RESULT.json")])
    new_result = json.loads(originals[str(U / "execution_v1/work/output/RESULT.json")])
    zip_raw = originals[str(F / "evidence_v1/Hepta_BabyAI_Fixed_Epsilon_Weight_Only_20261202.zip")]
    old_raw = originals[str(F / "execution_v1/DEVELOPMENT_PER_EPISODE.npz")]
    with zipfile.ZipFile(io.BytesIO(zip_raw)) as archive:
        assert archive.read("execution/DEVELOPMENT_PER_EPISODE.npz") == old_raw
        assert archive.read("execution/RESULT.json") == originals[str(F / "execution_v1/RESULT.json")]
        assert archive.read("execution/CANDIDATE_F32_IDENTICAL_COPY.npz") == originals[str(F / "execution_v1/CANDIDATE_F32_IDENTICAL_COPY.npz")]
    fields = ("seeds", "success", "length", "article", "obj_type", "obj_color", "n_pickups")
    counts, compared = [], 0
    with np.load(io.BytesIO(old_raw), allow_pickle=False) as old:
        assert len(old.files) == 28
        for old_label, new_label in (("fc_only_t16", "fc_only_torch_f16"), ("fc_only_t32", "fc_only_torch_f32")):
            endpoint = new_result["endpoints"][new_label]
            assert endpoint["policy_identity"]["identity"]["canonical_weights"] == "05c6a0aa7498a033dbdc172c95b96f1632f403bad9017898d0e2daa61ce464f6"
            assert endpoint["load_summary"]["epsilon"] == 1e-5
            npz_path = U / "execution_v1/work/output" / new_label / "DEVELOPMENT.npz"
            jsonl_path = npz_path.with_name("EPISODES.jsonl")
            jsonl = [json.loads(line) for line in read(jsonl_path).splitlines()]
            assert len(jsonl) == 256
            with np.load(io.BytesIO(originals[str(npz_path)]), allow_pickle=False) as current:
                assert len(current.files) == 44
                for mission in ("old", "new"):
                    rows = [row for row in jsonl if row["mission"] == mission]
                    assert len(rows) == 128
                    for field in fields:
                        before, now = old[f"{old_label}__{mission}__{field}"], current[f"{mission}_{field}"]
                        assert before.shape == (128,) and same_words(before, now), (new_label, mission, field)
                        compared += int(before.size)
                    for name in current.files:
                        if not name.startswith(mission + "_"):
                            continue
                        field = name[len(mission) + 1:]
                        json_field = "seed" if field == "seeds" else field
                        values = np.asarray([row[json_field] for row in rows], dtype=current[name].dtype)
                        assert same_words(values, current[name]), (new_label, mission, name)
                    assert not current[f"{mission}_numerical_failure"].any()
                    for row in rows:
                        assert len(row["actions"]) == row["length"] == row["decision_attempts"]
                        assert row["failure_stage"] == "" and row["failure_nonfinite_values"] == 0
                        assert all(row[f"{operation}_{suffix}"] == 1 for operation in ("make", "reset", "close") for suffix in ("requested", "returned"))
                        assert row["step_requested"] == row["step_returned"] == row["length"]
                    successes = int(current[f"{mission}_success"].sum())
                    actions = int(current[f"{mission}_length"].sum())
                    assert successes == old_result["summary"]["outcomes"][old_label][mission]["successes"]
                    assert successes == endpoint["outcomes"][mission]["successes"] == 127
                    assert actions == endpoint["outcomes"][mission]["actions"] == (744 if mission == "old" else 871)
                    counts.append({"dtype": new_label.rsplit("_", 1)[1], "mission": mission,
                                   "episodes": 128, "historical_successes": successes, "current_successes": successes,
                                   "all_seven_historical_episode_fields_word_equal": True,
                                   "current_all22_fields_match_JSONL": True,
                                   "actions": actions, "numerical_failures": 0})
    assert compared == 3584 and Path(__file__).read_bytes() == source
    assert time.process_time() - CPU0 <= 30 and time.monotonic() - WALL0 <= 60
    result = {"schema": "hepta.fc-only.historical-episode-artifact-audit.v1",
              "status": "PASS", "source_sha256": expected_source, "all_input_hashes": HASHES,
              "original_zip_member_bytes_equal": True, "cells": counts,
              "old_new_are_mission_labels_not_model_versions": True,
              "historical_field_elements_compared": compared,
              "current_JSONL_episode_rows_checked": 512,
              "conclusion": "Original archived FC_ONLY and current rowwise FC_ONLY both have127/128 successes in each dtype/mission cell; historical127/0 is not supported for FC_ONLY.",
              "weight_identity_scope": "Old candidate NPZ bytes authenticated; current RESULT canonical weight identity agrees. This audit does not reexecute or rederive current model parameters.",
              "new_model_forward_calls": 0, "new_activation_calculations": 0, "new_fit_calls": 0,
              "new_worlds": 0, "final1024_accessed": False, "full15_endpoint_qualification_audited": False,
              "CPU_seconds": time.process_time() - CPU0, "wall_seconds": time.monotonic() - WALL0,
              "timing_scope": "Before stdlib imports except time and NumPy import; final report serialization excluded."}
    raw = (json.dumps(result, indent=2, allow_nan=False) + "\n").encode()
    with OUT.open("xb") as handle:
        handle.write(raw)
        handle.flush()
    assert OUT.read_bytes() == raw
    print(json.dumps({"status": result["status"], "sha256": sha(raw), "bytes": len(raw),
                      "cells": counts, "CPU_seconds": result["CPU_seconds"], "wall_seconds": result["wall_seconds"]}))
if __name__ == "__main__":
    main()
