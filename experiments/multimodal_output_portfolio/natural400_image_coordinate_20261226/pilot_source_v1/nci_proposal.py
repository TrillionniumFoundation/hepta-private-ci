"""All 1025 finite entries are paid each round; selection creates no adoption."""
from image_coordinate_proposal import entries, evaluate_entry, select_completed, SCORES_PER_STEP
from nhp_contract import word
from nhp_enum_work import EnumerationWork
from nci_binding import make_state
from nci_owner import materialize, change_report

def propose(meter, owner, current, batch, targets, baseline, work, round_index):
    if type(work) is not EnumerationWork or work.meter is not meter or round_index not in (0, 1):
        raise TypeError("Same actual primitive recorder and fixed round")
    bound = meter.call("coordinate_input_binding", make_state, owner, current, batch, targets, baseline)
    state = bound["state"]
    def actual_score(fixed_state, entry):
        return evaluate_entry(fixed_state, entry, exp=work.exp, fsum=work.fsum)
    scores = []; receipts = []
    for ordinal, entry in enumerate(entries()):
        meter.case = "round_%d_entry_%04d" % (round_index, ordinal)
        work.current = {"round": round_index, "ordinal": ordinal, "entry": entry,
                        "owner": owner.identity, "tree": current["tree"].identity}
        call_id = meter.serial + 1
        result = meter.call("coordinate_score", actual_score, state, entry)
        complete = meter.completed.get(call_id)
        if complete is None or complete["operation"] != "coordinate_score" or complete["phase"] != meter.phase:
            raise ValueError("The actual completed score call was not retained")
        scores.append(result)
        receipts.append({"entry": entry, "call_id": call_id, "capture": complete["capture"],
                         "moment_word": word(result["score"]["moment"]),
                         "fsum_word": word(result["score"]["fsum"])})
        if result["entry"] != entry:
            raise ValueError("Actual score return belongs to another fixed entry")
    scores = tuple(scores)
    meter.case = "round_%d_select" % round_index
    selected = meter.call("coordinate_select", select_completed, state, scores)
    index = selected["selected_score_index"]
    chosen = scores[index]
    if selected["all_scores_returned"] != SCORES_PER_STEP:
        raise ValueError("The fixed complete score table was not returned")
    output = {"round": round_index, "input_binding": bound, "selection": selected,
              "selected_score": chosen["score"], "score_returns": len(scores),
              "score_receipts": tuple(receipts), "candidate": None,
              "owner_change": None, "bias": None, "materialization": None,
              "adoption_performed": False}
    if index == 0:
        if selected["status"] != "retain_incumbent":
            raise ValueError("The first fixed entry is the incumbent")
        return output
    coordinate, code = selected["coordinate"], selected["entry"][1]
    bias = meter.call("coordinate_bias", work.bias, code)
    edited = meter.call("coordinate_materialize", materialize, owner, coordinate, code, bias)
    if not edited["sixteen_positive_zero_weights"]:
        raise AssertionError("Constant row did not preserve the fixed zero-weight convention")
    changed = meter.call("coordinate_owner_change", change_report, owner, edited["candidate"], coordinate)
    if not changed["passed"] or not changed["input_body_driver_actor_fixed"]:
        raise AssertionError("A nonselected parameter word changed")
    output.update(candidate=edited["candidate"], owner_change=changed, bias=bias,
                  materialization=edited)
    return output
