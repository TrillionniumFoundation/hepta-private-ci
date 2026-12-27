"""Check data encoding, count provenance and configuration rejection before T6."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random

from observed_model import CONFIDENCE, Counts, EPISODE_BYTES, HORIZON, environment, observed_models, sample_episode


def main():
    counts = Counts()
    for symbol in range(8):
        counts.observe(bytes([0, *([symbol] * HORIZON), 1]))
    actual = counts.snapshot()
    assert actual["episodes"] == 8 and actual["initial0"] == 8
    assert actual["visits"] == [[22, 22], [18, 18]]
    assert actual["next0"] == [[20, 20], [0, 0]]
    assert actual["reward_positive"] == [[11, 11], [9, 9]]
    assert actual["terminal_visits"] == [4, 4] and actual["terminal_positive"] == [4, 4]
    rejected = 0
    for bad in (bytes(EPISODE_BYTES - 1), bytes([2] + [0] * (EPISODE_BYTES - 1)),
                bytes([0, 8] + [0] * (EPISODE_BYTES - 2)), bytes([0] * (EPISODE_BYTES - 1) + [2])):
        before = counts.snapshot()
        try:
            counts.observe(bad)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("Malformed trajectory accepted")
        assert counts.snapshot() == before
    spec = environment(1)
    rng = random.Random(2)
    generated = [sample_episode(spec, rng) for _ in range(16)]
    replay = Counts()
    for episode in generated:
        assert len(episode) == EPISODE_BYTES
        replay.observe(episode)
    point, box = observed_models(replay.snapshot(), Fraction(3, 20), CONFIDENCE)
    assert all(sum(row) == 1 for state in point["transition"] for row in state)
    changed = dict(CONFIDENCE, log_upper=1)
    try:
        observed_models(replay.snapshot(), Fraction(3, 20), changed)
    except ValueError:
        rejected += 1
    else:
        raise AssertionError("Changed confidence configuration accepted")
    result = {"schema": "hepta.cell.T6.trajectory-contract.v1", "passed": True,
              "all_eight_step_symbols_checked": True, "manual_count_fields_exact": True,
              "rejected_malformed_or_weakened_inputs": rejected, "generated_structure_episodes": 16,
              "training_runs": 0, "native_calls": 0, "statistical_coverage_experiment": False,
              "source_identities": {n: hashlib.sha256((Path(__file__).parent / n).read_bytes()).hexdigest()
                                    for n in ("observed_model.py", "trajectory_contract_checks.py", "interval_credit.py")}}
    with (Path(__file__).parent / "TRAJECTORY_CONTRACT_CHECKS.json").open("x") as out:
        json.dump(result, out, sort_keys=True, indent=2); out.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
