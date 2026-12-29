"""Source-only checks/setup; no old Tree/Objective is reconstructed or sealed."""
from fractions import Fraction
import math
import numpy as np
import natural400_terminal as terminal
from natural400_common import owned

STATE_NAMES = ("boundary", "active", "age", "escape")


def fixed_readout_words():
    """Pure R01/R03 potential pattern; new interior mix1/2, no RNG or fitting."""
    potential = ((np.arange(3136, dtype="<f8").reshape(8, 8, 49) % 9) - 4) / 8
    return {"potentials": owned(potential),
            "zero_mix": owned(np.zeros(8, dtype="<f8")),
            "interior_mix": owned(np.full(8, 0.5, dtype="<f8"))}


def word_record(actual, expected, label):
    """Exact dtype/shape/C-order words, including signed zero; no replay."""
    if type(actual) is not np.ndarray or type(expected) is not np.ndarray:
        raise TypeError("Two retained arrays required: " + label)
    same_layout = actual.dtype == expected.dtype and actual.shape == expected.shape
    same = same_layout and actual.tobytes(order="C") == expected.tobytes(order="C")
    return {"label": label, "actual_dtype": actual.dtype.str,
            "saved_dtype": expected.dtype.str, "actual_shape": actual.shape,
            "saved_shape": expected.shape, "word_equal": same,
            "actual_words": actual.size, "saved_words": expected.size}


def zero_endpoint_compatibility(tree, saved):
    """New zero-mix tree versus an independently admitted old data projection.

    Caller must admit the original frame/source/PROCESS/normal/archive first.
    This helper does not authenticate a dictionary by its own schema.
    """
    tree.validate()
    if tree.static or np.any(tree.owner.readout_weights.mix != 0):
        raise ValueError("The new full dynamic zero-mixture tree is required")
    if type(saved) is not dict or set(saved) != {"schema", "provenance", "input", "nodes"}:
        raise ValueError("Exact admitted old-tree projection fields")
    if saved["schema"] != "ndu.walsh.saved-baseline-projection.v1":
        raise ValueError("Separate saved-baseline schema")
    if type(saved["nodes"]) is not dict or set(saved["nodes"]) != set(tree.nodes):
        raise ValueError("Exactly the original21 retained paths")
    rows = [word_record(tree.input_tape.output, saved["input"], "input5")]
    for path in sorted(tree.nodes, key=lambda x: (len(x), x)):
        node, old = tree.nodes[path], saved["nodes"][path]
        if set(old) != {"state", "features", "head_raws", "head_outputs",
                       "actor_features", "actor_logits", "soft_policy", "policy",
                       "log_policy", "log_reach", "signals"}:
            raise ValueError("Complete old node projection")
        if type(old["state"]) is not dict or set(old["state"]) != set(STATE_NAMES):
            raise ValueError("Four retained old state arrays")
        for name, value in zip(STATE_NAMES, node.state.arrays()):
            rows.append(word_record(value, old["state"][name], repr(path) + ":" + name))
        rows.append(word_record(node.readout_tape.output, old["features"], repr(path) + ":features"))
        for name in ("actor_features", "actor_logits", "soft_policy", "policy", "log_policy", "log_reach"):
            rows.append(word_record(getattr(node, name), old[name], repr(path) + ":" + name))
        for label, actual in (("head_raws", node.head_tape.raws), ("head_outputs", node.head_tape.outputs)):
            if type(old[label]) is not tuple or len(old[label]) != 4:
                raise ValueError("All four original head blocks")
            rows.extend(word_record(a, b, repr(path) + ":" + label + str(m))
                        for m, (a, b) in enumerate(zip(actual, old[label])))
        if type(old["signals"]) is not dict or set(old["signals"]) != set(node.signals):
            raise ValueError("Original innovation action membership")
        for action, signal in sorted(node.signals.items()):
            original = old["signals"][action]
            if type(original) is not dict or set(original) != {"raw", "probability_plus"}:
                raise ValueError("Both saved innovation arrays")
            for label in ("raw", "probability_plus"):
                rows.append(word_record(getattr(signal, label), original[label],
                                        repr(path) + ":signal" + str(action) + ":" + label))
    return {"passed": all(x["word_equal"] for x in rows), "comparisons": tuple(rows),
            "old_tree_recomputed": False, "old_object_resealed": False,
            "old_owner_tree_node_seals_expected_equal": False,
            "native_C0_performed_by_this_check": False, "provenance": saved["provenance"]}


