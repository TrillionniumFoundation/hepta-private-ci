use super::*;
use codex_hepta_intelligence::build_legal_candidates;

pub(crate) fn signed_fixture() -> (
    Fixture,
    codex_hepta_learning_ledger::ActivatedLearningTrustV1,
) {
    let mut value = fixture();
    value.request.legal_candidates.candidates.insert(
        /*index*/ 0,
        LegalActionCandidateV1 {
            candidate_id: id("abstain"),
            support_digest: digest("abstain-support"),
        },
    );
    let intuition = &mut value.inputs.intuition_request;
    let mut abstain = intuition.candidates[0].clone();
    abstain.candidate_id = id("abstain");
    abstain.utility = FixedQ32::ZERO;
    abstain.support_digest = digest("abstain-support");
    intuition.candidates.insert(/*index*/ 0, abstain);
    intuition.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&intuition.candidates)
            .expect("complete candidate digest");
    intuition.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&intuition.candidates)
            .expect("complete candidate order");
    intuition.completeness.candidate_count =
        u32::try_from(intuition.candidates.len()).expect("candidate count");
    let key = SigningKey::from_bytes(&[47; 32]);
    for owner in &mut value.owners {
        if owner.owner_id.as_str() == "learning.eval" {
            owner.key_digest = Digest32::of_bytes(&key.verifying_key().to_bytes());
        }
    }
    let snapshot = &value.request.snapshot;
    value.request.snapshot = CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
        objective_digest: snapshot.objective_digest(),
        authority_epoch: snapshot.authority_epoch(),
        body_generation: snapshot.body_generation(),
        configuration_digest: snapshot.configuration_digest(),
        revocation_frontier_digest: snapshot.revocation_frontier_digest(),
        owner_bindings: value.owners.clone(),
    })
    .expect("snapshot with real test evaluator key");
    value.inputs.context_request.run_snapshot_digest = value.request.snapshot.digest();
    let context = codex_hepta_context_compiler::compile(value.inputs.context_request.clone())
        .expect("context compilation");
    let legal = build_legal_candidates(value.request.legal_candidates.clone()).expect("legal set");
    let binding = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: legal.candidate_set_digest,
        selected_candidate_id: id("action.read"),
    };
    let (trust, signed) = evidence_fixture(&binding, wall_clock_ms().expect("clock"));
    value.inputs.signed_evaluation = Some(signed.into());
    (value, trust)
}
