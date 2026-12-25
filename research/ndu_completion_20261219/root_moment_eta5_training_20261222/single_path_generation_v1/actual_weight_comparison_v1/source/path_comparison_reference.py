"""Fixed real-weight reference and byte comparisons; no file I/O or candidate execution here."""
import math
import struct
import time
import torch
from model import JointLowCost
from training_shape import fixed_training_model
from exact_law import reference_node
from single_path_support import need, Q52
from single_path_cases import node_from_full

ROWS = (
    ("STOP", 0, None, 0, 0, (("p0", 0), ("a0/0", 0))),
    ("T", 9, 0, 100, 0, (("p0", 9), ("a0/9", 1), ("pt/9", 0), ("at/9/0", 0))),
    ("TI", 0, 9, 119, 9, (("p0", 0), ("a0/0", 1), ("pt/0", 9), ("at/0/9", 2))),
    ("I", 9, None, 219, 9, (("p0", 9), ("a0/9", 2), ("ai/9", 0))),
    ("IT", 0, 9, 229, 9, (("p0", 0), ("a0/0", 2), ("ai/0", 1), ("pit/0", 9))),
)
DENOMINATOR = 1 << 208
MAC_BREAKDOWN = dict(draft=5792, text_before_I=32000, image_before_T=49280,
                     text_after_I=32000, image_after_T=492800, actors=34560)
# Logical operand counts for these exact methods; not hardware cycles or a decoder fee.
SHAPE_WORK = dict(linear_bias_add=11882, tanh=4208, sigmoid=7104, softmax_elements=570,
    refiner_residual_add=7240, actor_center_sub=11520, actor_scale_div=11520,
    feature_margin_sub=120, feature_gather=120, feature_sort_elements=1200,
    feature_stack_elements=240, context_cat_elements=10800, feature_cat_elements=11520,
    one_hot_elements=1200, one_hot_float_conversion=1200, flag_values=9,
    remaining_budget_scalar_sub=3, remaining_budget_scalar_div=3)


def new_book():
    return dict(full_calls=[], full_attempted_mac=0, full_returned_mac=0,
        mass_multiply_attempted=0, mass_multiply_returned=0,
        mass_concat_attempted=0, mass_concat_returned=0, mass_index_copy=0, mass_gather=0,
        exports_attempted=0, exports_returned=0, values_attempted=0, values_returned=0,
        exports=[], reference_nodes=[], reference_width_attempted=0, reference_width_returned=0,
        comparison_reserved_words=0, comparison_returned_words=0, comparisons=0,
        soft_product_multiplications=0, q52_product_factors=0,
        maximum_q52_product_bits=0, first_error=None)


def tick(book, name, amount, cap, deadline):
    need(time.monotonic() < deadline and type(amount) is int and amount >= 0
         and book[name] + amount <= cap, "actual_comparison_cap:" + name)
    book[name] += amount


def export_words(value, label, book, deadline):
    need(type(value) is torch.Tensor and value.dtype == torch.float64
         and value.device.type == "cpu" and not value.requires_grad, "reference_float64_tensor")
    n = value.numel()
    need(0 < n <= 96, "bounded_reference_export_shape")
    tick(book, "exports_attempted", 1, 222, deadline)
    tick(book, "values_attempted", n, 9696, deadline)
    row = dict(label=label, values=n, returned=False)
    book["exports"].append(row)
    values = tuple(float(v) for v in value.reshape(-1).tolist())
    need(len(values) == n and all(math.isfinite(v) for v in values), "finite_reference_export")
    book["exports_returned"] += 1; book["values_returned"] += n; row["returned"] = True
    return tuple(v.hex() for v in values)


