"""Fixed unexecuted integration menu; no old qualification menu is replayed."""
import hashlib
import math
from types import SimpleNamespace

from frozen_reference import scalar_control as root_reference
from frozen_reference.moment_partials import MomentNode, node_vjp
from .identity import (NodeInputs, PublicContext, ROOT_TOLERANCE, canonical,
                       hex_words, number, terminal_id, word)


def decode_frame(frame):
    if frame["encoding"] != "byte-fill-blocks-v1" or not 0 <= frame["fill_u8"] <= 255:
        raise ValueError("closed lossless frame schema required")
    size = frame["bytes"]
    if type(size) is not int or not 0 <= size <= 65536:
        raise ValueError("bounded complete caller frame required")
    out = bytearray((frame["fill_u8"],))*size
    previous = -64
    for block in frame["blocks"]:
        at, raw = block["offset"], bytes.fromhex(block["hex"])
        if (type(at) is not int or at % 64 or at <= previous
                or not 0 <= at < size or len(raw) != min(64, size-at)):
            raise ValueError("frame block ordering or length mismatch")
        out[at:at+len(raw)] = raw
        previous = at
    result = bytes(out)
    if hashlib.sha256(result).hexdigest() != frame["sha256"]:
        raise ValueError("full reconstructed frame SHA mismatch")
    return result


def context_for(case, values, menu_sha, tapes):
    child_ids, kinds, receipts = [], [], []
    for index, value in enumerate(values):
        if "owned_children" in case:
            child = tapes[case["owned_children"][index]]
            child_ids.append(child.forward_id)
            kinds.append("owned_node")
            receipts.append(b"")
        else:
            raw = canonical({"scope": "predeclared synthetic terminal receipt",
                             "case": case["id"], "index": index,
                             "value_f64_hex": f"{word(value):016x}", "menu_sha256": menu_sha})
            child_ids.append(terminal_id(raw, value))
            kinds.append("external_terminal")
            receipts.append(raw)
    return PublicContext(
        canonical({"scope": "fixed synthetic public node", "case": case["id"], "menu_sha256": menu_sha}),
        canonical({"scope": "synthetic already charged additive cost", "k_hex": f"{word(case['k']):016x}"}),
        canonical({"scope": "fixed exogenous synthetic clock", "Delta_hex": f"{word(case['Delta']):016x}"}),
        canonical({"scope": "one immutable qualification parameter source", "menu_sha256": menu_sha}),
        canonical({"scope": "controlled synthetic law", "p_words": hex_words(tuple(case["p"])),
                   "menu_sha256": menu_sha}),
        tuple(child_ids), case.get("law_role", "known_conditional_law"), tuple(kinds), tuple(receipts))


