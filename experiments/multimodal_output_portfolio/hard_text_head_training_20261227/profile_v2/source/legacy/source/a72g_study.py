"""One actual conditional tree and one same-owner static, before original targets.

No C0, parameter update, actor optimization, old scientific replay, or cache
adoption occurs here. A separate successful-normal admission gates consumption.
"""
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_terminal as terminal
from actor72_support import digest
from actor72_hard_cache import retained_hard_projection_digest, nonactor_identity
from a72g_contract import PROFILE, BANK_ROOT, EXTRA_FEE_F64, FEE_CONTRACT, COUNTS
from a72g_inputs import load_fixed_input
from a72g_target_gate import TargetGate
from a72g_meter import Patch, check_complete_counts


def run_generation(output, source_manifest_sha256, meter):
    meter.phase = "hard_generation"
    retain_input = meter.callback("fixed_input_original")
    fixture = meter.call("load_fixed_input", lambda out: load_fixed_input(out, retain_input), output)
    gate_box = {}
    def admit_gate(bank_root, actual_fixture):
        gate = TargetGate(bank_root, actual_fixture, meter.callback("bank_original"))
        gate_box["gate"] = gate
        # The explicit admitted request contains all restored primitive inputs.
        # The returned value is a serializable source binding; the private gate
        # object (which owns a Path) is never misrepresented as a typed return.
        return gate.input_binding
    input_binding = meter.call("input_gate_admission", admit_gate, BANK_ROOT, fixture)
    gate = gate_box["gate"]
    fee = np.asarray(EXTRA_FEE_F64, dtype="<f8")
    with Patch(meter):
        dynamic = core.forward(fixture["owner"], fixture["embedding"], fixture["packets"], fixture["kernel"],
            source_manifest_sha256=source_manifest_sha256, qualification_initial_fee=fee, static=False)
        dynamic_capture = meter.return_names["tree_forward"][-1]
        static = core.forward(fixture["owner"], fixture["embedding"], fixture["packets"], fixture["kernel"],
            source_manifest_sha256=source_manifest_sha256, qualification_initial_fee=fee, static=True)
        static_capture = meter.return_names["tree_forward"][-1]
        emitted_dynamic = core.emit_all(dynamic)
        dynamic_emission_capture = meter.return_names["emit_all"][-1]
        emitted_static = core.emit_all(static)
        static_emission_capture = meter.return_names["emit_all"][-1]
        emissions = {"dynamic": emitted_dynamic, "static": emitted_static}
        captures = {"dynamic_tree": dynamic_capture, "static_tree": static_capture,
                    "dynamic_emissions": dynamic_emission_capture, "static_emissions": static_emission_capture}
        # This complete-readback gate is intentionally not wrapped by a Meter
        # call which would append a new request after its checkpoint was sealed.
        certificate = gate.seal_generation(meter.store, dynamic, static, emissions, captures)
        seal_capture = meter.callbacks["bank_original"][-1]
        request = {"input_binding": input_binding, "generation_seal_sha256": digest(certificate)}
        targets = meter.call("target_release", lambda req, d, s, e: gate.release_once(req, d, s, e),
                             request, dynamic, static, emissions)
        target_capture = meter.return_names["target_release"][-1]
        hard_dynamic = terminal.score_tree(dynamic, emitted_dynamic, targets)
        dynamic_score_capture = meter.return_names["score_tree"][-1]
        hard_static = terminal.score_tree(static, emitted_static, targets)
        static_score_capture = meter.return_names["score_tree"][-1]
    bank = meter.call("bank_postcheck", lambda binding: gate.postcheck(), input_binding)
    if bank["target_reads"] != 8 or bank["used_files"] != 18:
        raise ValueError("Complete original-source postcheck")
    for i in range(2):
        a = hard_dynamic["exact_hard_scores"][()][i]
        b = hard_static["exact_hard_scores"][()][i]
        if (a["gross_quality"] != b["gross_quality"] or a["target_identity"] != b["target_identity"]
                or a["fees"]["external_total_fee"] - b["fees"]["external_total_fee"] != terminal.UNIT_PRICE):
            raise ValueError("Same hard root and explicit dynamic-static one-unit fee difference")
    counts = check_complete_counts(meter)
    locators = dict(captures, dynamic_scores=dynamic_score_capture, static_scores=static_score_capture,
                    generation_seal=seal_capture, target_release=target_capture)
    result = {"schema": PROFILE + ":scientific-return", "status": "PASSED",
        "source_manifest_sha256": source_manifest_sha256, "owner_identity": fixture["owner"].identity,
        "nonactor_identity": nonactor_identity(fixture["owner"]), "initial_mode": fixture["owner"].initial_weights.mode,
        "original_owner": fixture["original_owner"].identity, "kernel_identity": fixture["kernel"].source_id,
        "input_binding": input_binding, "input_provenance": fixture["provenance"],
        "fee_contract": FEE_CONTRACT, "semantic_counts": COUNTS, "actual_counts": counts,
        "generation_seal_sha256": digest(certificate), "generation_seal": certificate,
        "capture_names": locators, "bank_postcheck": bank,
        "dynamic_hard_projection_sha256": retained_hard_projection_digest(dynamic, emitted_dynamic, hard_dynamic),
        "static_hard_projection_sha256": retained_hard_projection_digest(static, emitted_static, hard_static),
        "dynamic_tree_identity": dynamic.identity, "static_tree_identity": static.identity,
        "dynamic_ledger": dynamic.ledger, "static_ledger": static.ledger,
        "source_old_GM_decoded": 0, "new_actual_hard_moment_rows": 44,
        "cache_normal_admission_produced": False, "consumer_requires_separate_post_normal_admission": True,
        "new_recursive_NDU_or_calibrated_cost_claim": False, "actor_updates_or_automatic_adoption": 0}
    meter.keep("complete_hard_generation_result", result)
    return result
