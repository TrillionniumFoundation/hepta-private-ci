"""One full-eight F64 constant-code proposal; actual hard acceptance is later."""
from fractions import Fraction as Q
from hashlib import sha256
import math
import natural400_core as core
import natural400_heads as heads
from constant_image_proposal import Row, admit_rows, evaluate_code, select_completed
from nhp_contract import MODE, OFFSET, INDICES, word
from nhp_owner import with_head, change_report
from nhp_enum_work import EnumerationWork

def input_binding(original, initial, batch, targets):
    tree = initial["tree"]
    if type(tree) is not core.Tree:
        raise TypeError("Actual live core Tree required")
    original.validate(); tree.validate(); batch.validate()
    if (tree.owner.identity != original.identity or not tree.static
            or set(tree.nodes) != {()} or len(tree.packets) != 8
            or tree.input_tape.embedding.tobytes() != batch.embedding.tobytes()
            or tuple(p.identity for p in tree.packets) != tuple(p.identity for p in batch.packets)):
        raise ValueError("Actual complete original static training tree required")
    if type(targets) is not tuple or len(targets) != 8:
        raise ValueError("Complete post-generation training targets")
    returned = initial["scores"]
    if returned["tree_binding"]["core_tree_identity"] != tree.identity:
        raise ValueError("Actual hard scores belong to another tree")
    scores, emissions = returned["exact_hard_scores"][()], initial["emissions"][()]
    if len(scores) != 8 or len(emissions) != 8:
        raise ValueError("Eight complete actual hard scores and emissions")
    rows, identities = [], []
    for i, (packet, score, emitted, target) in enumerate(zip(tree.packets, scores, emissions, targets)):
        if (score["observation_identity"] != packet.identity
                or emitted["observation_identity"] != packet.identity
                or score["target_identity"] != sha256(repr(target).encode("utf-8")).hexdigest()):
            raise ValueError("Retained source, observation or target identity differs")
        quality = score["quality"]["per_modality"]
        if (type(quality) is not tuple or len(quality) != 4
                or any(type(q) is not Q for q in quality)
                or score["quality"]["joint"] != score["gross_quality"]
                or sum(quality, Q())/8 + min(quality)/2 != score["gross_quality"]):
            raise ValueError("Original exact complete modality and joint quality required")
        missing = OFFSET in packet.memories[MODE].missing
        if not missing:
            raise ValueError("Fixed chosen coordinate must be missing in all eight observations")
        tariff = score["fees"]
        if (tariff["mode"] != "static" or tariff["depth"] != 0
                or tariff["abstract_path_units"] != 15):
            raise ValueError("Original static15 fee required")
        row = Row(quality[MODE], tuple(q for m, q in enumerate(quality) if m != MODE),
                  emitted["decoded"][MODE][1][OFFSET], target[MODE][1][OFFSET],
                  missing, tariff["external_total_fee"])
        rows.append(row)
        identities.append({"row": i, "bank_index": INDICES[i], "packet": packet.identity,
            "emission": score["emission_identity"], "target": score["target_identity"],
            "fee": tariff, "original_gross": score["gross_quality"]})
    exact = tuple(rows); admit_rows(exact)
    node = tree.nodes[()]
    return {"rows": exact, "source_rows": tuple(identities), "owner_identity": original.identity,
        "tree_identity": tree.identity, "input_identity": tree.input_tape.identity,
        "node_state_identity": node.state_identity, "readout_identity": node.readout_tape.identity,
        "head_tape_identity": node.head_tape.identity, "batch_identity": batch.identity,
        "complete_feature_words": tuple(node.readout_tape.output[i].tobytes() for i in range(8)),
        "mode": MODE, "offset": OFFSET, "physical_target_law": "eight supplied singleton targets",
        "target_access_in_this_function": False, "new_codec_calls": 0}

def materialize(original, code, bias_return):
    original.validate()
    if (type(code) is not int or not 0 <= code <= 255 or bias_return["code"] != code
            or type(bias_return["bias"]) is not float
            or not math.isfinite(bias_return["bias"]) or abs(bias_return["bias"]) > 4
            or word(bias_return["bias"]) != bias_return["bias_word"]):
        raise ValueError("Actual selected bounded F64 bias return required")
    weights, biases = list(original.head_owner.weights), list(original.head_owner.biases)
    weights[MODE] = weights[MODE].copy()
    biases[MODE] = biases[MODE].copy()
    weights[MODE][OFFSET, :] = 0.0
    biases[MODE][OFFSET] = bias_return["bias"]
    head = heads.make_owner(tuple(weights), tuple(biases))
    candidate = with_head(original, head)
    return {"candidate": candidate, "code": code, "bias_return": bias_return,
            "selected_weights_f64le": head.weights[MODE][OFFSET].tobytes(),
            "selected_bias_f64le": head.biases[MODE][OFFSET:OFFSET+1].tobytes(),
            "sixteen_weights_are_positive_zero_words":
                head.weights[MODE][OFFSET].tobytes() == bytes(16*8),
            "actual_hard_generation_not_yet_done": True}

def propose(meter, original, initial, batch, targets, work):
    if type(work) is not EnumerationWork or work.meter is not meter:
        raise TypeError("Same pilot primitive-accounting owner required")
    data = meter.call("constant_input_binding", input_binding, original, initial, batch, targets)
    def actual_score(rows, code):
        return evaluate_code(rows, code, exp=work.exp, fsum=work.fsum)
    scores = []
    for code in (None, *range(256)):
        meter.case = "constant_incumbent" if code is None else "constant_code_%03d" % code
        work.current = {"kind": "incumbent" if code is None else "constant", "code": code}
        value = meter.call("constant_enumeration_score", actual_score, data["rows"], code)
        scores.append(value)
        if value["code"] != code or value["exp_returns"] != 8 or value["fsum_returns"] != 1:
            raise ValueError("Retained enumeration return differs from the fixed call")
    scores = tuple(scores)
    meter.case = "constant_code_selection_and_materialization"
    selection = meter.call("constant_enumeration_select", select_completed, scores)
    code = selection["selected_code"]
    chosen = scores[selection["chosen_score_index"]]
    if (type(code) is not int or not 0 <= code <= 255
            or selection["chosen_score_index"] != code+1 or chosen["code"] != code
            or selection["status"] != "unadopted_proposal"):
        raise ValueError("Fixed complete-table selection identity differs")
    bias = meter.call("constant_bias", work.bias, code)
    edited = meter.call("constant_materialize", materialize, original, code, bias)
    if not edited["sixteen_weights_are_positive_zero_words"]:
        raise AssertionError("Constant row materialization changed zero-weight convention")
    candidate = edited["candidate"]
    change = meter.call("constant_owner_change", change_report, original, candidate)
    if not change["passed"]:
        raise AssertionError("Unselected original parameter word changed")
    compact = {"scores": tuple({"code": item["code"], "moment_word": word(item["moment"]),
                               "fsum_word": word(item["fsum"])} for item in scores),
               "selection": selection, "selected_code": code,
               "score_returns": len(scores), "exp_terms": len(work.exp_returns),
               "fsum_returns": len(work.fsum_returns), "actual_generation_is_acceptance": True}
    return {"candidate": candidate, "status": "constant_candidate_materialized",
            "source_binding": data, "selected_code": code, "chosen_score": chosen,
            "enumeration_scores": scores, "enumeration_summary": compact,
            "selection": selection, "bias_return": bias, "materialization": edited,
            "owner_change": change, "hard_pixel_or_cohort_acceptance_not_yet_performed": True,
            "ideal_real_discrete_argmin_claimed": False}
