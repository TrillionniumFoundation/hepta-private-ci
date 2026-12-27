"""Summarize the retained three-seed updates and independent full replay."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path


def main(args):
    rows, sources = [], {}
    for seed in (1103, 2207, 3301):
        base = args.reports / ("seed_" + str(seed))
        files = {"seal": base / "result/CANDIDATE_SEAL.json",
                 "history": base / "result/TRIAL_HISTORY.json",
                 "replay": args.replays / ("seed_" + str(seed) + ".json"),
                 "operator": args.replays / ("seed_" + str(seed) + "_OPERATOR.json")}
        raw = {name: path.read_bytes() for name, path in files.items()}
        data = {name: json.loads(blob) for name, blob in raw.items()}
        sources[str(seed)] = {name: hashlib.sha256(blob).hexdigest() for name, blob in raw.items()}
        seal, replay = data["seal"], data["replay"]
        history = data["history"]
        counts = Counter(row["event"] for row in history)
        trials = [row for row in history if row["event"] == "trial"]
        accepted = [row for row in history if row["event"] == "accepted"]
        if (not replay["all_passed"] or data["operator"]["returncode"] != 0
                or seal["seed"] != seed or replay["seed"] != seed
                or counts["trial_started"] != len(trials)
                or replay["review_work"]["trial_replays"] != len(trials)
                or counts["full_gradient"] != 16 or len(accepted) != 16
                or replay["accepted_steps_verified"] != 16
                or sum(row["accepted"] for row in trials) != 16):
            raise ValueError("Incomplete execution/replay identity or iteration coverage")
        if seal["new_evaluation_data_read"] or seal["frozen_21_comparison_family_modified"]:
            raise ValueError("The fixed training scope changed")
        values = [seal["selected_initial_moment"]] + [row["moment"] for row in accepted]
        if any(not a > b for a, b in zip(values, values[1:])):
            raise ValueError("An accepted update did not strictly lower the full training moment")
        ce = [-math.log(value) / 2 for value in values]
        if abs(ce[-1] - replay["retained_root_ce"]) > 2e-12:
            raise ValueError("Independent retained root value differs")
        rows.append({"seed": seed, "selected_initial": seal["selected_initial"],
                     "initial_root_ce": ce[0], "retained_root_ce": ce[-1],
                     "root_ce_improvement": ce[-1] - ce[0],
                     "accepted_steps": 16, "trial_count": len(trials),
                     "rejected_trials": len(trials) - 16,
                     "accepted_root_ce_path": ce,
                     "minimum_accepted_moment_decrease": min(a - b for a, b in zip(values, values[1:])),
                     "max_replay_gradient_error": replay["maximum_gradient_absolute_error"],
                     "max_replay_moment_error": replay["maximum_moment_absolute_error"],
                     "retained_row_max_errors": replay["retained_row_max_errors"],
                     "training_wall_seconds": seal["wall_seconds_before_seal_write"],
                     "training_cpu_seconds": seal["process_cpu_seconds_before_seal_write"],
                     "replay_wall_seconds": data["operator"]["wall_seconds"],
                     "replay_cpu_seconds": data["operator"]["child_cpu_seconds"],
                     "termination": seal["termination"],
                     "retained_parameter_sha256": seal["retained_parameters_sha256"]})
    report = {"schema": "hepta.ndu.full-training-monotone.summary.v1",
              "source_sha256": sources,
              "summarizer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "seeds": rows, "total_accepted_steps": sum(x["accepted_steps"] for x in rows),
              "total_trials": sum(x["trial_count"] for x in rows),
              "total_rejected_trials": sum(x["rejected_trials"] for x in rows),
              "all_three_independent_replays_passed": True,
              "scope": "Original 1078 training inputs and 320 leaves per input. Finite recorded strict improvements; no stationarity, global-parameter or new-input result.",
              "uses_reverse_mode_gradients": True,
              "job_time_sums_are_not_elapsed_session_duration": True}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"accepted": report["total_accepted_steps"], "trials": report["total_trials"],
                      "rejected": report["total_rejected_trials"], "passed": True}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--replays", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
