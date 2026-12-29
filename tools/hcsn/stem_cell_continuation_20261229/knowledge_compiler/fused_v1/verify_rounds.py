"""Direct integer comparison of retained dense and fused intermediate states."""

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from ..compiler import Network, Q


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--fused", required=True)
    args = parser.parse_args()
    baseline, fused = Path(args.baseline), Path(args.fused)
    original_path, new_path = baseline / "future_traces.json", fused / "future_traces.json"
    original = next(v for v in json.loads(original_path.read_text()) if v["id"] == "future_lengths-15004")
    new = next(v for v in json.loads(new_path.read_text()) if v["id"] == original["id"])
    network = Network.load(baseline / "capacity_n11")
    index = {a: i for i, a in enumerate(network.atoms)}
    state = [0] * len(index)
    for atom in original["facts"] + original["gates"]:
        state[index[tuple(atom)]] = Q
    if len(original["rounds"]) != len(new["fused_trace"]):
        raise AssertionError("different round count")
    checked = 0
    for dense, native in zip(original["rounds"], new["fused_trace"]):
        for atom in dense["added"]:
            state[index[tuple(atom)]] = Q
        if state != native["state_q24"]:
            raise AssertionError("dense and fused returned integer states differ")
        value = hashlib.sha256(np.asarray(state, dtype="<i8").tobytes()).hexdigest()
        if value != dense["state_sha256"] or value != native["state_sha256"]:
            raise AssertionError("retained intermediate digest mismatch")
        checked += len(state)
    result = dict(passed=True, case=original["id"], rounds=len(original["rounds"]),
                  exact_integer_coordinates=checked, direct_integer_equality=True,
                  baseline_trace_sha256=hashlib.sha256(original_path.read_bytes()).hexdigest(),
                  fused_trace_sha256=hashlib.sha256(new_path.read_bytes()).hexdigest(),
                  verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    with (fused / "round_state_review.json").open("x") as handle:
        handle.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
