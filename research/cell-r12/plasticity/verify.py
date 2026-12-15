"""Independent upstream transition, causal state and bounded-update checks."""
import copy
import hashlib
import json
import math
import pathlib
import types

import numpy as np

from model import (DIM, TASKS, Control, Learner, digest, empty_snapshot,
                   execute_episode, mutate, operation_bounds, seed_for)


def main():
    folder = pathlib.Path(__file__).resolve().parent
    upstream = json.loads((folder / "upstream_steps.json").read_text())
    transition_checks, reset_checks, update_checks = 0, 0, 0
    for source in upstream:
        namespace = {"np": np, "math": math}
        exec(compile(source["step"], source["url"], "exec"), namespace)
        for seed in range(24):
            task = source["task"]
            own = Control(task, seed)
            reference = types.SimpleNamespace(
                state=own.state.copy(), action_space=types.SimpleNamespace(contains=lambda a: 0 <= a < TASKS[task][1]),
                force_mag=10., polemass_length=.05, total_mass=1.1, gravity=9.8 if task == "CartPole-v1" else .0025,
                length=.5, masspole=.1, tau=.02, kinematics_integrator="euler", x_threshold=2.4,
                theta_threshold_radians=12 * 2 * math.pi / 360, _sutton_barto_reward=False,
                steps_beyond_terminated=None, render_mode=None, min_position=-1.2, max_position=.6,
                max_speed=.07, goal_position=.5, goal_velocity=0., force=.001)
            rng = np.random.default_rng(seed_for("reference-actions", task, seed))
            for _ in range(TASKS[task][2]):
                action = int(rng.integers(TASKS[task][1]))
                a = own.step(action)
                b = namespace["step"](reference, action)
                np.testing.assert_allclose(a[0], b[0], rtol=0., atol=2e-7)
                np.testing.assert_allclose(own.state, reference.state, rtol=0., atol=1e-12)
                assert a[1:3] == b[1:3]
                transition_checks += 1
                if a[2] or a[3]:
                    break
            left, right = Control(task, seed), Control(task, seed)
            assert digest(left.observe().tolist()) == digest(right.observe().tolist())
            assert not np.array_equal(left.step(0)[0], right.step(TASKS[task][1] - 1)[0])
            reset_checks += 1
    rng = np.random.default_rng(444)
    for task in TASKS:
        snapshot = empty_snapshot(task)
        snapshot["memory"] = [[float(i % 7), *rng.uniform(0., 1., TASKS[task][0]).tolist()] for i in range(128)]
        snapshot["weights"] = rng.uniform(-1., 1., (TASKS[task][1], DIM)).tolist()
        for row in snapshot["weights"]:
            row[512:576] = [0.] * 64
        child, birth_work = mutate(snapshot, "grow_error")
        assert len(child["centers"]) == 8 and birth_work > 0
        parent, grown = Learner(snapshot), Learner(child)
        observation = Control(task, 51).observe()
        _, old_phi = parent.features(observation)
        _, new_phi = grown.features(observation)
        np.testing.assert_array_equal(parent.values(old_phi), grown.values(new_phi))
        for _ in range(32):
            grown.e[:] = rng.uniform(0., 1., grown.e.shape)
            grown.w[:] = rng.uniform(-1000., 1000., grown.w.shape)
            action = int(rng.integers(grown.actions))
            delta = float(rng.uniform(-100., 100.))
            e, w = grown.e.copy(), grown.w.copy()
            gamma = .99 if task == "CartPole-v1" else 1.
            scale = .2 / max(1., float(new_phi @ new_phi)) * min(5., max(-5., delta))
            for a in range(grown.actions):
                for j in range(DIM):
                    e[a, j] *= gamma * .9
                    if a == action:
                        e[a, j] = max(e[a, j], new_phi[j])
                    w[a, j] = min(1000., max(-1000., w[a, j] + scale * e[a, j]))
            grown.update(new_phi, action, delta)
            np.testing.assert_allclose(grown.e, e, rtol=0., atol=0.)
            np.testing.assert_allclose(grown.w, w, rtol=0., atol=0.)
            assert np.all((grown.e >= 0.) & (grown.e <= 1.))
            update_checks += 1
        frozen = empty_snapshot(task)
        original = digest(frozen)
        a, b = [execute_episode(frozen, task, 991) for _ in range(2)]
        a.pop("seconds"), b.pop("seconds")
        assert a == b and digest(frozen) == original
        bounds = operation_bounds(task)
        assert all(value <= bounds[key] for key, value in a["op_counts"].items())
        assert 0. <= a["reward_01"] <= 1.
    result = {"passed": True, "upstream_transitions": transition_checks,
              "action_dependent_resets": reset_checks, "independent_scalar_updates": update_checks,
              "sources": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (folder / "model.py", folder / "upstream_steps.json")}}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
