"""Pure deployment selection from the fixed nine paid training reports.

No evaluator, model, checkpoint edit, evaluation-set input or parameter array.
Caller independently authenticates reports and their saved owners/payloads.
"""
from fractions import Fraction as Q
import math
import hard_acceptance as hard

BANK_SHA = "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"
CONTRACT = "natural400.original8train.actual-hard.empirical-row-law.eta4.cap52.price1/2000." + BANK_SHA
PROFILE = "hepta.natural400.internal-innovation.cap52.composed.v3"
MARGIN = Q(1, 1 << 24)
NAMES = ("historical_static_B", "incumbent_static", "incumbent_dynamic",
         "trial0_static", "trial0_dynamic", "trial1_static", "trial1_dynamic",
         "trial2_static", "trial2_dynamic")
ROLES = ("static", "static", "dynamic", "static", "dynamic",
         "static", "dynamic", "static", "dynamic")

def _report(value, index, owner):
    hard.report(value)
    role = ROLES[index]
    mode = "historical-static-N8" if index == 0 else role
    if (value["arithmetic"] != "reported_binary64_values"
            or value["comparison_contract"] != CONTRACT
            or value["deployment_contract"] != PROFILE + ":" + mode
            or value["role"] != role
            or value["generator_identity"] != owner):
        raise ValueError("Fixed training contract/mode/owner required")
    if (type(value.get("actual_emission_rows")) is not int
            or value["actual_emission_rows"] != (168 if role == "dynamic" else 8)):
        raise ValueError("Complete declared hard-emission rows")
    if (type(value.get("batch_size")) is not int
            or value["batch_size"] != (8 if index == 0 else 2)):
        raise ValueError("Original N8 B and declared N2 candidate batches")
    for field, word in (("ce", "CE_f64_hex"), ("ndu", "NDU_f64_hex")):
        number = value[field][0]
        if max(abs(number.numerator).bit_length(), number.denominator.bit_length()) > 4096:
            raise ValueError("Bounded exact returned-word representation")
        raw = value.get(word)
        if type(raw) is not str:
            raise ValueError("Original returned scalar hex word required")
        decoded = float.fromhex(raw)
        if (not math.isfinite(decoded) or decoded.hex() != raw
                or Q.from_float(decoded) != number):
            raise ValueError("Canonical finite binary64 point and exact Fraction disagree")
    return value

def select_all_nine(reports, owners, training_checkpoint):
    """Return a new deployment choice; preserve the old training checkpoint.

    reports and owners are exact nine-tuples in NAMES order.
    training_checkpoint is (original_training_menu_index, complete_owner_id).
    Authentication of real source/target/payload/checkpoint files is external.
    """
    if type(reports) is not tuple or len(reports) != 9:
        raise ValueError("All nine paid training reports")
    if (type(owners) is not tuple or len(owners) != 9
            or any(type(x) is not str or not 0 < len(x) <= 256 for x in owners)):
        raise ValueError("Nine complete owner bindings")
    if (type(training_checkpoint) is not tuple or len(training_checkpoint) != 2
            or type(training_checkpoint[0]) is not int
            or not 0 <= training_checkpoint[0] < 9
            or type(training_checkpoint[1]) is not str):
        raise ValueError("Original training checkpoint binding")
    for index, value in enumerate(reports):
        _report(value, index, owners[index])
        hard.compatible(value, reports[0])
    kernel = reports[0].get("kernel_source_id")
    if type(kernel) is not str or not kernel or any(r.get("kernel_source_id") != kernel for r in reports):
        raise ValueError("Same fixed innovation kernel")
    for left, right in ((1, 2), (3, 4), (5, 6), (7, 8)):
        if owners[left] != owners[right]:
            raise ValueError("Each static/dynamic pair must share its entire generator")
    baseline = reports[0]
    gates = [None] * 9
    accepted = [True, reports[1]["ce"][0] >= baseline["ce"][0],
                reports[2]["ce"][0] >= baseline["ce"][0]]
    for index in range(3, 9):
        incumbent = reports[1 if ROLES[index] == "static" else 2]
        phase = "feasible" if incumbent["ce"][0] >= baseline["ce"][0] else "restore"
        gates[index] = hard.decide(incumbent, reports[index], baseline,
            phase=phase, feasibility_margin=Q(0), ce_margin=MARGIN,
            ndu_margin=MARGIN, ce_monotone_stage2=True)
        accepted.append(gates[index]["accepted"])
    dynamic = [i for i in (4, 6, 8) if accepted[i]]
    static = [i for i in (3, 5, 7) if accepted[i]]
    if dynamic:
        key = "ce" if reports[2]["ce"][0] < baseline["ce"][0] else "ndu"
        old_training = max(dynamic, key=lambda i: (reports[i][key][0], -i))
    elif static:
        old_training = max(static, key=lambda i: (reports[i]["ndu"][0], -i))
    else:
        old_training = 2
    if training_checkpoint != (old_training, owners[old_training]):
        raise ValueError("Do not replace or reinterpret the original training checkpoint")

    ce_feasible = tuple(reports[i]["ce"][0] >= baseline["ce"][0] for i in range(9))
    feasible = tuple(accepted[i] and ce_feasible[i] for i in range(9))
    eligible = tuple(i for i in range(9) if feasible[i])
    # B is always present. The source never invents an empty-set fallback.
    selected = max(eligible, key=lambda i: (reports[i]["ndu"][0], -i))
    old_allowed = {0, 1, 2}
    if old_training >= 3:
        pair = 3 + 2 * ((old_training - 3) // 2)
        old_allowed.update((pair, pair + 1))
    old_eligible = tuple(i for i in eligible if i in old_allowed)
    old_selected = max(old_eligible, key=lambda i: (reports[i]["ndu"][0], -i))
    return {
        "schema": "natural400.all-nine-validated-deployment.v1",
        "status": "pure_training_report_selection",
        "names": NAMES, "owners": owners, "gate_returns": tuple(gates),
        "mode_gate_accepted": tuple(accepted), "historical_feasible": ce_feasible,
        "eligible_indices": eligible, "selected_index": selected,
        "selected_name": NAMES[selected], "selected_role": ROLES[selected],
        "selected_owner": owners[selected],
        "selected_ce": reports[selected]["ce"][0],
        "selected_ndu": reports[selected]["ndu"][0],
        "unchanged_training_checkpoint": training_checkpoint,
        "original_training_menu_index": old_training,
        "old_submenu_eligible_indices": old_eligible,
        "old_submenu_selected_index": old_selected,
        "old_submenu_selected_ndu": reports[old_selected]["ndu"][0],
        "ndu_delta_from_old_submenu": reports[selected]["ndu"][0] - reports[old_selected]["ndu"][0],
        "historical_baseline_ce": baseline["ce"][0],
        "exact_reported_F64_CE_feasible": reports[selected]["ce"][0] >= baseline["ce"][0],
        "mode_gate_calls": 6, "model_calls": 0, "eval_inputs": 0,
        "original_result_overwritten": False, "parameters_changed": False,
        "actual_deployment_executed": False,
        "scope": "Optimal only within this nine-row mode-gate-accepted CE-feasible menu",
        "authentic_original_payloads_and_owners_verified_here": False}
