"""Check the new joint bound on the same seven artificial models, not new data."""
from dataclasses import asdict
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import sys

from affine_portfolio_improvement import Band, improve
from affine_portfolio_tight_gain import tighten
from qualify_affine_improvement import concrete_models, fixture, path_value, wire


def main():
    cases = [
        fixture("root-and-descendant", Band(0, Q(1, 8)), Q(1, 16), Q(1, 4)),
        fixture("uncertain-discount", Band(0, Q(1, 8)), Q(1, 16), Q(1, 4), discount=Band(Q(3, 4), 1)),
        fixture("descendant-only", Band(Q(1, 2), Q(1, 2)), Q(1, 4), Q(1, 4)),
        fixture("ties-preserve-baseline", Band(Q(1, 2), Q(1, 2)), Q(0), Q(0)),
        fixture("zero-reach-positive-local", Band(1, 1), Q(2), Q(1, 4), root_left=Band(0, 0)),
        fixture("overlapping-terminal-envelope", Band(0, Q(1, 8)), Q(1, 16), Q(1, 4), terminal_width=Q(1)),
        fixture("negative-continuation", Band(0, Q(1, 8)), Q(1, 16), Q(1, 4), discount=Band(Q(1, 2), 1), negative=True),
    ]
    records = []
    for problem in cases:
        old = improve(problem)
        result = tighten(problem)
        assert result["selected_policy"] == old["selected_policy"]
        assert result["initial_gain_lower"] >= old["initial_gain_lower"] >= 0
        baseline = {k: n.baseline for k, n in problem.histories.items()}
        corners = []
        for number, model in enumerate(concrete_models(problem)):
            gains = {}
            for key in problem.histories:
                gains[key] = (path_value(problem, model, result["selected_policy"], key)
                              - path_value(problem, model, baseline, key))
                assert gains[key] >= result["gain_lower_by_history"][key]
            corners.append({"corner": number, "all_original_coordinates": [
                {"coordinate": key, "value": value} for key, value in sorted(model.items())],
                "actual_gain_by_history": gains})
        records.append({"complete_input_model": asdict(problem), "result": result,
                        "corner_count": len(corners), "corners": corners})
    # Hand-derived correlated extrema, independent of the tightening implementation.
    assert records[0]["result"]["initial_gain_lower"] == Q(11, 32)
    assert records[1]["result"]["initial_gain_lower"] == Q(15, 128)
    assert records[6]["result"]["initial_gain_lower"] == Q(11, 32)
    assert records[3]["result"]["initial_gain_lower"] == records[4]["result"]["initial_gain_lower"] == 0
    files = []
    for name in ("affine_portfolio_improvement.py", "affine_portfolio_tight_gain.py",
                 "qualify_affine_improvement.py", "qualify_affine_tight_gain.py"):
        raw = (Path(__file__).parent/name).read_bytes()
        files.append({"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    data = {"schema": "hepta.affine-joint-gain.synthetic-qualification.v1", "status": "PASS",
            "scope": "SAME_SEVEN_ARTIFICIAL_MODELS_SECOND_METHOD_NOT_NEW_DATA",
            "source_pins": files, "model_calls": 0, "held_out_data_reads": 0,
            "deployment_admissions": 0, "records": records}
    with Path(sys.argv[1]).open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(wire(data), sort_keys=True, separators=(",", ":"))+"\n")
    print(json.dumps({"status": "PASS", "same_history_models": 7,
                      "same_concrete_corners": sum(x["corner_count"] for x in records),
                      "policy_changes": 0, "model_calls": 0, "result": sys.argv[1]}))


if __name__ == "__main__":
    main()
