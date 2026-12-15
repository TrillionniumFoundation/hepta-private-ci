"""Capacity witnesses and a non-RSI counterexample; no reward audit is run."""
import hashlib
import inspect
import json
import math
import pathlib

import numpy as np

from model import Control, Learner, TASKS, empty_snapshot, mutate


def author_schedule(counts, sums):
    priority = [(float("inf") if c == 0 else sums[i] / c + .25 * math.sqrt(math.log(2 + sum(counts)) / c), -i)
                for i, c in enumerate(counts)]
    return sorted(range(8), key=lambda i: priority[i], reverse=True)[:3]


def main():
    folder = pathlib.Path(__file__).resolve().parent
    model_sha = hashlib.sha256((folder / "model.py").read_bytes()).hexdigest()
    assert model_sha == json.loads((folder / "MANIFEST.json").read_text())["model.py"]
    witnesses = []
    for task in TASKS:
        base, seen, witness = Learner(empty_snapshot(task)), {}, None
        for seed in range(512):
            observation = Control(task, seed).observe()
            normalized, phi = base.features(observation)
            key = tuple(np.flatnonzero(phi))
            if key not in seen:
                seen[key] = (seed, observation, normalized, phi)
                continue
            old_seed, old_obs, old_x, old_phi = seen[key]
            snapshot = empty_snapshot(task)
            snapshot["memory"] = [[1., *old_x.tolist()]]
            child, _ = mutate(snapshot, "grow_error")
            enlarged = Learner(child)
            _, left = enlarged.features(old_obs)
            _, right = enlarged.features(observation)
            if left[512] - right[512] <= 1e-5:
                continue
            assert len(child["centers"]) == 1
            np.testing.assert_array_equal(old_phi, phi)
            np.testing.assert_array_equal(base.values(old_phi), enlarged.values(left))
            np.testing.assert_array_equal(base.values(phi), enlarged.values(right))
            threshold = float((left[512] + right[512]) / 2.)
            enlarged.w[:] = 0.
            enlarged.w[0, 512], enlarged.w[1, -1] = 1., threshold
            if enlarged.actions == 3:
                enlarged.w[2, -1] = -1.
            qa, qb = enlarged.values(left), enlarged.values(right)
            assert int(np.argmax(qa)) == 0 and int(np.argmax(qb)) == 1
            witness = {"task": task, "initial_state_seeds": [old_seed, seed],
                "observations": [old_obs.tolist(), observation.tolist()], "identical_base_codes": list(key),
                "birth_center": old_x.tolist(), "local_values": [float(left[512]), float(right[512])],
                "threshold": threshold, "action_values": [qa.tolist(), qb.tolist()],
                "greedy_actions": [0, 1], "max_abs_weight": 1.}
            break
        assert witness is not None
        # Code identifiers above are NumPy scalars; serialization is intentionally explicit.
        witness["identical_base_codes"] = list(map(int, witness["identical_base_codes"]))
        witnesses.append(witness)
    code_sha = hashlib.sha256(inspect.getsource(author_schedule).encode()).hexdigest()
    before, after = author_schedule([0] * 8, [0.] * 8), author_schedule([1] * 8, [0.] * 7 + [.9])
    assert before != after
    output = {"kind": "capacity_and_identification_check_not_reward_audit", "model_sha256": model_sha,
        "base_feature_class_strictly_enlarged_on_actual_reset_observations": True,
        "witnesses": witnesses, "fixed_author_counterexample": {"code_sha256": code_sha,
            "before": before, "after": after, "changed_inputs": ["author_count", "author_sum"],
            "changed_transition_program": False}}
    (folder / "capacity_observed.json").write_text(json.dumps(output, sort_keys=True, indent=2) + "\n")
    print(json.dumps(output, sort_keys=True))


if __name__ == "__main__":
    main()
