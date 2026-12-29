"""M01..M08: actual constructors/readouts/bounds and active-anchored refusals."""
from dataclasses import replace
from fractions import Fraction as F

from tools.hcsn.direct_stem_20261227.hia_renewal.state_router_session import FunctionalVersion
from .bound_owner import BoundSession
from .builder import BuildRefused
from .model_fixtures import endpoint, selected_change
from .records import Proposal, Q, decoded, digest, require


def same_pending(owner, before):
    require(owner.snapshot() is before and before.staged is not None,
            "rejected_alias_or_build_changed_pending")


def m01(c):
    owner, _ = c.owner(c.initial())
    initial = owner.snapshot()
    proposal = c.proposal(owner, "pending22", endpoint(c.case, bias=22))
    c.stage(owner, proposal, "stage22")
    pending = owner.snapshot()
    c.stage(owner, proposal, "same-pending", reason="already_staged")
    same_pending(owner, pending)
    c.action("stale-cas", lambda: owner.stage(proposal, expected=initial),
             error=ValueError, contains="stale_or_foreign_bound_snapshot")
    alias = c.proposal(owner, "active-alias0", endpoint(c.case))
    c.stage(owner, alias, "active-alias-stage", "no_functional_change", False)
    same_pending(owner, pending)
    duplicate = c.proposal(owner, "new-origin22", endpoint(c.case, bias=22))
    require(duplicate.origin.identity != proposal.origin.identity, "distinct_actual_readout_origins")
    c.stage(owner, duplicate, "pending-alias-stage", "pending_function_alias", False)
    same_pending(owner, pending)
    c.proposal(owner, "uniform44", endpoint(c.case, bias=44), error=BuildRefused,
               contains="uniform_head_bound_over_budget")
    c.proposal(owner, "fixed44", endpoint(c.case, bias=44), mode="fixed_drive_pair",
               error=BuildRefused, contains="fixed_pair_function_bound_over_budget")
    same_pending(owner, pending)
    return dict(active_generation=owner.snapshot().active.generation,
                pending_generation=pending.staged.generation, aliases_created_no_owner_generation=True)


def m02(c):
    owner, _ = c.owner(c.initial())
    proposal = c.proposal(owner, "pending33", endpoint(c.case, bias=33))
    c.stage(owner, proposal, "stage33")
    before = owner.snapshot()
    c.proposal(owner, "uniform66", endpoint(c.case, bias=66), error=BuildRefused,
               contains="uniform_head_bound_over_budget")
    c.proposal(owner, "fixed66", endpoint(c.case, bias=66), mode="fixed_drive_pair",
               error=BuildRefused, contains="fixed_pair_function_bound_over_budget")
    same_pending(owner, before)
    return dict(batch_size=2, pending_preserved=True)


def m03(c):
    c.initial(value=endpoint(c.case, heads=2), error=BuildRefused,
              contains="fewer_than_four_real_heads")
    require(not c.builder._origins, "padded_width_must_not_issue_four_head_origin")
    return dict(real_heads=2, padded_port_width=5, origin_issued=False)


def m04(c):
    owner, _ = c.owner(c.initial())
    candidates = (("dimensions", endpoint(c.case, dimension=2), "DimensionsDiffer"),
                  ("input-weight", endpoint(c.case, first=(1, 0)), "FeatureMapChanged"),
                  ("hidden-bias", endpoint(c.case, first=(0, 1)), "FeatureMapChanged"))
    before = owner.snapshot()
    for label, candidate, reason in candidates:
        c.proposal(owner, label, candidate, error=BuildRefused, contains=reason)
        require(owner.snapshot() is before, "feature_or_dimension_refusal_changed_owner")
    return dict(frozen_feature_refusals=3, candidate_predictions=0)


