"""Independent adapter mapping checks; no old validator or quantizer entry."""
from fractions import Fraction
from .q_anchors import check_anchor
from .q_contract import SYNTHETIC_EVIDENCE, SYNTHETIC_SOURCE
from .q_decode import record
from .q_io import identity
from .q_reference import reference
from .q_wires import binding_json, wire_identity

D = "dyadic_endpoint_v1.contract."
P = "affine_observation_floor_v1.contract."

def shape(value, dimensions, budget):
    if not dimensions:
        return
    budget.require(type(value) is tuple and len(value) == dimensions[0], "adapter axis shape")
    for child in value:
        shape(child, dimensions[1:], budget)

def compare_row(values, directions, old, new, quantum, r, budget):
    shape(values, (len(old),), budget)
    shape(directions, (len(old),), budget)
    for index in range(len(old)):
        budget.require(type(values[index]) is Fraction and type(directions[index]) is Fraction,
                       "adapter rational coordinate")
        budget.require(values[index] == Fraction(old[index], quantum), "adapter base coordinate")
        budget.require(directions[index] == Fraction((new[index] - old[index]) * (1 << r), quantum),
                       "adapter secant coordinate")

def check_adapter(case_id, supplied, returned, budget):
    supplied = record(supplied, D + "QuantizedBridge", budget)
    result = record(returned, "affine_observation_floor_v1.bridge.BoundFloorRequest", budget)
    budget.require(result["original_wire_bytes_verified"] is False, "not an upstream wire proof")
    budget.require(result["scope"] == "DYADIC_GRID_AND_BACKEND_NUMERIC_BINDING_ONLY",
                   "adapter scope")
    spec = record(result["request"], P + "FloorRequest", budget)
    backend = record(supplied["backend"], "joint_mass_trainable_critic_v1.contract.JointDirection", budget)
    original_binding = record(supplied["binding"], D + "SourceBinding", budget)
    binding = binding_json(spec["binding"], budget)
    for key in original_binding:
        if key != "upstream_error_wire":
            budget.require(binding[key] == original_binding[key], "forwarded generation binding")
    budget.require(original_binding["upstream_error_wire"] is None, "synthetic upstream error unknown")
    for key, literal in (("source", SYNTHETIC_SOURCE), ("evidence", SYNTHETIC_EVIDENCE)):
        budget.require(supplied[key + "_wire"] == (literal,), "synthetic wire literal")
        got = wire_identity(supplied[key + "_identity"], budget)
        budget.require(got == identity(literal), "synthetic declared identity")
        budget.require(binding["upstream_" + key + "_identity"] == supplied[key + "_identity"],
                       "forwarded declared identity")
    budget.require((spec["q"], spec["r"], spec["outcome_ids"]) ==
                   (supplied["q"], supplied["r"], backend["outcome_ids"]), "adapter profile mapping")
    ref = reference(result["request"], budget)
    check_anchor(case_id, ref, budget)
    n, y, quantum, r = ref["N"], ref["Y"], ref["Q"], spec["r"]
    endpoints = []
    for name in ("base", "end"):
        endpoint = record(spec[name], P + "CountEndpoint", budget)
        grid = record(supplied[name + "_grid"], D + "EndpointGrid", budget)
        budget.require(endpoint["belief"] == grid["belief"] and endpoint["kernel"] == grid["kernel"],
                       "all endpoint coordinates forwarded")
        shape(grid["critics"], (y, n, n), budget)
        budget.require(all(x == -quantum for matrix in grid["critics"] for row in matrix for x in row),
                       "synthetic critic grid")
        endpoints.append(endpoint)
    old, new = endpoints
    budget.require(backend["feasible_radius"] == Fraction(1, 1 << r), "adapter radius")
    compare_row(backend["belief"], backend["belief_direction"],
                old["belief"], new["belief"], quantum, r, budget)
    for key in ("kernel", "kernel_direction"):
        shape(backend[key], (n, n, y), budget)
    for i in range(n):
        for j in range(n):
            compare_row(backend["kernel"][i][j], backend["kernel_direction"][i][j],
                        old["kernel"][i][j], new["kernel"][i][j], quantum, r, budget)
    for key, expected in (("critics", Fraction(-1)), ("critic_direction", Fraction(0))):
        shape(backend[key], (y, n, n), budget)
        budget.require(all(type(x) is Fraction and x == expected
                           for matrix in backend[key] for row in matrix for x in row),
                       "synthetic critic fields are complete")
    budget.require(supplied["execution_authority"] == "DENY_ALL"
                   and supplied["full_host_cost"] is None and supplied["physical_calibration"] is None
                   and supplied["upstream_error_evidence_verified"] is None,
                   "synthetic bridge grants no execution or calibration")
    declared = record(supplied["work"], D + "WorkSnapshot", budget)
    budget.require(declared == {
        "attempts": 0, "completed": 0, "by_kind": (), "operation_limit": 65536,
        "elapsed_ns": 0, "deadline_ns": 0, "expired": False, "maximum_integer_bits_observed": 0,
    }, "synthetic work is a declaration only")
    return {"reference": ref, "work": result["work"],
            "upstream_authenticity_verified": False, "synthetic_bridge": True}
