"""Follow-up: Q24 rounding may turn an infeasible real ray into a feasible step."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time

from check_retention_feasibility_exact import freeze, q24_loss, require, serial


wall_start, cpu_start = time.perf_counter(), time.process_time()
scale = 1 << 24
alpha = F(1, scale)
parent = [[F(-3, 4), F(3, 4)], [F(3, 4), F(1, 4)]]
candidate = [[F(0), F(9, 16)], [F(0), F(7, 16)]]
interpolated = [[old + alpha * (new - old) for old, new in zip(oldrow, newrow, strict=True)]
                for oldrow, newrow in zip(parent, candidate, strict=True)]
frozen_parent = freeze(parent, scale)
frozen_step = freeze(interpolated, scale)
require(frozen_step == [[-3 * scale // 4 + 1, 3 * scale // 4],
                        [3 * scale // 4 - 1, scale // 4]], "exact rounded step")
require(frozen_step != frozen_parent, "this must be a nonzero edit")
groups = {"A": [(F(0), [F(1), F(0)])], "B": [(F(1), [F(1), F(0)])]}
before = {name: q24_loss(frozen_parent, rows, scale) for name, rows in groups.items()}
after = {name: q24_loss(frozen_step, rows, scale) for name, rows in groups.items()}
require(after["A"] == before["A"] == F(1, 8), "A unchanged")
require(after["B"] == 2 * (1 - F(1, scale)) ** 2 < before["B"], "B improves")
training = [(F(-1, 2), [F(0), F(1)])] * 3 + [(F(1, 2), [F(1), F(0)])] * 3
parent_training = q24_loss(frozen_parent, training, scale)
step_training = q24_loss(frozen_step, training, scale)
penalty = F(2) * sum((new - old) ** 2 for oldrow, newrow in zip(frozen_parent, frozen_step, strict=True)
                     for old, new in zip(oldrow, newrow, strict=True)) / (scale * scale)
require(step_training + penalty < parent_training, "actual integer forward objective improves")
report = {
    "status": "NONZERO_Q24_INTERPOLATION_STEP_IS_STRICTLY_FEASIBLE",
    "native_rust_execution": False,
    "original_result_preserved": True,
    "original_script_sha256": hashlib.sha256(Path(__file__).with_name("check_retention_feasibility_exact.py").read_bytes()).hexdigest(),
    "original_result_sha256": hashlib.sha256(Path(__file__).with_name("retention_feasibility_exact_result.json").read_bytes()).hexdigest(),
    "alpha": alpha,
    "frozen_parent": frozen_parent,
    "frozen_step": frozen_step,
    "before_source_losses": before,
    "after_source_losses": after,
    "actual_q24_training_loss_before": parent_training,
    "actual_q24_training_loss_after": step_training,
    "actual_q24_training_loss_plus_prior_penalty_after": step_training + penalty,
    "interpretation": "The continuous ray fails A for every positive alpha. Coordinate rounding changes that direction: biases stay fixed and slopes move one quantum. A nonzero Q24 step passes both groups. This is not evidence that backtracking always finds a useful step.",
    "wall_seconds": time.perf_counter() - wall_start,
    "cpu_seconds": time.process_time() - cpu_start,
}
target = Path(__file__).with_name("quantized_retention_step_exact_result.json")
with target.open("x", encoding="utf-8") as handle:
    json.dump(serial(report), handle, ensure_ascii=False, indent=2)
    handle.write("\n")
print(json.dumps({"output": str(target), "status": report["status"],
                  "wall_seconds": report["wall_seconds"], "cpu_seconds": report["cpu_seconds"]}))
