"""Frozen mathematical inputs only; importing this file runs no candidate code."""
from copy import deepcopy


def leaf(value, terminal=None):
    return {"critic": value, "terminal": terminal or [value, value], "actions": []}


def action(name, children, probabilities=None):
    return {"name": name, "children": children,
            "probabilities": probabilities or ["1"], "fee": ["0", "0"]}


def internal(actions):
    return {"critic": "-1/2", "terminal": None, "actions": actions}


def tree(nodes, depth, policy=None):
    return {"nodes": nodes, "maximum_depth": depth, "supplied_policy": policy}


def inputs():
    standalone = [
        ("P01", ["0", "0", "0", "0"], ["0", "0"]),
        ("P02", ["-4", "-4", "16", "16"], ["0", "0"]),
        ("P03", ["-1", "-1", "1", "1"], ["1/32", "1/32"]),
        ("P04", ["-4", "0", "0", "16"], ["0", "1/32"]),
        ("P05", ["-4", "0", "0", "2"], ["0", "0"]),
        ("P06", ["-4", "0", "4", "4"], ["0", "0"]),
        ("P07", ["-8", "1", "-1", "32"], ["-1", "1"]),
        ("P08", ["-1/3", "-1/3", "1/9", "1/9"], ["1/96", "1/96"]),
    ]
    p11 = tree([internal([action("first", [1]), action("second", [2])]),
                leaf("-1/2"), leaf("-3/4")], 1)
    p14 = deepcopy(p11)
    p14["supplied_policy"] = [1, None, None]
    p15_second = deepcopy(p11)
    p15_second["nodes"][1]["critic"] = "-1/4"
    trees = {
        "P09": tree([leaf("-1/2", ["-3/4", "-1/4"])], 0),
        "P10": tree([internal([action("only", [1])]), leaf("-1/2")], 1),
        "P11": p11,
        "P12": tree([internal([action("mixed", [1, 3], ["1/2", "1/2"])]),
                     leaf("0"), leaf("-1"), internal([action("deep", [2])])], 2),
        "P13": tree([internal([action("tie_first", [1]), action("tie_second", [2])]),
                     leaf("-1"), leaf("-1")], 1),
        "P14": p14,
        "P15": {"metadata_only": [deepcopy(p11), p15_second]},
        "P16": tree([leaf("-1/2", ["-4", "0"])], 0),
    }
    expected_negative = {
        "N01": "UNKNOWN_INPUT", "N02": "UNKNOWN_INPUT", "N03": "INPUT_REJECTED",
        "N04": "INPUT_REJECTED", "N05": "INPUT_REJECTED", "N06": "EMPTY_MOMENT_SET",
        "N07": "EMPTY_MOMENT_SET", "N08": "UNKNOWN_INPUT", "N09": "INPUT_REJECTED",
        "N10": "INPUT_REJECTED", "N11": "INPUT_REJECTED", "N12": "INPUT_REJECTED",
        "N13": "INPUT_REJECTED", "N14": "INPUT_REJECTED", "N15": "INPUT_REJECTED",
        "N16": "TIMED_OUT",
    }
    return {"schema": "hepta.momentbox.qualification.inputs.v1",
            "standalone": {key: {"moments": box, "fee": fee} for key, box, fee in standalone},
            "trees": trees, "negative_statuses": expected_negative,
            "expected_policies": {"P09": [None], "P10": [0, None],
                "P11": [0, None, None], "P12": [0, None, None, 0],
                "P13": [0, None, None], "P14": [1, None, None], "P16": [None]}}
