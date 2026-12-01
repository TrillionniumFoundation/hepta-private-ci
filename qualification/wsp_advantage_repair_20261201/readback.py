"""Verify every retained world and action using independent exact arithmetic."""
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np


def run(folder, destination):
    start = time.process_time()
    sys.path.insert(0, str(Path(__file__).parent.parent/"wsp_robust_actual_replay_20261201"))
    from validate import exact_values
    result = json.loads((folder/"RESULT.json").read_text())
    assert result["status"] == "COMPLETE" and result["worlds"] == 128
    observations = [json.loads(line) for line in (folder/"OBSERVATIONS.jsonl").read_text().splitlines()]
    assert len(observations) == 128 and [r["ordinal"] for r in observations] == list(range(128))
    arms = list(result["head_pins"])
    max_error, passes, states, total_actions, member_pins = F(0), 0, 0, 0, {}
    for row in observations:
        path = folder/f"world_{row['ordinal']:03}"
        raw = gzip.decompress((path/"graph.private.json.gz").read_bytes())
        assert hashlib.sha256(raw).hexdigest() == row["graph_sha256"]
        graph = json.loads(raw)
        with np.load(path/"arrays.private.npz", allow_pickle=False) as data:
            assert hashlib.sha256(data["hidden"].tobytes()).hexdigest() == row["hidden_sha256"]
            n = len(graph["states"])
            assert n == row["states"]
            states += n
            for arm in arms:
                actions = data[arm+"_actions"]
                scores = data[arm+"_scores"]
                assert np.isfinite(scores).all()
                predicted = np.where(graph["masks"], scores, -np.inf).argmax(1)
                assert np.array_equal(actions, predicted)
                exact = exact_values(graph, actions)
                saved = data[arm+"_values"]
                assert np.isfinite(saved).all()
                max_error = max(max_error, max(abs(v-F(float(s))) for v, s in zip(exact, saved)))
                assert float(saved[graph["initial"]]) == row["reports"][arm]["utility"]
                passes += 1
                total_actions += n
        for f in sorted(path.iterdir()):
            raw = f.read_bytes()
            member_pins[str(f.relative_to(folder))] = {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    # Recompute statistics from complete immutable observations, not summary text.
    for domain, stats in result["statistics"].items():
        for arm, actual in stats.items():
            values = [r["differences"][arm] for r in observations if r["domain"] == domain]
            assert math.fsum(values)/64 == actual["mean"]
            assert sum(v<0 for v in values) == actual["losses"]
            assert min(values) == actual["minimum"]
    verify = {"status":"COMPLETE_INDEPENDENT_EXACT_READBACK","worlds":128,"states":states,
        "exact_policy_value_passes":passes,"actions_and_values_checked":total_actions,
        "maximum_saved_value_rounding_error":float(max_error),
        "maximum_error_exact":{"numerator":str(max_error.numerator),"denominator":str(max_error.denominator)},
        "artifact_members_verified":len(member_pins),"self_cpu_seconds":time.process_time()-start,
        "additional_neural_forward_or_training":0,"new_parameter_selection":False}
    (destination/"INDEPENDENT_READBACK.json").write_text(json.dumps(verify,indent=2)+"\n")
    (destination/"WORLD_MEMBER_PINS.private.json").write_text(json.dumps(member_pins,indent=2)+"\n")
    print(json.dumps({k:v for k,v in verify.items() if k != "maximum_error_exact"}))


if __name__ == "__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))
