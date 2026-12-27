"""Deterministic importer controls; no real checkpoint or scientific sample."""
import copy
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from fit53_saved_importer import import_law, decode_values, validate_forward
from saved_policy_defect_decomposition import first_divergence


def fixture():
    masks = [[False, True, False, False, False, False],
             [True, False, False, False, True, True],
             [True, False, False, False, True, True]]
    law = {"posterior": [.5, .5, .5], "probability_sum_error_max": .1,
           "terminal_rewards": [[0] * 6, [0, 0, 0, 0, -1, 2], [0, 0, 0, 0, 3, -2]],
           "edges": [[[[.1, 1, .25], [.2, 2, .5]], [], []], [[], [], []], [[], [], []]]}
    return {"states": [{"tick": 0}, {"tick": 1}, {"tick": 1}], "masks": masks,
            "root": 0, "raw_laws": {"independent": law, "learned": copy.deepcopy(law)}}


def rejected(call):
    try:
        call()
    except (ValueError, AssertionError):
        return True
    raise AssertionError("malformed fixture accepted")


def main():
    world = fixture()
    graph, counts = import_law(world, "independent")
    a, b = F.from_float(.1), F.from_float(.2)
    p, q = a / (a + b), b / (a + b)
    assert graph[0][1] == (-(p / 4 + q / 2), [(1, p), (2, q)])
    left, right = [1, 4, 4], [1, 5, 5]
    # Literal saved-value controls use the original per-edge fee convention.
    lv = [p * (F(-1) - F(1, 4)) + q * (F(3) - F(1, 2)), F(-1), F(3)]
    rv = [p * (F(2) - F(1, 4)) + q * (F(-2) - F(1, 2)), F(2), F(-2)]
    result = first_divergence(graph, left, right, lv, rv)
    assert result["root_delta"] == 3 * p - 5 * q
    assert [(x["state"], x["first_hit_mass"], x["root_contribution"])
            for x in result["frontier"]] == [(1, p, 3 * p), (2, q, -5 * q)]
    # Zero mass remains a checked edge but never contributes to a frontier.
    zero = fixture()
    for raw in zero["raw_laws"].values():
        raw["edges"][0][0][0][0] = 0.
    zg, _ = import_law(zero, "independent")
    zr = first_divergence(zg, left, right, [F(5, 2), F(-1), F(3)],
                         [F(-5, 2), F(2), F(-2)])
    assert len(zr["frontier"]) == 1 and zr["frontier"][0]["state"] == 2
    cases = []
    for label, change in (
        ("negative_mass", lambda w: w["raw_laws"]["independent"]["edges"][0][0][0].__setitem__(0, -.1)),
        ("nonfinite_fee", lambda w: w["raw_laws"]["independent"]["edges"][0][0][0].__setitem__(2, float("nan"))),
        ("backward_edge", lambda w: w["raw_laws"]["independent"]["edges"][0][0][0].__setitem__(1, 0)),
        ("wrong_tick", lambda w: w["states"][1].__setitem__("tick", 2)),
        ("illegal_edge_row", lambda w: w["raw_laws"]["independent"]["edges"][0].__setitem__(1, [[1., 1, 0.]])),
        ("unknown_law_field", lambda w: w["raw_laws"]["independent"].__setitem__("extra", 1)),
    ):
        bad = fixture()
        change(bad)
        assert rejected(lambda: import_law(bad, "independent"))
        cases.append(label)
    assert rejected(lambda: first_divergence(graph, left, right, [lv[0] + 1, *lv[1:]], rv))
    cases.append("altered_saved_value")
    scores = np.zeros((3, 6))
    scores[0, 1] = 1
    arrays = {"q": scores, "actions": np.array([1, 0, 0])}
    assert validate_forward(world, arrays) == [1, 0, 0]
    assert rejected(lambda: validate_forward(world, {"q": scores, "actions": np.array([1, 4, 0])}))
    cases.append("non_first_tie_action")
    saved = {"encoding": "hex rational table and full integer indices",
             "table": [["0x1", "0x2"], ["-0x1", "0x1"]],
             "indices": {"independent": [0, 1, 0], "learned": [1, 0, 1]}}
    assert decode_values(saved, 3)["independent"] == [F(1, 2), F(-1), F(1, 2)]
    saved["indices"]["learned"][0] = -1
    assert rejected(lambda: decode_values(saved, 3))
    cases.append("negative_value_index")
    source = {}
    for path in sorted(Path(__file__).parent.glob("*.py")):
        if path.name.startswith("prior_"):
            continue
        raw = path.read_bytes()
        source[path.name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    print(json.dumps({"status": "PASS_SYNTHETIC_IMPORTER_CONTROLS", "normalization_and_edge_fee_control": True,
                      "zero_mass_control": True, "rejected_cases": cases,
                      "scope": "Synthetic importer arithmetic and rejection controls; no Hepta quality result",
                      "new_Actor": 0, "new_optimizer": 0, "new_world_sampling": 0,
                      "source": source}, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