def same_owner_static_root(dynamic, static):
    dynamic.validate(); static.validate()
    if dynamic.static or not static.static or dynamic.owner is not static.owner:
        raise ValueError("One exact new owner, dynamic base and static tree")
    if set(static.nodes) != {()}:
        raise ValueError("One forced-Emit root")
    a, b = dynamic.nodes[()], static.nodes[()]
    rows = [word_record(dynamic.input_tape.output, static.input_tape.output, "input5")]
    rows.extend(word_record(x, y, "state_" + name)
                for name, x, y in zip(STATE_NAMES, a.state.arrays(), b.state.arrays()))
    rows.append(word_record(a.readout_tape.output, b.readout_tape.output, "readout16"))
    for label in ("raws", "outputs"):
        rows.extend(word_record(x, y, "head_" + label + str(m))
                    for m, (x, y) in enumerate(zip(getattr(a.head_tape, label), getattr(b.head_tape, label))))
    forced = (np.all(b.policy[:, 0] == 1) and np.all(b.policy[:, 1:] == 0)
              and np.all(b.actor_logits == 0) and not b.signals and not b.segments)
    return {"passed": all(x["word_equal"] for x in rows) and bool(forced),
            "comparisons": tuple(rows), "forced_emit": bool(forced),
            "static_actor_or_kernel_bar_claimed": False,
            "same_new_readout_and_head_owner": True}


def static_moment_translation(packets, saved_dynamic_root_moment):
    """One explicit F64 fee translation, not hard scoring.

    Saved M includes dynamic-root16. Static15 costs one unit less, hence
    M_static=M_dynamic*exp(-4/2000). The extra initial qualification fee stays
    outside this translation and is deducted by the original objective once.
    """
    if type(packets) is not tuple or len(packets) != 2:
        raise ValueError("Exactly the original two packets")
    a = saved_dynamic_root_moment
    if (type(a) is not np.ndarray or a.dtype.str != "<f8" or a.shape != (2,)
            or not np.isfinite(a).all() or np.any(a <= 0)):
        raise ValueError("Original positive two-row dynamic-root moment")
    fees = tuple({"dynamic": terminal.fees(p, mode="dynamic", depth=0),
                  "static": terminal.fees(p, mode="static", depth=0)} for p in packets)
    deltas = tuple(x["static"]["external_total_fee"] - x["dynamic"]["external_total_fee"]
                   for x in fees)
    if deltas != (Fraction(-1, 2000),) * 2:
        raise ValueError("Exact original static15 minus dynamic16 fee difference")
    exact_exponent = terminal.ETA * deltas[0]
    argument = float(exact_exponent)
    multiplier = math.exp(argument)
    translated = owned(a * multiplier)
    if not math.isfinite(multiplier) or multiplier <= 0 or not np.isfinite(translated).all() or np.any(translated <= 0):
        raise FloatingPointError("Unrepresentable reference static moment")
    return {"moment": translated, "fees": fees, "exact_fee_deltas": deltas,
            "exact_exponent": exact_exponent, "f64_argument": argument,
            "f64_multiplier": multiplier, "math_exp_calls": 1,
            "scalar_multiplies": 2, "hard_score_calls": 0,
            "old_saved_moment_modified": False,
            "extra_qualification_fee_included_here": False,
            "scope": "Independent external moment diagnostic; no native CE gradient"}
