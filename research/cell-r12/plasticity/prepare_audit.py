"""Run once AFTER all registered snapshots are frozen, BEFORE any audit rollout.

OS-backed randomness is generated without examining a single audit outcome.
The explicit assignment/seed plan must be sealed remotely before execution.
"""
import argparse
import hashlib
import json
import pathlib
import secrets

from experiment import CONDITIONS, LESIONS, source_manifest


def main():
    p = argparse.ArgumentParser()
    p.add_argument("selection", type=pathlib.Path)
    p.add_argument("output", type=pathlib.Path)
    args = p.parse_args()
    data = args.selection.read_bytes()
    artifact = json.loads(data)
    selection = artifact["result"]
    assert artifact["phase"] == "selection" and artifact["complete"] and selection["profile"] == "registered"
    assert artifact["sources"] == source_manifest()
    assert set(selection["conditions"]) == set(CONDITIONS + LESIONS)
    assert selection["replicate"] in range(4)
    task, replicate = selection["task"], selection["replicate"]
    # Exclusive creation precedes randomness: an existing plan cannot be rerolled here.
    with args.output.open("x") as handle:
        trials = []
        comparisons = [c for c in CONDITIONS + LESIONS if c != "adaptive"]
        for i in range(512):
            for control in comparisons:
                trials.append({"episode_id": f"{task}/{replicate}/{control}/{i}",
                    "comparison": control, "coin": secrets.randbits(1), "seed": secrets.randbits(64)})
        result = {"schema": "cell-r12-randomized-audit-1", "task": task, "replicate": replicate,
            "selection_sha256": hashlib.sha256(data).hexdigest(), "n_per_comparison": 512,
            "randomness": "one OS-backed coin and 64-bit environment seed per trial, after model sealing",
            "trials": trials}
        handle.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
    print(hashlib.sha256(args.output.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
