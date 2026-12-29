"""Expose the actual eleven trainable MM4 blocks; no optimizer or error invention."""
import numpy as np
import modal_proposals as proposal
from natural400_common import checked, owned
from multi_contract import COLUMNS, keep, array_sha


def new11_columns(result, owner, control, *, retain):
    if (result.get("schema") != "ndu.MM4.N2.five-columns.v1"
            or result.get("actuator_identity") != owner.identity
            or result.get("critic_identity") != control.identity):
        raise ValueError("Same actual full-graph owner, not a conditional gain-only result")
    current = proposal.arrays(owner, control)
    if tuple(v["name"] for v in result["columns"]) != COLUMNS:
        raise ValueError("Five ordered complete gradient columns")
    collected = []
    for record in result["columns"]:
        p = record["returned"]["parameters"]
        named = dict(zip(proposal.NAMES, (p["text_weight"], p["text_bias"],
            p["numeric_weights"][0], p["numeric_biases"][0],
            p["numeric_weights"][1], p["numeric_biases"][1],
            p["numeric_weights"][2], p["numeric_biases"][2],
            p["drive_raw"], p["critic_weight"], p["critic_bias"])))
        for name, a in named.items():
            checked(a, current[name].shape, name+" complete gradient")
        collected.append(named)
    offset = 0; layout = []; rows = []
    for name in proposal.NAMES:
        a = current[name]
        size = int(a.size)
        layout.append({"name": name, "shape": tuple(a.shape), "offset": offset,
                       "words": size, "owner_array_sha256": array_sha(a)})
        rows.append(np.stack([p[name].reshape(-1) for p in collected], axis=1))
        offset += size
    if offset != 16255:
        raise ValueError("Actual eight-generator + drive20 + critic115 capacity")
    matrix = owned(np.concatenate(rows, axis=0))
    returned = {"schema": "ndu.MM4.new11.five-gradient-columns.v1",
        "names": COLUMNS, "layout": tuple(layout), "matrix": matrix,
        "shape": (16255, 5), "actuator_identity": owner.identity,
        "critic_identity": control.identity,
        "gradient_semantics": "F64 evaluation of declared real-expression VJP",
        "uniform_gradient_error_bounds": None,
        "exact_feasible_direction_input_admitted": False,
        "fixed_old23_gradient_diagnostics_not_optimizer_variables": True,
        "foundation_encoder_parameter_gradients": None,
        "no_parameter_update": True}
    keep(retain, "full_columns.new11_complete_matrix", returned)
    return returned