def m05(c):
    good = endpoint(c.case)
    initial = c.initial(value=good)
    owner, workers = c.owner(initial)
    malformed = (
        ("old-manifest", replace(good, artifact=endpoint(c.case, bias=1).artifact)),
        ("wrong-head", selected_change(good, head_digest=digest(b"wrong-head"))),
        ("wrong-q12", selected_change(good, quantization_digest=digest(b"wrong-q12"))),
        ("manifest-bytes", replace(good, manifest=good.manifest+b" ")),
        ("model-id", selected_change(good, model_id="memory.wrong")))
    for label, value in malformed:
        c.initial(label, value, error=BuildRefused, contains="BindingMismatch")
    c.initial("query-dimension", endpoint(c.case, query=(0, 0)),
              error=BuildRefused, contains="query_dimension_mismatch")
    c.initial("query-range", endpoint(c.case, query=(4097,)),
              error=BuildRefused, contains="invalid_query_q12_word")
    c.initial("query-profile", selected_change(good, encoder_digest=digest(b"wrong-encoder")),
              error=BuildRefused, contains="query_pipeline_profile_mismatch")
    copied = replace(initial)
    require(copied == initial and copied is not initial and not c.builder.owns_origin(copied),
            "public_copy_does_not_issue_origin")
    fabricated = Proposal(owner.snapshot().active.identity, initial.identity, copied,
                          "fixed_drive_pair", F(0), b"{}", initial.result_digest, object())
    c.stage(owner, fabricated, "fabricated-proposal", "owned_actual_proposal_required", False)
    c.action("copied-initial-owner", lambda: BoundSession(c.builder, copied, workers, c.scheduler),
             error=ValueError, contains="actual_initial_origin_required")
    legacy = FunctionalVersion(owner.contract.math.identity, 0, None, owner.contract.math.base)
    c.action("legacy-initial-owner", lambda: BoundSession(c.builder, legacy, workers, c.scheduler),
             error=ValueError, contains="actual_initial_origin_required")
    require(owner.snapshot().transition == 0 and owner.snapshot().staged is None,
            "unowned_input_changed_owner")
    return dict(binding_refusals=8, fabricated_objects_grant_authority=False)


def m06(c):
    def fixture(query):
        return endpoint(c.case, first=(4096, 0), hidden_row=(4096,)*4, query=(query,))
    initial = c.initial(value=fixture(-4096))
    require(initial.raw_logits_q24 == (-Q,)*4 and initial.drive_q24 == (-Q,)*4,
            "actual_negative_fixture_readout")
    owner, _ = c.owner(initial)
    c.proposal(owner, "uniform-changed-query", fixture(4096), error=BuildRefused,
               contains="uniform_scope_requires_identical_raw_query")
    c.proposal(owner, "fixed-large-query", fixture(4096), mode="fixed_drive_pair",
               error=BuildRefused, contains="fixed_pair_function_bound_over_budget")
    small = c.proposal(owner, "fixed-small-query", fixture(-4095), mode="fixed_drive_pair")
    bound = decoded(small.head_bound_json)["returned"]
    require(bound["raw_logit_delta_bound_q24"] == [0]*4
            and small.origin.raw_logits_q24 == (-Q+4096,)*4
            and small.mode == "fixed_drive_pair" and small.mode_bound > 0,
            "same_artifact_bound_is_not_cross_query_bound")
    c.stage(owner, small, "finite-pair-stage")
    return dict(same_query_uniform_scope=False, finite_frozen_drive_pair=True,
                arbitrary_query_entry=False)


def m07(c):
    initial = c.initial(value=endpoint(c.case, bias=8192))
    require(initial.raw_logits_q24 == (2*Q,)*4 and initial.drive_q24 == (Q,)*4,
            "actual_saturated_initial")
    owner, _ = c.owner(initial)
    pending = c.proposal(owner, "pending4095", endpoint(c.case, bias=4095), mode="fixed_drive_pair")
    c.stage(owner, pending, "stage4095")
    before = owner.snapshot()
    c.proposal(owner, "uniform12288", endpoint(c.case, bias=12288), error=BuildRefused,
               contains="uniform_head_bound_over_budget")
    same_pending(owner, before)
    alias = c.proposal(owner, "fixed12288", endpoint(c.case, bias=12288), mode="fixed_drive_pair")
    require(alias.origin.raw_logits_q24 == (3*Q,)*4 and alias.origin.drive_q24 == (Q,)*4
            and alias.mode_bound == 0, "actual_saturation_alias")
    c.stage(owner, alias, "saturation-alias-stage", "no_functional_change", False)
    same_pending(owner, before)
    return dict(uniform_rejected_before_prediction=True, fixed_alias_preserves_pending=True)


def m08(c):
    owner, _ = c.owner(c.initial(value=endpoint(c.case, heads=5)))
    pending = c.proposal(owner, "selected22", endpoint(c.case, heads=5, biases=(22, 22, 22, 22, 0)))
    c.stage(owner, pending, "stage-selected22")
    before = owner.snapshot()
    alias = c.proposal(owner, "unselected1", endpoint(c.case, heads=5, biases=(0, 0, 0, 0, 1)))
    bound = decoded(alias.head_bound_json)["returned"]
    require(alias.origin.raw_logits_q24 == (0, 0, 0, 0, 4096)
            and alias.origin.drive_q24 == (0,)*4
            and bound["raw_logit_delta_bound_q24"] == [0, 0, 0, 0, 4096]
            and alias.mode_bound == 0, "actual_unselected_head_bound_and_readout")
    c.stage(owner, alias, "unselected-alias-stage", "no_functional_change", False)
    same_pending(owner, before)
    return dict(all_real_heads_validated=5, selected_heads=4, pending_preserved=True)
