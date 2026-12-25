use super::evaluation::*;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intelligence::CanonicalStageV1;
use codex_hepta_intelligence::CurrentOwnerStateV1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use std::sync::Arc;
#[path = "intelligence_evaluation_test_fixture.rs"]
mod fixture_support;
use fixture_support::digest;
pub(super) use fixture_support::evidence_fixture;
pub(super) use fixture_support::fixture_evaluator_key_digest;
use fixture_support::id;

fn binding() -> AgentdEvaluationBindingV1 {
    AgentdEvaluationBindingV1 {
        run_id: id("run"),
        objective_digest: digest("objective"),
        snapshot_digest: digest("snapshot"),
        context_receipt_digest: digest("context"),
        candidate_set_digest: digest("candidate-set"),
        selected_candidate_id: id("candidate"),
    }
}

fn input(binding: &AgentdEvaluationBindingV1) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: binding.run_id.clone(),
        objective_digest: binding.objective_digest,
        snapshot_digest: binding.snapshot_digest,
        predecessor_digest: binding.context_receipt_digest,
        candidate_set_digest: binding.candidate_set_digest,
        budget_micros: 10_000_000,
        stage: CanonicalStageV1::EvaluationAdmitted,
    }
}

fn session(binding: &AgentdEvaluationBindingV1, now: u64) -> AgentdEvaluationSessionV1 {
    let (trust, signed) = evidence_fixture(binding, now);
    AgentdEvaluationSessionV1 {
        run_id: binding.run_id.clone(),
        current_owner: CurrentOwnerStateV1 {
            owner_id: id("learning.eval"),
            generation: Generation::new(7).unwrap(),
            implementation_digest: digest("eval-code"),
            key_digest: signed.bundle.evaluator.signing_key_digest,
            key_epoch: 1,
            authority_epoch: 11,
            revocation_frontier_digest: digest("frontier"),
        },
        trust: Arc::new(trust),
        signed,
    }
}

#[test]
fn signed_candidate_passes_only_with_bound_owner_run_context_and_root_trust() {
    let binding = binding();
    let receipt = session(&binding, 1_000)
        .evaluate(&input(&binding), &binding.selected_candidate_id, 1_000)
        .unwrap();
    assert!(!receipt.is_zero());
}

#[test]
fn signed_use_rejects_context_snapshot_candidate_set_and_run_substitution() {
    let binding = binding();
    for field in 0..5 {
        let mut changed = input(&binding);
        match field {
            0 => changed.run_id = id("other-run"),
            1 => changed.predecessor_digest = digest("other-context"),
            2 => changed.snapshot_digest = digest("other-snapshot"),
            3 => changed.candidate_set_digest = digest("other-set"),
            _ => changed.objective_digest = digest("other-objective"),
        }
        assert!(
            session(&binding, 1_000)
                .evaluate(&changed, &binding.selected_candidate_id, 1_000)
                .is_err()
        );
    }
    assert!(
        session(&binding, 1_000)
            .evaluate(&input(&binding), &id("other-action"), 1_000)
            .is_err()
    );
}

#[test]
fn evaluator_key_epoch_expiry_and_signed_metrics_are_not_self_asserted() {
    let binding = binding();
    let mut changed = session(&binding, 1_000);
    changed.current_owner.key_digest = digest("different-key");
    assert!(
        changed
            .evaluate(&input(&binding), &binding.selected_candidate_id, 1_000)
            .is_err()
    );
    let mut changed = session(&binding, 1_000);
    changed.current_owner.authority_epoch += 1;
    assert!(
        changed
            .evaluate(&input(&binding), &binding.selected_candidate_id, 1_000)
            .is_err()
    );
    assert!(
        session(&binding, 1_000)
            .evaluate(&input(&binding), &binding.selected_candidate_id, 62_000)
            .is_err()
    );
    let mut changed = session(&binding, 1_000);
    changed.signed.bundle.metrics[0].candidate.lower = FixedQ32::ZERO;
    assert!(
        changed
            .evaluate(&input(&binding), &binding.selected_candidate_id, 1_000)
            .is_err()
    );
    let mut changed = session(&binding, 1_000);
    changed.signed.use_attestation.signature[0] ^= 1;
    assert!(
        changed
            .evaluate(&input(&binding), &binding.selected_candidate_id, 1_000)
            .is_err()
    );
}
