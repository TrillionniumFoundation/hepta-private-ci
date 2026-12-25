"""Read fixed 131-parameter arrays; never rerun that qualification or model."""
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
import json
import math
import numpy as np
from formation_forward import AffineFormationPortfolio
from preference_portfolio import DirectPreferencePortfolio
from qualification_records import save_tree


EXTRA = {
    "trace.parameters": {"actor.preference"},
    "reverse.parameters": {"actor.preference"},
    "reverse": {"direct_preference_cotangent", "non_actor_preference_cotangent"},
    "reverse.work": {"conditioning_vjp_products", "conditioning_vjp_additions", "conditioning_operation_scope"},
    "trace.work": {"direct_preference_conditioning", "conditioning_scalar_parameters",
                   "conditioning_zero_v_passthrough", "conditioning_term", "conditioning_effective_bias",
                   "conditioning_forward_products", "conditioning_forward_additions",
                   "conditioning_operation_scope", "conditioning_logit_order"}}


def load_saved(folder, case, record):
    tree = json.loads((folder/f"base_{case}.json").read_text())
    keys = []
    def visit(value):
        if isinstance(value, dict):
            if value.get("kind") == "ndarray":
                keys.append(value["key"])
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)
    visit(tree)
    with np.load(folder/f"base_{case}.npz", allow_pickle=False) as archive:
        record.require(f"zero{case}.closed_arrays", set(archive.files) == set(keys) and len(keys) == len(set(keys)))
        arrays = {name: archive[name].copy() for name in archive.files}
    return tree, arrays


def compare(record, label, live, saved, arrays, path=""):
    name = label+"."+path
    if path == "trace.configuration.0.0":
        record.require(name+".declared_profile_change", saved == AffineFormationPortfolio.profile
                       and live == DirectPreferencePortfolio.profile)
        return
    if isinstance(live, np.generic):
        live = live.item()
    if not isinstance(saved, dict):
        if isinstance(saved, float):
            record.near(name, live, saved)
        else:
            record.require(name, type(live) is type(saved) and live == saved)
        return
    kind = saved["kind"]
    if kind == "ndarray":
        old = arrays[saved["key"]]
        record.require(name+".type", isinstance(live, np.ndarray) and old.dtype.str == saved["dtype"]
                       and list(old.shape) == saved["shape"] and live.dtype == old.dtype and live.shape == old.shape)
        if old.dtype.kind in "biu" or path.startswith("trace.parameters."):
            record.require(name+".bytes", live.tobytes() == old.tobytes())
        else:
            record.near(name, live, old)
    elif kind == "dataclass":
        record.require(name+".class", is_dataclass(live) and type(live).__name__ == saved["type"])
        names = {f.name for f in fields(live) if f.name != "owner"}
        record.require(name+".fields", names == set(saved["fields"]))
        for key, value in saved["fields"].items():
            compare(record, label, getattr(live, key), value, arrays, path+"."+key)
    elif kind == "mapping":
        record.require(name+".keys", isinstance(live, Mapping)
                       and set(live) == set(saved["items"]) | EXTRA.get(path, set()))
        for key, value in saved["items"].items():
            compare(record, label, live[key], value, arrays, key if not path else path+"."+key)
    elif kind in ("tuple", "list"):
        record.require(name+".sequence", type(live).__name__ == kind and len(live) == len(saved["items"]))
        for index, value in enumerate(saved["items"]):
            compare(record, label, live[index], value, arrays, path+"."+str(index))
    else:
        raise ValueError("unknown saved tree node: "+kind)


def zero_face(model, parameters, x, u0, folder, record, case):
    zero = {name: value.copy() for name, value in parameters.items()}
    zero["actor.preference"][:] = 0.0
    trace = record.forward(model, zero, x, u0)
    reverse = record.reverse(model, trace)
    save_tree(record.output, f"zero_face_{case}", dict(trace=trace, reverse=reverse))
    tree, arrays = load_saved(folder, case, record)
    compare(record, f"zero{case}", dict(trace=trace, reverse=reverse), tree, arrays)
    old_bar = arrays[tree["items"]["reverse"]["items"]["logits_cotangent"]["key"]]
    record.near(f"zero{case}.new_v_gradient", reverse["parameters"]["actor.preference"], u0*old_bar)
    record.require(f"zero{case}.direct_u0_zero", reverse["direct_preference_cotangent"] == 0.0)
    record.require(f"zero{case}.passthrough", trace.work["conditioning_zero_v_passthrough"] is True
                   and trace.work["conditioning_forward_products"] == trace.work["conditioning_forward_additions"] == 0)
    record.stats["zero_v_faces"] += 1


def alias_and_shift(model, parameters, x, main_trace, main_reverse, record):
    observed = {}
    for kind in ("zero", "nonzero"):
        current = {name: value.copy() for name, value in parameters.items()}
        if kind == "zero":
            current["actor.preference"][:] = 0.0
        pair = []
        for tag, u0 in (("minus", -.35), ("plus", .35)):
            trace = record.forward(model, current, x, u0)
            record.near(f"alias.{kind}.{tag}.same_root_feature", trace.root_features, main_trace.root_features)
            save_tree(record.output, f"alias_{kind}_{tag}", trace)
            pair.append(trace)
            record.stats["aliasing_forwards"] += 1
        observed[kind] = pair
    minus, plus = observed["zero"]
    record.near("alias.zero.same_probability", plus.probability, minus.probability)
    minus, plus = observed["nonzero"]
    actual, expected = [], []
    for i, j in ((0, 1), (0, 2), (1, 2)):
        actual.append(math.log(plus.probability[i])-math.log(plus.probability[j])
                      -math.log(minus.probability[i])+math.log(minus.probability[j]))
        expected.append((plus.initial_preference-minus.initial_preference)
                        *(parameters["actor.preference"][i]-parameters["actor.preference"][j]))
    record.near("alias.nonzero.log_odds", actual, expected)
    record.require("alias.nonzero.changes_probability", not np.array_equal(plus.probability, minus.probability))
    shifted = {name: value.copy() for name, value in parameters.items()}
    shifted["actor.preference"] += .125
    trace = record.forward(model, shifted, x, main_trace.initial_preference)
    save_tree(record.output, "common_shift", trace)
    for field in ("probability", "outputs", "returns", "fixed_half_quality", "fixed_half_returns"):
        record.near("common_shift."+field, getattr(trace, field), getattr(main_trace, field))
    record.near("common_shift.score_zero", math.fsum(main_reverse["logits_cotangent"]), 0.0)
    record.near("common_shift.v_derivative_zero", math.fsum(main_reverse["parameters"]["actor.preference"]), 0.0)
    record.stats["shift_forwards"] += 1
