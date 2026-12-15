"""Restore the unchanged author rule from the same observed history; no new rollout."""
import argparse
import hashlib
import json
import pathlib

from capacity_check import author_schedule
from experiment import unpacked
from model import OPERATORS, digest, mutate


def worker_view(snapshot):
    return {k: v for k, v in snapshot.items() if k not in ("author_sum", "author_count", "generation")}


def inspect_selection(artifact):
    selection = artifact["result"]
    reports = []
    for condition in ("adaptive", "fixed_author", "direct_search", "fixed_dictionary"):
        if condition not in selection["conditions"]:
            continue
        state = unpacked(selection["conditions"][condition]["snapshot"])
        counts, sums = [0] * 8, [0.] * 8
        rows = [r for r in selection["selection_records"] if r["condition"] == condition]
        generations = sorted({r["generation"] for r in rows})
        for generation in generations:
            records = [r for r in rows if r["generation"] == generation]
            proposals = [r["operator"] for r in records if "operator" in r]
            adopted = [r for r in records if "adopted" in r]
            if len(adopted) != 1 or len(proposals) != 4 or proposals[0] != "identity":
                raise ValueError("incomplete historical candidate block")
            values = adopted[0]["selection_means"]
            for j, operator in enumerate(proposals[1:], 1):
                i = OPERATORS.index(operator)
                sums[i] += values[j] - values[0]
                counts[i] += 1
        assert counts == state["author_count"] and sums == state["author_sum"]
        current = author_schedule(state["author_count"], state["author_sum"])
        restored = author_schedule(counts, sums)
        reset = author_schedule([0] * 8, [0.] * 8)
        fixed = [(3 * state["generation"] + i) % 8 for i in range(3)]
        emitted = {}
        for name, schedule in (("current_ucb", current), ("restored_rule_same_history", restored),
                               ("reset_private_statistics", reset), ("fixed_schedule", fixed)):
            children = [state] + [mutate(state, OPERATORS[i])[0] for i in schedule]
            emitted[name] = {"operators": [OPERATORS[i] for i in schedule],
                "worker_state_digests": [digest(worker_view(child)) for child in children],
                "distinct_state_upper_bound": len({digest(worker_view(child)) for child in children})}
        assert emitted["current_ucb"] == emitted["restored_rule_same_history"]
        reports.append({"condition": condition, "common_parent_digest": digest(worker_view(state)),
            "archive_digest": digest(rows), "reconstructed_counts": counts, "reconstructed_sums": sums,
            "same_information_restoration_identical": True, "proposal_comparison": emitted})
    return {"kind": "same_parent_author_reconstruction_not_reward_audit", "task": selection["task"],
            "replicate": selection["replicate"], "profile": selection["profile"], "reports": reports}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("selection", type=pathlib.Path)
    p.add_argument("--output", type=pathlib.Path, required=True)
    args = p.parse_args()
    raw = args.selection.read_bytes()
    result = inspect_selection(json.loads(raw))
    result["selection_sha256"] = hashlib.sha256(raw).hexdigest()
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "parents_checked": len(result["reports"]),
                      "all_restored_equal": all(r["same_information_restoration_identical"] for r in result["reports"])}))


if __name__ == "__main__":
    main()
