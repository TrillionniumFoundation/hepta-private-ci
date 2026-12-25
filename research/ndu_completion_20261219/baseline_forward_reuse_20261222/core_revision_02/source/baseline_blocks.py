"""Closed 26-array physical baseline layout; reuse bytes, never compile a new q+ table."""
from fractions import Fraction as F
import math
import numpy as np
from bounded_npz import integers
from endpoint_law import SHAPES
from exact_law import FEATURE_SHAPES, ReferenceNode
from forward_ledger import need
from baseline_state import encoded, pin

PHYSICAL = {}
for name, shape in SHAPES.items():
    for kind in ("probability", "counts"):
        PHYSICAL[name + "_" + kind] = ("<i8" if kind == "counts" else "<f8", shape)
    if name.startswith("actor_"):
        PHYSICAL[name + "_logits"] = ("<f8", shape)
for name, shape in FEATURE_SHAPES.items():
    PHYSICAL["feature_" + name] = ("<f8", shape)
PHYSICAL.update(images=("<f8", (111, 64)), h=("<f8", (16,)),
                text0_logits=("<f8", (10,)), image0_logits=("<f8", (64,)))
PHYSICAL.update({ "leaf_" + name: ("<i8", (320,))
                  for name in ("token", "macs", "image_index", "route") })
DERIVED = {k: ("<f8", (320,)) for k in ("quality", "reward", "correct", "pixel_error")}
DERIVED["qplus_numerators_u64"] = ("<u8", (320, 4))
INVENTORY = {"input_index.npy", "ids.npy"} | {
    role + "_" + name + ".npy" for role in ("baseline", "candidate") for name in PHYSICAL | DERIVED}
LAYOUTS = {"input_index.npy": ("<i8", (32,)), "ids.npy": ("<i8", (32,))}
LAYOUTS.update({"baseline_" + name + ".npy": (dtype, (32,) + shape)
                for name, (dtype, shape) in PHYSICAL.items()})


def array_pins(arrays):
    need(set(PHYSICAL) <= set(arrays), "all_cached_physical_arrays_present")
    answer = {}
    for name, (dtype, shape) in PHYSICAL.items():
        value = arrays[name]
        need(type(value) is np.ndarray and value.shape == shape and value.dtype.str == dtype
             and value.flags.c_contiguous, "physical_cache_array_layout:" + name)
        answer[name] = dict(dtype=dtype, shape=list(shape), **pin(value.tobytes()))
    need(len(answer) == 26 and sum(v["bytes"] for v in answer.values()) == 171952,
         "complete_physical_baseline_byte_count")
    return answer


def load(raw, start, ids, work, checkpoint):
    values, evidence = work.selected(raw, INVENTORY, LAYOUTS, checkpoint)
    need(integers(values["input_index.npy"]) == list(range(start, start + 32))
         and integers(values["ids.npy"]) == list(ids[start:start + 32]),
         "same_origin_volume_ID_order")
    return values, evidence


def row(values, offset):
    need(type(offset) is int and 0 <= offset < 32, "baseline_cache_row_offset")
    arrays = {}
    for name, (dtype, shape) in PHYSICAL.items():
        length = 8 * math.prod(shape)
        payload = values["baseline_" + name + ".npy"][offset * length:(offset + 1) * length]
        need(len(payload) == length, "entire_origin_physical_row")
        arrays[name] = np.frombuffer(payload, dtype=dtype).reshape(shape).copy()
    return arrays


def registry(record, arrays):
    nodes = record["nodes"]
    need(len(nodes) == 141 and all(n["returned"] is True for n in nodes),
         "cached_complete_original_node_evidence")
    result = {name: [] for name in SHAPES}
    for node in nodes:
        family, position = node["family"], node["position"]
        need(family in result and position == len(result[family]), "cached_node_order")
        table = node["compiled"]
        weights, total = table["weights"], table["total_weight"]
        need(type(total) is int and total > 0 and all(type(w) is int and w >= 0 for w in weights)
             and sum(weights) == total, "cached_exact_probability_weights")
        record["cached_reference_nodes"]["attempted"] += 1
        result[family].append(ReferenceNode(tuple(F(w, total) for w in weights), tuple(table["counts"])))
        record["cached_reference_nodes"]["returned"] += 1
    need(all(len(result[n]) == math.prod(s[:-1]) for n, s in SHAPES.items()),
         "complete_cached_reference_registry")
    return result