def q52_product(nodes, book, deadline):
    need(2 <= len(nodes) <= 4, "bounded_path_node_count")
    tick(book, "q52_product_factors", len(nodes), 240, deadline)
    product = 1
    for node in nodes:
        counts, selected = node["counts"], node["selected"]
        need(type(selected) is int and 0 <= selected < len(counts)
             and all(type(n) is int and 0 <= n <= Q52 for n in counts)
             and sum(counts) == Q52, "complete_Q52_node_counts")
        product *= counts[selected]
        book["maximum_q52_product_bits"] = max(book["maximum_q52_product_bits"], product.bit_length())
        need(product.bit_length() <= 209, "Q52_path_integer_bound")
    numerator = product << (52 * (4 - len(nodes)))
    need(0 <= numerator <= DENOMINATOR, "common_Q52_path_denominator")
    return dict(numerator_hex=hex(numerator), denominator_hex=hex(DENOMINATOR))


def soft_product(nodes, book, deadline):
    need(2 <= len(nodes) <= 4, "bounded_soft_path_node_count")
    tick(book, "soft_product_multiplications", len(nodes) - 1, 90, deadline)
    values = [float.fromhex(n["probability_hex"][n["selected"]]) for n in nodes]
    need(all(math.isfinite(v) and 0 <= v <= 1 for v in values), "soft_node_probability_domain")
    result = values[0]
    for value in values[1:]:
        result = result * value
    need(math.isfinite(result) and 0 <= result <= 1, "soft_path_product_domain")
    return result.hex()


def compare_words(actual, expected, label, book, deadline):
    need(type(actual) in (tuple, list) and type(expected) in (tuple, list)
         and 0 < len(actual) <= 96 and 0 < len(expected) <= 96, "bounded_word_comparison")
    tick(book, "comparison_reserved_words", max(len(actual), len(expected)), 10000, deadline)
    book["comparisons"] += 1
    changed, first, maximum = 0, None, 0
    mask, sign = (1 << 64) - 1, 1 << 63
    for i, (a, b) in enumerate(zip(actual, expected)):
        av, bv = float.fromhex(a), float.fromhex(b)
        need(math.isfinite(av) and math.isfinite(bv), "finite_words_not_allclose")
        aw = struct.unpack(">Q", struct.pack(">d", av))[0]
        bw = struct.unpack(">Q", struct.pack(">d", bv))[0]
        ao = ((~aw) & mask) if aw & sign else aw | sign
        bo = ((~bw) & mask) if bw & sign else bw | sign
        maximum = max(maximum, abs(ao - bo))
        if aw != bw:
            changed += 1
            if first is None:
                first = dict(index=i, actual=a, reference=b)
    book["comparison_returned_words"] += min(len(actual), len(expected))
    return dict(label=label, equal=tuple(actual) == tuple(expected),
        actual_words=list(actual), reference_words=list(expected),
        actual_count=len(actual), reference_count=len(expected), different_paired_words=changed,
        first_difference=first, max_ordered_ulp_distance=str(maximum),
        scope="exact finite binary64 words, signed zero retained; observed ULP is not a future error bound")


