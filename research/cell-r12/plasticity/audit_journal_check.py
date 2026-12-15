"""Stop at the initial journal callback; run zero environment episodes."""
import json
import pathlib

from experiment import CONDITIONS, LESIONS, audit, packed
from model import digest, empty_snapshot


class JournalReached(Exception):
    pass


def main():
    state = empty_snapshot("CartPole-v1")
    selection = {"profile": "registered", "task": "CartPole-v1", "replicate": 0,
        "conditions": {name: {"snapshot": packed(state), "snapshot_digest": digest(state)}
                       for name in CONDITIONS + LESIONS}}
    plan = {"task": "CartPole-v1", "replicate": 0, "n_per_comparison": 512,
        "trials": [{"episode_id": f"CartPole-v1/0/{c}/{i}", "comparison": c, "coin": i % 2, "seed": 0}
                   for i in range(512) for c in CONDITIONS + LESIONS if c != "adaptive"]}
    callbacks = []
    def checkpoint(value):
        assert value["rows"] == [] and value["trial_interval"] == [0, 256]
        callbacks.append(value)
        raise JournalReached
    try:
        audit(selection, plan, checkpoint, 0, 256)
    except JournalReached:
        pass
    else:
        raise AssertionError("initial journal callback was not reached")
    assert len(callbacks) == 1
    result = {"passed": True, "kind": "synthetic_initial_journal_check",
              "environment_episodes_executed": 0, "callbacks": 1,
              "original_plan_trials": callbacks[0]["plan_total_trials"]}
    pathlib.Path(__file__).with_name("audit_journal_checks.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
