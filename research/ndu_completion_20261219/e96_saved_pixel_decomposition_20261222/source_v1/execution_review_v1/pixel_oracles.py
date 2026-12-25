"""Eighteen fixed synthetic oracles. This file never opens real scientific inputs."""
import json
import struct
from pixel_exact import Work, Q, DEN, need, record, image_terms
from pixel_row import law
from pixel_npz import target_header

PLAN = [
 ("toward_zero", "return", "-1/4,1/16"),
 ("away_from_zero", "return", "1/2,1/4"),
 ("toward_one", "return", "-1/4,1/16"),
 ("at_target", "return", "0,1/16"),
 ("nonuniform_weights", "return", "-8/67,4/67"),
 ("no_change", "return", "0,0"),
 ("negative_grid", "return", "floor(-2^160/3),ceil(-2^160/3)"),
 ("minimum_subnormal", "return", "1/2^1074"),
 ("I_IT_cancellation", "return", "different320laws;same110weights=[2^208,0,...]"),
 ("input4096", "return", "2^4095/1"),
 ("f32_target_header", "return", "512*64 original four-byte zero words"),
 ("wrong_image_arity", "reject", "sixty_four_pixel_coordinates"),
 ("outside_unit_image", "reject", "oracle_admitted_target_and_images"),
 ("nonfinite_word", "reject", "finite_saved_IEEE_word"),
 ("product16385", "reject", "integer_bit_cap"),
 ("wrong_node_mass", "reject", "every_node_total_Q"),
 ("input4097", "reject", "canonical_fraction_integer"),
 ("duplicate_target_key", "reject", "target_unique_literal_header_keys")]


def f32_header(duplicate=False):
    text = "{'descr': '<f4', 'fortran_order': False, 'shape': (512, 64)"
    if duplicate:
        text += ", 'shape': (512, 64)"
    raw = (text+"}\n").encode("ascii")
    return b"\x93NUMPY\x01\x00" + len(raw).to_bytes(2, "little") + raw + b"\0"*(512*64*4)


def synthetic_law(changed=False):
    p = [Q]+[0]*9
    node10 = ([Q]+[0]*9)*10
    a = [0, 0, Q] + [Q, 0, 0]*9
    b = [Q, 0, 0]*100
    c = ([0, Q, 0] if changed else [Q, 0, 0])*10
    values = dict(physical_p0=p, physical_pt=node10, physical_pit=node10,
                  actor_0=a, actor_1=b, actor_2=c)
    arrays = {name+"_counts": struct.pack("<"+str(len(v))+"q", *v) for name, v in values.items()}
    leaves = [0]*320
    leaves[220 if changed else 210] = DEN
    limbs = [(value >> (64*j)) & ((1 << 64)-1) for value in leaves for j in range(4)]
    arrays["qplus_numerators_u64"] = struct.pack("<1280Q", *limbs)
    return arrays


def evaluate(name, w):
    zero, half, quarter, one = (0, 0), (1, -1), (1, -2), (1, 0)
    images = {
      "toward_zero": (zero, half, quarter), "away_from_zero": (zero, half, one),
      "toward_one": (one, half, (3, -2)), "at_target": (half, half, (3, -2)),
      "no_change": (half, quarter, quarter)}
    if name in images:
        t, a, b = images[name]
        return image_terms([t]*64, [a]*64, [b]*64, w)
    if name == "nonuniform_weights":
        return image_terms([one]+[zero]*63, [zero]*64, [one]+[zero]*63, w)
    if name == "negative_grid":
        return w.grid(w.frac(-1, 3))
    if name == "minimum_subnormal":
        return w.from_dyadic(w.word(1))
    if name == "I_IT_cancellation":
        return law(synthetic_law(), w), law(synthetic_law(True), w)
    if name == "input4096":
        return w.parse(dict(numerator_hex=hex(1 << 4095), denominator_hex="0x1"))
    if name == "f32_target_header":
        return target_header(f32_header())
    if name == "wrong_image_arity":
        return image_terms([zero]*63, [zero]*64, [zero]*64, w)
    if name == "outside_unit_image":
        return image_terms([zero]*64, [zero]*64, [(2, 0)]+[zero]*63, w)
    if name == "nonfinite_word":
        return w.word(0x7ff0000000000000)
    if name == "product16385":
        a, b = w.integer(1 << 8192), w.integer(1 << 8192)
        return w.mul(a, b)
    if name == "wrong_node_mass":
        arrays = synthetic_law()
        arrays["physical_p0_counts"] = struct.pack("<10q", Q-1, *([0]*9))
        return law(arrays, w)
    if name == "input4097":
        return w.parse(dict(numerator_hex=hex(1 << 4096), denominator_hex="0x1"))
    if name == "duplicate_target_key":
        return target_header(f32_header(True))
    raise ValueError("fixed_oracle_name")


