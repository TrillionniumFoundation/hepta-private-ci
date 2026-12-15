"""Exercise snapshot preservation on the actual R12 closed-loop learner.

These fixed test seeds only check implementation behavior. They are not the
registered randomized audit and supply no comparative effectiveness evidence.
"""
import argparse
import hashlib
import importlib.util
import json
import platform
from pathlib import Path

from protocol import digest
from retention import fork_task, preserve

HERE = Path(__file__).resolve().parent


def load_model():
    path = HERE.parent/"plasticity/model.py"
    spec = importlib.util.spec_from_file_location("credit_plasticity_model", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m, hashlib.sha256(path.read_bytes()).hexdigest()


def run():
    m, sha = load_model()
    initial = m.empty_snapshot("MountainCar-v0")
    warmup = m.execute_episode(initial, "MountainCar-v0", m.seed_for("credit-implementation", "warmup"))
    parent = warmup["final_snapshot"]
    grown, work = m.mutate(parent, "grow_error")
    child, _ = m.mutate(grown, "alpha_up")
    assert len(child["centers"]) > len(parent["centers"])
    assert child["program"]["alpha"] != parent["program"]["alpha"]
    root = dict(schema=1, engine=dict(model=sha, python=platform.python_version(), numpy=m.np.__version__),
                environment=[sha, "Control"],
                rng_rule="seed_for('policy', seed)", resource_rule={k: m.operation_bounds(k) for k in m.TASKS},
                tasks={"CartPole-v1": m.empty_snapshot("CartPole-v1"), "MountainCar-v0": parent})
    successor = fork_task(root, "MountainCar-v0", child)
    saved = digest(root)
    checks = preserve(root, successor, ("CartPole-v1",))
    assert checks["CartPole-v1"]["equal"]
    old_paths = []
    for i in range(4):
        seed = m.seed_for("credit-implementation", "retained", i)
        before = m.execute_episode(root["tasks"]["CartPole-v1"], "CartPole-v1", seed)
        after = m.execute_episode(successor["tasks"]["CartPole-v1"], "CartPole-v1", seed)
        for key in ("reward_01", "steps", "op_counts", "trajectory_digest", "final_state_digest", "final_snapshot"):
            assert before[key] == after[key]
        old_paths.append(dict(seed=seed, steps=before["steps"], trajectory=before["trajectory_digest"]))
    assert digest(root) == saved
    seed = m.seed_for("credit-implementation", "changed-optimizer")
    before = m.execute_episode(parent, "MountainCar-v0", seed)
    after = m.execute_episode(child, "MountainCar-v0", seed)
    assert before["final_state_digest"] != after["final_state_digest"]
    occupied = len(child["centers"])
    new_weights = [r[512:512+occupied] for r in after["final_snapshot"]["weights"]]
    assert any(v != 0 for row in new_weights for v in row)
    for result in (warmup, before, after):
        assert all(result["op_counts"][k] <= cap for k, cap in m.operation_bounds("MountainCar-v0").items())
    return dict(model_sha256=sha, task_binding=checks, retained_paths=old_paths,
                parent_program=parent["program"], child_program=child["program"],
                parent_features=len(parent["centers"]), child_features=occupied,
                construction_distance_coordinates=work,
                parent_trace=before["trajectory_digest"], child_trace=after["trajectory_digest"],
                new_weight_coordinates_nonzero=sum(v != 0 for row in new_weights for v in row),
                evaluation_claim=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    data = run()
    path = HERE/"bridge.json"
    if args.generate:
        path.write_text(json.dumps(data, sort_keys=True, indent=2)+"\n")
    assert json.loads(path.read_text()) == data
    print("closed-loop binding passed", data["model_sha256"], len(data["retained_paths"]))