@torch.no_grad()
def one_reference(model, public, label, book, deadline):
    need(fixed_training_model(model) == dict(parameters=18, buffers=3, modules=2)
         and type(public) is torch.Tensor and tuple(public.shape) == (1, 128)
         and public.dtype == torch.float64 and public.device.type == "cpu"
         and public.is_contiguous() and not public.requires_grad, "fixed_reference_model_and_input")
    need(all(not m._forward_hooks and not m._forward_pre_hooks and not m._backward_hooks
             for m in model.modules()), "no_reference_hooks")
    for name in ("linear", "mlp", "draft", "tree", "context", "features",
                 "action_probabilities", "terminal_mass"):
        method = getattr(model, name)
        need(getattr(method, "__func__", method) is getattr(JointLowCost, name), "original_reference_method:" + name)
    need(len(book["full_calls"]) < 6 and sum(MAC_BREAKDOWN.values()) == 646432, "six_reference_limit")
    row = dict(label=label, attempted_mac=646432, returned_mac=0,
               mac_breakdown=dict(MAC_BREAKDOWN), logical_shape_work=dict(SHAPE_WORK),
               completed=False, error=None)
    book["full_calls"].append(row)
    tick(book, "full_attempted_mac", 646432, 3878592, deadline)
    try:
        tree = model.tree(public)
        actions = model.action_probabilities(tree)
        row["returned_mac"] = 646432; book["full_returned_mac"] += 646432
        tick(book, "mass_multiply_attempted", 550, 3300, deadline)
        tick(book, "mass_concat_attempted", 320, 1920, deadline)
        mass = model.terminal_mass(tree, actions)
        need(tuple(mass.shape) == (1, 320), "one_complete_reference_leaf_mass")
        book["mass_multiply_returned"] += 550; book["mass_concat_returned"] += 320
        tick(book, "mass_index_copy", 5, 30, deadline); tick(book, "mass_gather", 5, 30, deadline)
        chosen_mass = mass[0].index_select(0, torch.tensor([r[3] for r in ROWS], dtype=torch.int64))
        mass_words = export_words(chosen_mass, label + "/five_reference_mass", book, deadline)
        need(all(0 <= float.fromhex(v) <= 1 for v in mass_words), "reference_mass_domain")
        result = []
        for pos, (route, i, j, leaf, token, sequence) in enumerate(ROWS):
            image = (tree["image_ti"][0, i, j] if route == "TI" else
                     tree["image_i"][0, i] if route in ("I", "IT") else tree["image0"][0, i])
            image_words = export_words(image, label + "/" + route + "/reference_image", book, deadline)
            need(all(0 <= float.fromhex(v) <= 1 for v in image_words), "reference_unit_image")
            entry = dict(route=route, initial_token=i, refined_token=j, leaf_index=leaf, token=token,
                image_hex=image_words, actor_features=[], nodes=[], tickets=None, unreachable=[],
                soft_mass_hex=mass_words[pos], q52_probability=None)
            tags = ["a0"] + (["at"] if route in ("T", "TI") else ["ai"] if route in ("I", "IT") else [])
            for tag in tags:
                feature = (tree["x0"][0, i] if tag == "a0" else
                           tree["xt"][0, i, j] if tag == "at" else tree["xi"][0, i])
                entry["actor_features"].append(dict(name=tag, feature_hex=export_words(
                    feature, label + "/" + route + "/" + tag, book, deadline)))
            tape = []
            for name, selected in sequence:
                words = export_words(node_from_full(name, tree, actions),
                                     label + "/" + route + "/" + name, book, deadline)
                need(len(book["reference_nodes"]) < 102, "bounded_reference_node_calls")
                tick(book, "reference_width_attempted", len(words), 642, deadline)
                charge = dict(label=label, route=route, node=name, width=len(words), returned=False)
                book["reference_nodes"].append(charge)
                reference = reference_node(tuple(float.fromhex(v) for v in words))
                charge["returned"] = True; book["reference_width_returned"] += len(words)
                need(all(v.numerator.bit_length() <= 1079 and v.denominator.bit_length() <= 1079
                         for v in reference.p), "reference_F64_ratio_bit_bound")
                counts = reference.counts
                start, count = sum(counts[:selected]), counts[selected]
                ticket = None if count == 0 else start + (count - 1) // 2
                if ticket is None:
                    entry["unreachable"].append(name)
                tape.append(ticket)
                entry["nodes"].append(dict(name=name, probability_hex=words, counts=counts,
                                           selected=selected, ticket=ticket))
            entry["q52_probability"] = q52_product(entry["nodes"], book, deadline)
            if not entry["unreachable"]:
                entry["tickets"] = tuple(tape + [0] * (4 - len(tape)))
            result.append(entry)
        row["completed"] = True
        need(time.monotonic() < deadline, "reference_complete_deadline")
        return result
    except BaseException as error:
        row["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        if book["first_error"] is None: book["first_error"] = row["error"]
        raise