def oracle(name, actual, w):
    exact = {
      "toward_zero": ((-1, 4), (1, 16)), "away_from_zero": ((1, 2), (1, 4)),
      "toward_one": ((-1, 4), (1, 16)), "at_target": ((0, 1), (1, 16)),
      "nonuniform_weights": ((-8, 67), (4, 67)), "no_change": ((0, 1), (0, 1))}
    if name in exact:
        expected = tuple(w.frac(*p) for p in exact[name])
        need(actual == expected, "independent_hand_image_oracle")
        return dict(actual=[record(v) for v in actual], expected=[record(v) for v in expected])
    if name == "negative_grid":
        lo, hi = actual
        n = -w.shift(1, 160)
        need(w.mul(3, lo) <= n <= w.mul(3, hi) and w.sub(hi, lo) == 1,
             "independent_negative_grid_cross_products")
        return dict(lo=hex(lo), hi=hex(hi), denominator_power=160, width_one=True)
    if name == "minimum_subnormal":
        expected = w.frac(1, w.shift(1, 1074))
        need(actual == expected, "exact_smallest_positive_subnormal")
        return dict(actual=record(actual), expected=record(expected))
    if name == "I_IT_cancellation":
        (n0, c0), (n1, c1) = actual
        before, after = [0]*320, [0]*320
        before[210], after[220] = DEN, DEN
        need(n0 == before and n1 == after and n0 != n1 and c0 == c1 == [DEN]+[0]*109,
             "independent_full_law_and_cancelled_prefix_oracle")
        return dict(laws_differ=True, coefficient_identity=True, old_leaf=210, new_leaf=220)
    if name == "input4096":
        expected = w.frac(w.shift(1, 4095))
        need(actual == expected and actual.numerator.bit_length() == 4096, "4096_input_boundary")
        return dict(actual=record(actual), expected=record(expected))
    need(name == "f32_target_header" and actual == b"\0"*(512*64*4), "original_f32_payload_oracle")
    return dict(payload_bytes=len(actual), finite_zero_words=512*64)


def execute(checkpoint, state, registry):
    state["plan"] = [dict(name=n, expected=k, oracle=o) for n, k, o in PLAN]
    state["cases"] = [dict(name=n, started=False, complete=False, status="not_run") for n, k, o in PLAN]
    for index, (name, expected, detail) in enumerate(PLAN):
        checkpoint()
        item = state["cases"][index]
        item.update(started=True, status="incomplete")
        dut, ref = Work(checkpoint), Work(checkpoint)
        registry.extend([dict(role="case:"+name, work=dut), dict(role="oracle:"+name, work=ref)])
        caught, returned = None, False
        try:
            try:
                value = evaluate(name, dut)
                returned = True
            except ValueError as error:
                caught = error
            checkpoint()
            if expected == "reject":
                need(caught is not None and str(caught) == detail and not returned,
                     "exact_expected_rejection_not_an_arbitrary_failure")
                item["rejection"] = dict(type=type(caught).__name__, message=str(caught))
                if name == "product16385":
                    report = dut.report()
                    need(report["attempted"]["integer_operations"] == 1
                         and report["returned"]["integer_operations"] == 0
                         and report["maximum_integer_bits"] == 16385
                         and report["first_failure"] == "integer_bit_cap", "failed_product_cost_retained")
                item["status"] = "expected_rejection"
            else:
                if caught is not None:
                    raise caught
                need(returned, "positive_oracle_must_return")
                item["independent_oracle"] = oracle(name, value, ref)
                item["status"] = "returned_and_hand_oracle_equal"
            item["complete"] = True
        finally:
            item["actual_returned"] = returned
            item["kernel_work"], item["oracle_work"] = dut.report(), ref.report()
        checkpoint()
    need(len(state["cases"]) == 18 and all(v["complete"] for v in state["cases"])
         and sum(v["actual_returned"] for v in state["cases"]) == 11, "eighteen_expected_outcomes")
    return dict(passed=True, complete=True, outcomes=18, returned=11, expected_rejections=7,
        scope="Synthetic finite arithmetic/law/target-header tests; no real NPZ, model, gradients or endpoint execution.",
        all_scientific_inputs_unread=True, actual_saved_decomposition_evaluated=False)
