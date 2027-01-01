"""SOURCE_ONLY: exactly original four radii by original three raw32 lengths.

Consume four previously accepted exact norm dictionaries; never rerun norm
extraction, model, H, risk, old modulus, or a provider. This is a function
interface, not an executing owner or a new source-acceptance certificate.
"""
from fractions import Fraction as Q
import hcsn_trunk_tube as tube

CASES = (("T0", "image", 784, 25),
         ("T1", "speech", 4096, 128),
         ("T2", "speech", 33, 2))
RADII = (Q(0), Q(1, 1 << 24), Q(1, 1 << 32), Q(1, 1 << 40))


def need(ok, message):
    if not ok:
        raise ValueError(message)


def evaluate_fixed12(binding_raw, four_original_norms, journal):
    """Caller must establish the provenance of all four original norm objects.

    Each object retains the original hcsn.parameter-norm-contract.v1 schema.
    Core checks all48 shape/word identities and the unchanged uniform radius.
    Such metadata checks do not replace the caller's saved-byte acceptance.
    """
    need(type(journal) is dict and not journal, "fresh caller-owned fixed12 journal")
    journal.update(schema="hepta.hcsn.trunk-fixed12.v1", status="STARTED",
                   calls_started=0, calls_returned=0, cases=[], first_error=None,
                   call_counter_semantics="external invocation attempted; body progress is in candidate_journal",
                   model_calls=0, H_calls=0, risk_calls=0, sqrt_calls=0,
                   old_modulus_calls=0, new_norm_extractions=0,
                   private_word_reads=0, source_only_spec_was_not_an_actual=True)
    try:
        need(type(four_original_norms) is tuple and len(four_original_norms) == 4,
             "four original exact norm dictionaries in frozen radius order")
        for radius_index, radius in enumerate(RADII):
            norms = four_original_norms[radius_index]
            for fixture, kind, length, budget in CASES:
                row = dict(id="R%d_%s" % (radius_index, fixture),
                           radius_index=radius_index, radius=radius,
                           fixture=fixture, kind=kind, valid_length=length,
                           read_budget=budget, status="STARTED",
                           candidate_invocation_attempted=False, candidate_returned=False,
                           candidate_journal={})
                journal["cases"].append(row)
                row["candidate_invocation_attempted"] = True
                journal["calls_started"] += 1
                result = tube.terminal_trunk_bound(
                    binding_raw, norms, kind, length, budget,
                    row["candidate_journal"], output_bits=128,
                    local_tubes=None, rate_envelopes=None)
                row["candidate_returned"] = True
                journal["calls_returned"] += 1
                row["result"] = result
                need(result["uniform_radius"] == radius and
                     result["status"] == "GLOBAL_REAL_LIFT_BOUND" and
                     result["complete_original_tensors"] == 48 and
                     result["kind"] == kind and result["valid_length"] == length and
                     result["reads"] == budget,
                     "returned identity matches fixed original instance")
                sub = row["candidate_journal"]
                need(sub["status"] == "COMPLETE" and len(sub["norm_rows"]) == 48 and
                     all(x["status"] == "COMPLETE" for x in sub["norm_rows"]),
                     "all48norm rows returned completely")
                expected_steps = 0 if radius == 0 else budget
                need(len(sub["steps"]) == expected_steps and
                     all(x["ordinal"] == i and x["status"] == "COMPLETE"
                         for i, x in enumerate(sub["steps"])),
                     "full original tick prefix, except exact zero-radius identity")
                need(all(x["normalization"]["mode"] == "GLOBAL" and
                         x["normalization"]["baseline_FP_bridge_assumed"] is False
                         for x in sub["steps"]),
                     "fixed12 never uses a local FP-center premise")
                need(result["machine_roundoff_bound"] is False and
                     result["perturbed_runtime_admission"] is False and
                     result["external_bridge_or_rate_certificate_validated_here"] is False,
                     "mathematical bound does not grant machine or bridge admission")
                if radius == 0:
                    need(result["zero_radius_exact_identity"] is True and
                         result["state_errors"] == (Q(0), Q(0)) and
                         result["output_error"] == 0 and
                         result["original_valid_mask_MSE_difference_bound"] == 0,
                         "zero-radius is an exact shared-model identity")
                else:
                    need(result["zero_radius_exact_identity"] is False,
                         "positive original radius remains positive")
                row["status"] = "COMPLETE"
        rows = journal["cases"]
        norm_rows = sum(len(x["candidate_journal"]["norm_rows"]) for x in rows)
        steps = sum(len(x["candidate_journal"]["steps"]) for x in rows)
        need(journal["calls_started"] == journal["calls_returned"] == 12 and
             norm_rows == 576 and steps == 465, "complete fixed12 count identities")
        report = dict(
            status="COMPLETE_FIXED12_GLOBAL_REAL_LIFT_BOUNDS",
            calls_started=journal["calls_started"], calls_returned=journal["calls_returned"],
            norm_identity_rows=norm_rows, steps=steps,
            state_updates=2*steps, global_normalization_rows=steps,
            terminal_bound_propagations=9, exact_zero_identities=3,
            original_radii=RADII, original_lengths_and_budgets=CASES,
            full_original_word_acceptance="EXTERNAL_CALLER_PRECONDITION",
            local_FP_bridge_used=False, machine_roundoff_certified=False,
            new_checkpoint_runtime_admission=False,
            improvement_or_non_saturation_required=False,
            old_result_preservation="EXTERNAL_CALLER_OBLIGATION",
            result_ids=tuple(x["id"] for x in rows),
            observed_bound_work=tuple(x["candidate_journal"]["work"] for x in rows))
        journal.update(status="COMPLETE", result=report)
        return report
    except BaseException as error:
        try:
            journal.update(status="FAILED_OR_REFUSED",
                           first_error=dict(type=type(error).__name__, message=str(error)[:4096]))
        except BaseException:
            pass
        raise
