"""Preserve the strict capacity witness under the actual host Q20 readout rules."""
import hashlib
import json
import pathlib
import sys

import numpy as np

sys.dont_write_bytecode = True
FOLDER = pathlib.Path(__file__).resolve().parent
NATIVE = FOLDER.parent / "native"
sys.path.insert(0, str(NATIVE))
from bridge import FixedLearner, quantize
from kernels import Q
from model import Control, Learner, empty_snapshot, mutate


def main():
    assert Q == 2 ** 20
    evidence = json.loads((FOLDER / "capacity_observed.json").read_text())
    rows = []
    for witness in evidence["witnesses"]:
        task = witness["task"]
        observations = [Control(task, seed).observe() for seed in witness["initial_state_seeds"]]
        base = Learner(empty_snapshot(task))
        x, left_base = base.features(observations[0])
        _, right_base = base.features(observations[1])
        np.testing.assert_array_equal(quantize(left_base), quantize(right_base))
        snapshot = empty_snapshot(task)
        snapshot["memory"] = [[1., *x.tolist()]]
        snapshot, _ = mutate(snapshot, "grow_error")
        model = FixedLearner(snapshot)
        features = [model.features(o)[1] for o in observations]
        local_q = [int(quantize(phi)[512]) for phi in features]
        threshold_q = sum(local_q) // 2
        assert local_q[0] > threshold_q > local_q[1]
        weights = np.zeros_like(model.wq)
        weights[0, 512], weights[1, -1] = Q, threshold_q
        if model.actions == 3:
            weights[2, -1] = -Q
        snapshot["weights"] = (weights.astype(np.float64) / Q).tolist()
        model = FixedLearner(snapshot)
        values = [quantize(model.values(phi)).tolist() for phi in features]
        assert int(np.argmax(values[0])) == 0 and int(np.argmax(values[1])) == 1
        rows.append({"task": task, "initial_state_seeds": witness["initial_state_seeds"],
            "local_q20": local_q, "threshold_q20": threshold_q,
            "positive_margins_q20": [local_q[0]-threshold_q, threshold_q-local_q[1]],
            "action_values_q20": values, "greedy_actions": [0, 1], "max_abs_weight_q20": Q})
    output = {"passed": True, "kind": "fixed_point_capacity_witness_not_reward_audit", "scale": Q,
        "scope": "bridge quantization and integer host readout; no assertion of a fully HIA perceptual/readout pipeline",
        "sources": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in (FOLDER / "model.py", NATIVE / "bridge.py", NATIVE / "kernels.py")},
        "witnesses": rows}
    (FOLDER / "capacity_q20.json").write_text(json.dumps(output, sort_keys=True, indent=2) + "\n")
    print(json.dumps(output, sort_keys=True))


if __name__ == "__main__":
    main()
