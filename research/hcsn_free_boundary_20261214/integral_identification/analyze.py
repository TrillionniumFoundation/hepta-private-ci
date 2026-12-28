"""Post-run accounting from immutable retained observations; no new solves."""
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

from identify import GuardedClock, design, observations

HERE = Path(__file__).resolve().parent
p = json.loads((HERE/"protocol.json").read_text())
r = json.loads((HERE/"RESULTS.json").read_text())
raw_bytes = gzip.decompress((HERE/"raw_trajectories.json.gz").read_bytes())
assert hashlib.sha256(raw_bytes).hexdigest() == r["raw_uncompressed_sha256"]
raw = json.loads(raw_bytes)
nominal = next(a for a in r["fits"] if a["measurement_step"] == p["holdout_fit"]["measurement_step"]
               and a["observation_noise_std"] == p["holdout_fit"]["observation_noise_std"])
checks = {"all_nine_fits_reported": len(r["fits"]) == 9,
          "nominal_full_rank": nominal["rank"] == p["acceptance"]["rank_required"],
          "nominal_weight_error": abs(nominal["coefficient_errors"][0]) < p["acceptance"]["nominal_weight_absolute_error_max"],
          "both_holdouts_completed": r["holdout_status"] == "completed" and len(r["holdout"]) == 2,
          "holdout_error": all(h["measured_state_rmse"] < p["acceptance"]["holdout_measured_state_rmse_max"] for h in r["holdout"]),
          "duplicate_messages_not_identifiable": r["duplicate_message_control"]["rank"] < 3}
times = np.array(raw["times"])
indices = np.rint(np.array(p["fit_times"])/(times[1]-times[0])).astype(int)
blocks = []
for i, run in enumerate(raw["train"]):
    local, _ = design(GuardedClock(), observations(run["states_x_h_z"]), times, *p["teacher_theta"][1:])
    X = np.zeros((len(indices), 4)); X[:, 0] = local[indices, 0]; X[:, i+1] = local[indices, 1]
    blocks.append(X)
unscaled_condition = float(np.linalg.cond(np.concatenate(blocks)))
holdout = []
for run in raw["holdout"]:
    target = np.array(run["reference"]["states_x_h_z"])
    error = np.array(run["fitted"]["states_x_h_z"])-target
    error0 = np.array(run["zero_edge"]["states_x_h_z"])-target
    holdout.append({"target_cell_x_z_rmse": float(np.sqrt(np.mean(error[:, [3, 5]]**2))),
                    "target_cell_x_z_zero_edge_rmse": float(np.sqrt(np.mean(error0[:, [3, 5]]**2))),
                    "six_state_rmse": np.sqrt(np.mean(error**2, axis=0)).tolist()})
result = {"schema": "hcsn-integral-identification-accounting-v1", "checks": checks,
          "all_acceptance_checks_pass": all(checks.values()),
          "unscaled_design_condition": unscaled_condition, "holdout": holdout,
          "training_rhs_calls": sum(run["rhs_calls"] for run in raw["train"]),
          "all_rhs_calls": sum(run["rhs_calls"] for run in raw["train"])+sum(h[k]["rhs_calls"] for h in raw["holdout"] for k in ("reference", "fitted", "zero_edge")),
          "inputs_sha256": {n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in ("analyze.py", "protocol.json", "identify.py", "RESULTS.json", "raw_trajectories.json.gz")}}
target = HERE/"acceptance.json"
if target.exists(): raise FileExistsError("refuse to replace accounting")
target.write_text(json.dumps(result, indent=2)+"\n")
print(json.dumps(result))
