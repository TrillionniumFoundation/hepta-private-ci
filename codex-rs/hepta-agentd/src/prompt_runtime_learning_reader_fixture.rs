//! Explicit format fixture. Real signed bytes test the reader, not a production
//! producer or an original Ledger ACK; its policy receipt remains a test label.
use super::*;
use crate::NativeTerminalDecisionV1;
use crate::SignedCanonicalProviderOutputOutcomeV1;
use crate::intuition_policy::shared_terminal_runtime_tests::support::owners;
use crate::prompt_runtime::StoredCanonicalLearningIntent;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::candidate_ids_digest_v2;
use codex_hepta_learning_ledger::candidate_order_digest_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

// The original signing helper needs its complete 10_000 ms root-key lookback.
// Its evidence is issued at 9_950 and is valid at this format fixture's
// historical 9_999 ms clock, before the original 10_000 ms Prompt deadline.
// This pure reader fixture never asserts a current Ledger write admission.
const SIGNER_FIXTURE_UNIX_MS: u64 = 10_000;
pub(super) const VERIFIED_UNIX_MS: u64 = SIGNER_FIXTURE_UNIX_MS - 1;

pub(super) async fn original_state() -> (
    Fixture,
    crate::CanonicalProviderOutputCaptureBindingV1,
    StoredCanonicalLearningIntent,
) {
    let fixture = Fixture::new().await;
    let binding = binding().await;
    assert_eq!(
        binding.output.publication, fixture.publication,
        "both format fixtures must use the exact same original deterministic publication"
    );
    let root = tempfile::tempdir().expect("independent signer fixture");
    let (_writer, signing) = owners::learning_with_objective(
        &root.path().join("ledger"),
        owners::WitnessMode::Writable,
        SIGNER_FIXTURE_UNIX_MS,
        digest("reader fixture Ledger"),
        binding
            .output
            .snapshot
            .objective_digest
            .parse()
            .expect("original objective"),
    )
    .expect("real original signature verifier");
    let mut decision = owners::decision("reader-fixture").expect("original complete format");
    decision.record_id = binding.decision_record_id.clone();
    decision.episode_id = id(&binding.output.snapshot.run_id);
    decision.run_snapshot_digest = binding.decision_snapshot_digest;
    decision.objective_digest = binding
        .output
        .snapshot
        .objective_digest
        .parse()
        .expect("objective");
    decision.support_digest = binding.decision_support_digest;
    decision.candidate_ids = vec![binding.output.selected_candidate_id.clone()];
    decision.selected_candidate_id = binding.output.selected_candidate_id.clone();
    decision.selected_propensity = binding.output.selected_propensity;
    decision.completeness.generator_id = signing.principals[0].principal_id.clone();
    decision.completeness.candidate_count = 1;
    decision.completeness.candidates_digest = candidate_ids_digest_v2(&decision.candidate_ids);
    decision.completeness.canonical_order_digest =
        candidate_order_digest_v2(&decision.candidate_ids);
    let payload = decision_signing_payload_v2(&decision).expect("complete original Decision");
    let evidence = signing
        .sign(LearningEvidenceRoleV1::Generator, &payload)
        .expect("actual Generator signature");
    signing
        .verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            &evidence,
            &payload,
            VERIFIED_UNIX_MS,
        )
        .expect("actual independent verification");
    let decision = NativeTerminalDecisionV1 {
        predecessor: Digest32::ZERO,
        decision,
        evidence,
    };
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("reader.outcome.record"),
        outcome_id: id("reader.outcome"),
        episode_id: id(&binding.output.snapshot.run_id),
        observer: signing.principals[1].clone(),
        observed_at: Some(12),
        value: Some(FixedQ32::ONE),
        unit_profile_digest: digest("explicit reader fixture label"),
        support_digest: binding.outcome_support_digest().expect("full binding"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: 12,
            expected_delay_profile_digest: digest("reader delay"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(12),
        },
    };
    let payload = outcome_signing_payload_v2(&outcome);
    let relation = crate::canonical_provider_output_outcome_relation_payload_v1(&binding, &outcome)
        .expect("actual complete relation frame");
    let outcome_evidence = signing
        .sign(LearningEvidenceRoleV1::Observer, &payload)
        .expect("actual Observer signature");
    let relation_evidence = signing
        .sign(LearningEvidenceRoleV1::Observer, &relation)
        .expect("actual independent relation signature");
    for (evidence, payload) in [
        (&outcome_evidence, &payload),
        (&relation_evidence, &relation),
    ] {
        signing
            .verifier
            .verify(
                LearningEvidenceRoleV1::Observer,
                evidence,
                payload,
                VERIFIED_UNIX_MS,
            )
            .expect("actual verified signature, no cfg-dependent producer");
    }
    let signed = SignedCanonicalProviderOutputOutcomeV1 {
        outcome,
        outcome_evidence,
        relation_evidence,
    };
    let intent = StoredCanonicalLearningIntent::from_verified(
        &binding,
        &decision,
        binding.output.original_policy.append.chain_digest,
        digest("reader fixture Ledger"),
        &signed,
        VERIFIED_UNIX_MS,
    )
    .expect("lossless private persistence DTO");
    let owner = Arc::new(fixture.open());
    stage_labelled(&fixture, &owner, labelled_checkpoint(&fixture));
    owner
        .record_dispatch(fixture.dispatch())
        .expect("actual dispatch storage");
    owner
        .record(terminal(&fixture))
        .expect("actual output storage");
    // This directly constructed storage fixture tests cold reading in both
    // builds. It is explicitly not evidence that Phase A's producer is active.
    owner
        .commit_state(|state| {
            state
                .canonical_learning
                .insert(intent.attempt_id().to_owned(), intent.clone());
            state.learning_intent_schema = true;
            Ok(())
        })
        .expect("original atomic state writer encodes the format fixture");
    drop(owner);
    (fixture, binding, intent)
}
