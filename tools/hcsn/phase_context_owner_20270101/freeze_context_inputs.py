"""Freeze a label-free mechanical replay of already evaluated histories."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    expected = {
        "A": "07a8efea041732c8f9bbca92d56ae3263e7dd57d6ad9911ef03f8a014ae6d8c6",
        "B": "a147a63ca1e5125570e498860c1fb2340631b42616b20cc4590c04c5ac69b41c",
    }
    histories, origins = [], []
    for node, sha in expected.items():
        path = args.run_root / f"node_{node}/data/inputs.jsonl.gz"
        assert digest(path.read_bytes()) == sha, str(path)
        counts = dict.fromkeys(("frequent", "irregular", "longer_horizon"), 0)
        with gzip.open(path, "rt") as handle:
            for line in handle:
                row = json.loads(line)
                group = row["group"]
                if counts[group] == 2:
                    continue
                counts[group] += 1
                replay_id = f"replay_{len(histories):03d}"
                histories.append({"replay_id": replay_id, "observations": row["observations"],
                                  "pending": row["pending"], "delay": row["delay"]})
                origins.append({"replay_id": replay_id, "input_file_sha256": sha,
                                "original_episode_id": row["episode_id"], "group": group})
                if all(value == 2 for value in counts.values()):
                    break
        assert all(value == 2 for value in counts.values())
    assert len(histories) == 12
    args.output.mkdir(parents=True, exist_ok=True)
    history_bytes = encoded(histories)
    runtime = "ae7d31f0a71ad8734af39e203930b322a46202cba63d5969a0d4e8aba5e0facd"
    contexts = []
    for context, filename in (("context_17", "parent.json"), ("context_29", "candidate.json")):
        raw = (args.run_root / filename).read_bytes()
        contexts.append({"context_id": context, "artifact_file": filename,
                         "artifact_sha256": digest(raw), "model_id": json.loads(raw)["identity"],
                         "runtime_id": runtime, "initial_epoch": 1})
    protocol = {
        "schema": "hepta.phase-context.mechanical-replay.v1",
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "phase contextual consumer adapter; not native HeptaCell integration",
        "owner_id": "context-replay-owner-001", "contexts": contexts,
        "histories_sha256": digest(history_bytes), "history_count": 12,
        "routing": "Each selected history is replayed in BOTH explicit caller contexts; no label/source routing",
        "selection": "First two existing histories per original group in each retained input file",
        "prediction_input_fields": ["replay_id", "observations", "pending", "delay"],
        "independent_new_task_samples": 0, "quality_policy": "No new adoption or quality inference",
        "old_adoption_sha256": digest((args.run_root / "ADOPTION_RESULT.json").read_bytes()),
        "old_adoption_status": "NoUpdate",
        "requirements": ["exact direct-model state/evidence/forecast equivalence", "context and stream isolation",
                         "explicit artifact/runtime/epoch ownership", "exact retry idempotence",
                         "wrong binding and stale token rejection without mutation", "strict epoch reset",
                         "unchanged parent/candidate artifacts and original NoUpdate"],
    }
    for name, raw in (("HISTORIES.json", history_bytes),
                      ("INPUT_ORIGINS.json", encoded(origins)),
                      ("CONTEXT_PROTOCOL.json", encoded(protocol))):
        with (args.output / name).open("xb") as handle:
            handle.write(raw)
        print(name, len(raw), digest(raw))


if __name__ == "__main__":
    main()