def qualify(owner, menu, report):
    """Eight new nodes; this function is not called during source preparation."""
    cases = menu["nodes"]
    wanted = ("N01_deterministic", "N02_zero_variance", "N03_owned_children",
              "N04_complete_eight_atoms", "N05_zero_mass_atom",
              "N06_detached_forecast_zero_seed", "N07_affine_early_accept",
              "N08_signed_zero_value")
    if tuple(case["id"] for case in cases) != wanted:
        raise ValueError("fixed eight-node order changed")
    if menu["shared_actual_native_cap"] != 1024 or owner.native.call_cap != 1024:
        raise ValueError("fixed shared native cap changed")
    menu_sha = hashlib.sha256(canonical(menu)).hexdigest()
    report.update(complete=False, menu_canonical_sha256=menu_sha,
                  checks=[], nodes=[], references=[], seed_accumulations=[],
                  reference_structural_units_charged=0,
                  reference_root_started=0, reference_root_returned=0,
                  reference_vjp_started=0, reference_vjp_returned=0)

    def check(label, passed, **details):
        row = {"label": label, "passed": bool(passed), **details}
        report["checks"].append(row)
        if not row["passed"]:
            raise AssertionError("integration check failed: "+label)

    tapes, by_id = {}, {}
    for case in cases:
        owner.meter.checkpoint()
        values = (tuple(tapes[name].value for name in case["owned_children"])
                  if "owned_children" in case else tuple(case["Y"]))
        inputs = NodeInputs(tuple(case["p"]), values, case["k"], case["Delta"],
                            case["rho"], case["lambda"], case["beta"], case["M"])
        context = context_for(case, values, menu_sha, tapes)
        tape = owner.forward(inputs, context)
        tapes[case["id"]] = tape
        row = {"id": case["id"], "forward_id": tape.forward_id,
               "forward_record": tape._record, "backward": None}
        report["nodes"].append(row)
        by_id[case["id"]] = row
        trace = tape._record["root_iterations"]
        for i, item in enumerate(trace):
            final = i == len(trace)-1
            check(case["id"]+":iteration:"+str(i),
                  item["index"] == i and item["residual_returned"]
                  and item["accepted"] == final
                  and item["slope_started"] == (not final)
                  and item["division_started"] == (not final))
        if case["id"] in ("N07_affine_early_accept", "N08_signed_zero_value"):
            check(case["id"]+":zero-newton", len(trace) == 1)
        saved = tape._saved
        stats = {"implicit_root_calls": 0, "implicit_iterations": 0,
                 "maximum_observed_root_residual": 0.0}
        reference = {"kind": "original-root", "id": case["id"], "intent": True, "entered": False,
                     "returned": False, "complete": False, "stats": stats,
                     "rhs_hex": f"{word(saved.rhs):016x}",
                     "a_b_hex": hex_words((saved.a, saved.b))}
        report["references"].append(reference)
        reference_charge = 128+64*65
        owner.meter.charge(reference_charge)
        report["reference_structural_units_charged"] += reference_charge
        reference["structural_precharge"] = reference_charge
        owner.meter.checkpoint()
        owner.journal.event("original_root_comparison_intent", reference)
        with owner.native.reference_environment():
            reference["entered"] = True
            report["reference_root_started"] += 1
            result = root_reference.implicit_root(saved.rhs,
                SimpleNamespace(h_linear=saved.a, h_curvature=saved.b), stats,
                tolerance=ROOT_TOLERANCE)
        report["reference_root_returned"] += 1
        reference.update(returned=True, value_hex=f"{word(result[0]):016x}",
                         residual_hex=f"{word(result[1]):016x}", updates=result[2])
        check(case["id"]+":original-root-words",
              word(result[0]) == word(saved.value)
              and word(result[1]) == word(saved.residual)
              and result[2] == len(trace)-1, reference=reference)
        reference["complete"] = True

    # Reverse topological accumulation uses the actual N03 returned Y partials.
    # It never re-solves a child or fabricates an independently named child tape.
    contributions = {case["id"]: [("declared-output-seed", case["seed"])] for case in cases}
    tolerance = float.fromhex(menu["cross_reference_tolerance_hex"])
    for case in reversed(cases):
        ident, tape = case["id"], tapes[case["id"]]
        with owner.native.reference_environment():
            terms = contributions[ident]
            seed = terms[0][1] if len(terms) == 1 else math.fsum(value for _, value in terms)
        accumulation = {"id": ident,
            "ordered_contributions": [{"from": origin, "word": f"{word(value):016x}"}
                                      for origin, value in contributions[ident]],
            "effective_seed_hex": f"{word(seed):016x}"}
        report["seed_accumulations"].append(accumulation)
        result = owner.backward(tape, seed, expected_forward_id=tape.forward_id)
        by_id[ident]["backward"] = result
        raw_partials = owner.attempts[-1]["partial_words"]
        if ident == "N08_signed_zero_value":
            check(ident+":signed-zero-seed", word(seed) == 1 << 63
                  and raw_partials["additive_reward"] == ["8000000000000000"])
        inputs = tape._inputs
        reference = {"kind": "local-vjp", "id": ident, "intent": True, "entered": False,
                     "returned": False, "complete": False, "forward_id": tape.forward_id,
                     "seed_hex": f"{word(seed):016x}"}
        report["references"].append(reference)
        reference_charge = 128+128*len(inputs.probabilities)
        owner.meter.charge(reference_charge)
        report["reference_structural_units_charged"] += reference_charge
        reference["structural_precharge"] = reference_charge
        owner.meter.checkpoint()
        owner.journal.event("local_vjp_comparison_intent", reference)
        with owner.native.reference_environment():
            reference["entered"] = True
            report["reference_vjp_started"] += 1
            other = node_vjp(MomentNode(inputs.probabilities, inputs.continuations,
                tape.value, inputs.additive_reward, inputs.delta, inputs.rho,
                inputs.lam, inputs.beta, inputs.bound), seed,
                root_residual_tolerance=ROOT_TOLERANCE*(1.0+abs(tape.value)))
        report["reference_vjp_returned"] += 1
        reference.update(returned=True, result=other)
        with owner.native.reference_environment():
            for name, other_values in other["partials"].items():
                expected = other_values if type(other_values) is tuple else (other_values,)
                actual = tuple(number(int(value, 16)) for value in raw_partials[name])
                check(ident+":vjp:"+name,
                    len(actual) == len(expected) and all(
                        math.isfinite(a) and math.isfinite(b)
                        and abs(a-b) <= tolerance*(1.0+max(abs(a), abs(b)))
                        for a, b in zip(actual, expected)),
                    actual_words=hex_words(actual), reference_words=hex_words(expected),
                    tolerance_hex=tolerance.hex())
        reference["complete"] = True
        check(ident+":law-role", result["law_gradient_exposed"] ==
              (case.get("law_role", "known_conditional_law") == "known_conditional_law"))
        if not result["law_gradient_exposed"]:
            check(ident+":forecast-gradient-hidden",
                  result["partials"]["probability_tangent"] is None
                  and result["partials"]["probability_logits"] is None)
        if "owned_children" in case:
            for child_id, gradient in zip(case["owned_children"], result["partials"]["continuations"]):
                contributions[child_id].append((tape.forward_id, gradient))

    for index, row in enumerate(owner.native.rows):
        source_before, source_after = (decode_frame(row[name])
                                      for name in ("source_before", "source_after"))
        output_before, output_after = (decode_frame(row[name])
                                      for name in ("output_before", "output_after"))
        output_size = {"residual": 16, "slope": 8, "division": 8, "scale7": 56}[row["kind"]]
        expected = bytearray(output_before)
        expected[16:16+output_size] = output_after[16:16+output_size]
        check("native-frame:"+str(index), row["complete"] and row["native_returned"]
              and row["return_u64"] == "0" and source_before == source_after
              and output_after == bytes(expected) and row["mxcsr_before"] == row["mxcsr_after"]
              and row["mxcsr_before"] & 0xffc0 == 0x1f80)
    updates = sum(len(tape._record["root_iterations"])-1 for tape in tapes.values())
    counts = owner.native.counts
    expected_by_kernel = {"residual": 8+updates, "slope": 8+updates,
                          "division": 8+updates, "scale7": 71}
    check("complete-new-menu-inventory", counts["by_kernel"] == expected_by_kernel
          and counts["native_intents"] == counts["native_returns"] == 95+3*updates
          and owner.counts["forward_completed"] == owner.counts["backward_completed"] == 8
          and report["reference_root_started"] == report["reference_root_returned"] == 8
          and report["reference_vjp_started"] == report["reference_vjp_returned"] == 8,
          actual_counts=counts, expected_by_kernel=expected_by_kernel, actual_root_updates=updates)
    report.update(complete=True, actual_root_updates=updates,
                  original_menu_replays=0, compiler_calls=0, model_calls=0, torch_calls=0,
                  numerical_error_certificate=False, upstream_training_qualified=False)
    return report
