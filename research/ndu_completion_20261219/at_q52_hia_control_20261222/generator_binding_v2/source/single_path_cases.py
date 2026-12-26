"""Sixteen fixed nonzero synthetic checks; one paid full-tree reference, no real weights."""
import time
import numpy as np
import torch
from model import JointLowCost, GENERATOR_SHAPES, key
from exact_law import reference_node
from single_path_support import ORDER, Q32, Q52, choose_root, need, new_work
from single_path_generate import generate, ROUTE_MAC

NAMES = (
    "P01_STOP", "P02_T", "P03_TI", "P04_I", "P05_IT",
    "P06_root_boundaries_and_whole_model", "P07_unused_ticket_and_no_full_tree",
    "P08_paid_full_tree_reference", "P09_bad_root_counts", "P10_bad_uint32",
    "P11_bool_uint52", "P12_wrong_public_shape", "P13_changed_parameter_shape",
    "P14_nonfinite_public", "P15_zero_mac_cap", "P16_partial_mac_cap")
TAPES = {
    "STOP": (0, 0, 0, 0), "T": (Q52 - 1, Q52 // 2, 0, 0),
    "TI": (0, Q52 // 2, Q52 - 1, Q52 - 1),
    "I": (Q52 - 1, Q52 - 1, 0, 0), "IT": (0, Q52 - 1, Q52 - 1, Q52 - 1)}
LEAVES = dict(STOP=0, T=100, TI=119, I=219, IT=229)
TOKENS = dict(STOP=0, T=0, TI=9, I=9, IT=9)
FULL_METHODS = ("draft", "tree", "objective", "action_probabilities", "terminal_mass", "flat_rewards")


def public_input():
    return torch.tensor([[((j % 8) + 1) / 16 for j in range(64)] +
                         [j % 2 for j in range(64)]], dtype=torch.float64)


def models():
    result = {}
    for name, offset in zip(ORDER, (-0.5, 0.0, 0.5)):
        g = {n: np.zeros(s, dtype="<f8") for n, s in GENERATOR_SHAPES.items()}
        for j in range(32):
            g["encoder.0.weight"][j, (3 * j + 5) % 128] = 1 / 32
            g["encoder.0.bias"][j] = (j - 16) / 512
        for j in range(16):
            g["encoder.2.weight"][j, (2 * j + 1) % 32] = 1 / 16
            g["encoder.2.bias"][j] = (j - 8) / 256
        for j in range(10):
            g["text_head.weight"][j, j % 16] = 1 / 16
            g["text_head.bias"][j] = (j - 4) / 64
        for j in range(64):
            g["image_head.weight"][j, j % 16] = 1 / 16
            g["image_head.bias"][j] = offset + (j - 31) / 256
        for layer, shift in (("text_refiner", 1), ("image_refiner", 2)):
            for j in range(32):
                coordinate = ((2 * j + 1) % 16 if j < 8 else
                              16 + j - 8 if j < 18 else 26 + (3 * j + 1) % 64)
                g[layer + ".0.weight"][j, coordinate] = 1 / 16
                g[layer + ".0.bias"][j] = (j + shift) / 256
        for j in range(10):
            coordinate = 18 + j if j % 2 == 0 else 8 + j
            g["text_refiner.2.weight"][j, coordinate] = 1 / 32
            g["text_refiner.2.bias"][j] = (j - 4) / 128
        for j in range(64):
            g["image_refiner.2.weight"][j, j % 32] = 1 / 16
            g["image_refiner.2.bias"][j] = (1 + j % 11) / 256
        alpha = np.zeros((96, 3), dtype="<f8")
        for row, column, value in ((90, 0, 1/32), (93, 0, 1/16),
                                  (91, 1, -1/32), (94, 1, 1/32),
                                  (92, 2, 1/64), (95, 2, -1/16)):
            alpha[row, column] = value
        actor = dict(standard_weight=alpha, standard_bias=np.array([-1/128, 0, 1/128], dtype="<f8"),
            mean=np.array([(1 + j % 5) / 128 for j in range(96)], dtype="<f8"),
            scale=np.array([2.0 ** (j % 3 - 1) for j in range(96)], dtype="<f8"))
        result[name] = JointLowCost(g, actor)
        result[name].set_arm("joint")
    return result


def forbidden(*args, **kwargs):
    raise AssertionError("candidate_must_not_call_full_tree_interface")


def invoke(state, route="STOP", *, counts=(0, Q32, 0), ticket=0,
           tape=None, public=None, cap=14496, rejection=None):
    work = new_work()
    record = dict(route_requested=route, expected_rejection=rejection, work=work,
                  returned=False, error=None, result=None)
    need(len(state["path_calls"]) < 18, "fixed_eighteen_path_calls")
    state["path_calls"].append(record)
    try:
        result = generate(state["models"], state["public"] if public is None else public,
            counts, ticket, TAPES[route] if tape is None else tape,
            work=work, deadline=state["deadline"], forward_mac_limit=cap)
        record["returned"] = True
        need(rejection is None, "missing_expected_rejection")
        record["result"] = {k: v for k, v in result.items() if k != "image"}
        return result, work
    except BaseException as error:
        record["error"] = dict(type=type(error).__name__, message=str(error))
        if rejection is None:
            raise
        need(type(error) is ValueError and str(error) == rejection
             and work["first_error"] is not None and not work["completed"],
             "exact_designated_rejection")
        return None, work


def node_from_full(name, tree, actions):
    words = name.split("/")
    if words[0] == "p0":
        return tree["p0"][0]
    i = int(words[1])
    if words[0] in ("pt", "pit"):
        return tree[words[0]][0, i]
    if words[0] == "a0":
        return actions[0][0, i]
    if words[0] == "ai":
        return actions[2][0, i]
    need(words[0] == "at", "reference_node_name")
    return actions[1][0, i, int(words[2])]


def observed_values(state, label, value):
    book = state["reference_observation"]
    n = value.numel()
    need(time.monotonic() < state["deadline"] and 0 < n <= 96
         and book["exports_attempted"] < 36 and book["values_attempted"] + n <= 1611,
         "reference_observation_pre_cap")
    book["exports_attempted"] += 1
    book["values_attempted"] += n
    values = tuple(float(v) for v in value.reshape(-1).tolist())
    book["exports_returned"] += 1
    book["values_returned"] += len(values)
    book["events"].append(dict(label=label, values=n))
    need(time.monotonic() < state["deadline"], "qualification_deadline")
    return values


def full_reference(state):
    for model in state["models"].values():
        for name in FULL_METHODS:
            delattr(model, name)
    model = state["models"]["mean600"]
    need(state["reference_calls"] == 0, "one_paid_reference_only")
    state["reference_attempted_mac"] = 646432
    state["reference_calls"] += 1
    with torch.no_grad():
        tree = model.tree(state["public"])
        actions = model.action_probabilities(tree)
    state["reference_returned_mac"] = 646432
    need(not torch.equal(tree["p0"][0], tree["p0"][0, 0].expand(10))
         and not torch.equal(tree["pt"][0, 9], tree["p0"][0])
         and not torch.equal(tree["pit"][0, 0], tree["pt"][0, 0]),
         "nonuniform_draft_and_nonzero_refiners")
    for route, (result, work) in state["routes"].items():
        i, j = result["initial_token"], result["refined_token"]
        expected_image = (tree["image_ti"][0, i, j] if route == "TI" else
                          tree["image_i"][0, i] if route in ("I", "IT") else tree["image0"][0, i])
        image_actual = tuple(v.hex() for v in observed_values(state, route + "/image_actual", result["image"]))
        image_reference = tuple(v.hex() for v in observed_values(state, route + "/image_reference", expected_image))
        comparison = dict(route=route, initial_token=i, refined_token=j,
            image_actual_hex=image_actual, image_reference_hex=image_reference, actors=[], nodes=[])
        state["reference_comparisons"].append(comparison)
        need(image_actual == image_reference, "fixed_nonzero_selected_image_words_equal_full_tree")
        if route in ("I", "TI", "IT"):
            need(not torch.equal(expected_image, tree["image0"][0, i]), "image_correction_is_observable")
        tags = ["a0"] + (["at"] if route in ("T", "TI") else ["ai"] if route in ("I", "IT") else [])
        need([row["name"] for row in work["actor_features"]] == tags, "complete_actual_actor_features")
        for row in work["actor_features"]:
            tag = row["name"]
            expected = (tree["x0"][0, i] if tag == "a0" else
                        tree["xt"][0, i, j] if tag == "at" else tree["xi"][0, i])
            feature_hex = tuple(v.hex() for v in observed_values(state, route + "/" + tag, expected))
            comparison["actors"].append(dict(name=tag, actual_hex=row["feature_hex"], reference_hex=feature_hex))
            need(row["feature_hex"] == feature_hex, "actual_actor_96_words_equal_original_features")
            used = (0, 0) if tag == "a0" else (1, 0) if tag == "at" else (0, 1)
            spent = 5792 if tag == "a0" else 9280 if tag == "at" else 11008
            need(feature_hex[90:93] == tuple(float(v).hex() for v in (*used, (18000-spent)/18000)),
                 "independent_used_and_spent_coordinates")
        for node in work["nodes"]:
            values = observed_values(state, route + "/" + node["name"], node_from_full(node["name"], tree, actions))
            reference_hex = tuple(v.hex() for v in values)
            comparison["nodes"].append(dict(name=node["name"], actual_hex=node["probability_hex"],
                                            reference_hex=reference_hex))
            need(reference_hex == node["probability_hex"], "fixed_nonzero_node_words_equal_full_tree")
            ref = reference_node(values)
            state["independent_reference_nodes"] += 1
            state["independent_reference_width"] += len(values)
            need(ref.counts == node["counts"], "independent_fraction_node_counts")
            cumulative, chosen = 0, None
            for index, n in enumerate(ref.counts):
                cumulative += n
                if chosen is None and node["ticket"] < cumulative:
                    chosen = index
            need(chosen == node["selected"], "independent_integer_cell_selection")

