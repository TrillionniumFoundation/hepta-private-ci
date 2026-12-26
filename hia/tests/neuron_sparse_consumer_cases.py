"""Complete public sparse API cases with real predecessor and digest construction."""

import copy
import struct

from neuron_sparse_cases import H, Q, cases

MAX = (1 << 64)-1


def base(name):
    return {"name": name, "width": 5, "top_k": 1, "rates": [Q//2]*6,
            "minimum": -H, "maximum": H, "edges": [],
            "drive": [Q, Q, 0, 0, 0], "prediction": [0]*5, "steps": 3}


def from_frame(frame, name):
    values = list(struct.unpack("<" + "Q"*(len(frame)//8), frame))
    signed = lambda value: value if value < (1 << 63) else value-(1 << 64)
    width, top_k, edge_count = values[1:4]
    edges = [values[13+7*width+3*i:13+7*width+3*i+3] for i in range(edge_count)]
    # Raw ABI additionally permits repeated edges; full SparseConfig rejects
    # them and is covered explicitly below instead of faking a valid config.
    if len({tuple(edge[:2]) for edge in edges}) != len(edges):
        return None
    return {"name": name, "width": width, "top_k": top_k, "rates": values[5:11],
            "minimum": signed(values[11]), "maximum": signed(values[12]), "edges": edges,
            "drive": list(map(signed, values[13:13+width])),
            "prediction": list(map(signed, values[13+width:13+2*width])),
            "steps": 3}


def consumer_cases():
    result = []
    for index, frame in enumerate(cases()):
        if index % 2:
            continue
        value = from_frame(frame, f"successor-{index}")
        if value is not None:
            result.append(value)
    def add(name, mutation, steps=3, **extra):
        case = base(name)
        case.update(extra)
        case["steps"] = steps
        case["mutation"] = mutation
        result.append(case)
    for width, top_k in ((0, 1), (4, 1), (257, 3), (5, 0), (5, 2), (256, 1),
                         (256, 2), (256, 52), (5, MAX)):
        add(f"invalid-dimensions-{width}-{top_k}",
            {"config": {"width": width, "top_k": top_k}}, 1)
    for field in ("model", "normalization"):
        add("zero-config-"+field, {"config": {field: "zero"}}, 1)
    for field in ("temporal_decay", "inhibition_gain", "activity_decay", "target_activity",
                  "threshold_rate", "eligibility_decay"):
        for value in (-1, Q+1, -(1 << 63), (1 << 63)-1):
            add(f"invalid-rate-{field}-{value}", {"config": {field: value}}, 1)
    for patch in ({"minimum": -H-1}, {"maximum": H+1}, {"minimum": 1, "maximum": 0}):
        add("invalid-threshold-"+str(patch), {"config": patch}, 1)
    for edges in ([[0, 0, 0]], [[5, 0, Q]], [[0, 5, Q]], [[0, 1, -1]],
                  [[0, 1, Q+1]], [[0, 1, Q], [0, 1, 0]],
                  [[0, 1, Q], [2, 1, 1]], [[0, 1, 0]]*4097):
        add("invalid-edges-"+str(len(result)), {"config": {"edges": edges}}, 1)
    for field in ("scope", "objective", "ndu", "body", "input"):
        add("zero-input-"+field, {"tick": {field: "zero"}})
    for field in ("drive", "prediction"):
        for values in ([], [0]*4, [0]*6, [-H-1]+[0]*4, [H+1]+[0]*4,
                       [-(1 << 63)]+[0]*4, [(1 << 63)-1]+[0]*4):
            add("invalid-vector-"+field+"-"+str(len(result)), {"tick": {field: values}})
    add("damaged-checkpoint", {"corrupt_prior": True})
    for field in ("model", "normalization"):
        add("changed-config-"+field, {"config": {field: "changed-"+field}})
    add("changed-generation", {"config": {"generation": 2}})
    add("changed-rate", {"config": {"temporal_decay": Q//2+1}})
    for field in ("scope", "objective", "body"):
        add("changed-lineage-"+field, {"tick": {field: "changed-"+field}})
    for sequence in (0, 2, MAX):
        add("initial-sequence-"+str(sequence), {"tick": {"sequence": sequence}}, 1)
    for sequence in (0, 1, 2, 4, MAX):
        add("successor-sequence-"+str(sequence), {"tick": {"sequence": sequence}})
    add("exhausted-sequence", {"prior_sequence_max": True, "tick": {"sequence": 0}})
    add("initial-zero-clock", {"tick": {"clock": 0}}, 1)
    for clock in (0, 1, 1999, 2000):
        add("successor-clock-"+str(clock), {"tick": {"clock": clock}})
    add("max-clock-then-next", {"tick": {"clock": MAX}}, 2, clocks=[MAX-1, MAX])
    add("max-clock-repeated", {"tick": {"clock": MAX}}, 2, clocks=[MAX, MAX])
    add("generation-max", {}, 3, generation=MAX)
    add("ndu-changes-accepted", {"tick": {"ndu": "new-ndu"}})
    add("input-changes-accepted", {"tick": {"input": "new-features"}})
    for name, mutation, expected in (
        ("config-before-input-and-frontier",
         {"config": {"top_k": 0}, "tick": {"drive": [], "sequence": 0}, "corrupt_prior": True},
         "InvalidConfig"),
        ("input-before-frontier",
         {"tick": {"scope": "zero", "sequence": 0}, "corrupt_prior": True}, "InvalidInput"),
        ("checkpoint-before-config-drift",
         {"config": {"generation": 2}, "tick": {"body": "changed"}, "corrupt_prior": True},
         "InvalidCheckpoint"),
        ("config-before-scope", {"config": {"generation": 2}, "tick": {"body": "changed"}},
         "ConfigDrift"),
        ("scope-before-sequence", {"tick": {"body": "changed", "sequence": 0, "clock": 0}},
         "ScopeDrift"),
        ("sequence-before-clock", {"tick": {"sequence": 0, "clock": 0}}, "Sequence"),
    ):
        add(name, mutation)
        result[-1]["expected_error"] = expected
    for case in result:
        if "expected_error" not in case:
            case["expected_error"] = None
    return copy.deepcopy(result)
