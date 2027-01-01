//! Qualified native UpdateCandidates -> exact materialization -> ordinary
//! publication -> independent selection -> next real Sequence worker request.
//! Fixed observations/holdouts/keys are synthetic; no efficacy is asserted.

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_learning_artifacts as artifacts;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::materialized_case;
use super::native;
use super::publication;
use super::support;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

#[path = "shared_terminal_parameter_adoption_selection.rs"]
mod selection;
#[path = "shared_terminal_parameter_adoption_worker.rs"]
mod worker;

#[tokio::test]
async fn native_materialized_update_is_published_selected_and_consumed_by_next_authorized_worker() {
    let mut case = materialized_case().await;
    let worker_root = case.root.path().join("inference");
    let baseline_selection =
        selection::IndependentSelectionFixture::new(&case.fixture, &case.baseline);
    let first = worker::run_selected(
        &case.fixture,
        &case.baseline,
        &baseline_selection,
        &worker_root,
    )
    .expect("actual baseline request through original provider and both WALs");
    assert_eq!(
        first.request.generation,
        Generation::new(/*value*/ 1).expect("baseline")
    );
    assert_eq!(first.receipt.drive_q24, vec![0]);

    let owner = &case.fixture.owner.as_ref().expect("native owner").artifacts;
    let prior_head = owner.registry().snapshot().head_digest;
    assert_eq!(owner.registry().records().len(), 4);
    let full = owner
        .with_current_published_artifact_v1(
            &case.baseline.projection,
            prior_head,
            /*maximum_payload_bytes*/ 16_764,
            || Ok(native::owners::now_ms().expect("actual publication-preparation clock")),
            |full, _, _| full.manifest.clone(),
        )
        .expect("original complete baseline body, not a V1 reconstruction");
    let mut manifest = full;
    manifest.artifact_id = native::id("artifact:exact-bias-successor");
    manifest.generation = case.output_generation;
    manifest.provenance_mode = artifacts::ProvenanceModeV1::DatasetDerived;
    manifest.source_dataset_digests = vec![case.proposal.dataset_digest];
    manifest.lineage_digests = vec![
        case.proposal.proposal_digest,
        case.proposal.evaluation_digest,
        case.proposal.update_rule_digest,
        case.baseline.projection.support_digest,
    ];
    manifest.predecessor_ids = vec![case.baseline.projection.artifact_id.clone()];
    manifest.rollback_predecessor = Some(case.baseline.projection.artifact_id.clone());
    manifest.bytes_digest = Digest32::of_bytes(&case.payload);
    manifest.encoded_size_bytes = u64::try_from(case.payload.len()).expect("bounded payload");
    manifest.created_at = native::owners::now_ms().expect("new candidate creation clock");
    assert_eq!(manifest.generation, case.proposal.candidate_generation);
    assert_ne!(
        manifest.bytes_digest,
        case.proposal.selected_artifact_digest
    );
    let journal_before = std::fs::read(case.root.path().join("proposal.registry"))
        .expect("original anchored proposal");
    let anchor_before = std::fs::read(case.root.path().join("proposal.anchor"))
        .expect("original independent anchor");
    case.fixture
        .learning
        .with_writer(|writer| {
            SharedTerminalRuntimeOwnerV1::require_admission(
                &case.fixture.state,
                &case.fixture.cancellation,
            )
            .expect("original lifecycle before publication preparation");
            let native_owner = case.fixture.owner.as_ref().expect("original native owner");
            native_owner
                .parameter_plasticity
                .as_ref()
                .expect("original parameter owner")
                .with_current_parameter_context(
                    &case.proposal.proposal_id,
                    case.proposal.proposal_digest,
                    &native_owner.artifacts,
                    writer,
                    support::clock,
                    |proposal, _, baseline, _| {
                        assert_eq!(proposal, &case.proposal);
                        assert_eq!(baseline, &case.baseline.projection);
                    },
                )
                .expect("live original signed admission after the first worker request")
        })
        .expect("same synchronized learning writer");
    // This distinct owner operation uses its original authenticated writer
    // lease, withdrawal-bound admission and independent CURRENT signature.
    // Neither a DENY_ALL materialization receipt nor the proposal grants it.
    let published = publication::publish_manifest(
        &mut case.fixture,
        manifest,
        case.payload.clone(),
        /*registry_generation*/ 5,
    );
    let owner = &case
        .fixture
        .owner
        .as_ref()
        .expect("same native owner")
        .artifacts;
    let published_registry = owner.registry().snapshot();
    assert_ne!(published_registry.head_digest, prior_head);
    assert_eq!(owner.registry().records().len(), 5);
    assert_eq!(
        published.projection.content_digest,
        Digest32::of_bytes(&case.payload)
    );
    assert_eq!(
        published.projection.predecessor_id,
        Some(case.baseline.projection.artifact_id.clone())
    );
    assert_eq!(published.projection.generation, case.output_generation);

    let selected = selection::IndependentSelectionFixture::new(&case.fixture, &published);
    let control_before = control_bytes(&worker_root);
    let error = worker::run_selected(
        &case.fixture,
        &case.baseline,
        &baseline_selection,
        &worker_root,
    )
    .expect_err("old CURRENT selection cannot choose a subsequent request");
    assert!(matches!(
        error.downcast_ref::<artifacts::LearningArtifactOwnerServiceError>(),
        Some(artifacts::LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    let mut revoked = selection::IndependentSelectionFixture {
        signed: selected.signed.clone(),
        trust: selected.trust.clone(),
        owner_trust: selected.owner_trust.clone(),
    };
    revoked.trust.selectors[0].revoked_at =
        Some(native::owners::now_ms().expect("revocation clock"));
    let error = worker::run_selected(&case.fixture, &published, &revoked, &worker_root)
        .expect_err("fresh verifier rejects the original signature after selector revocation");
    assert!(matches!(
        error.downcast_ref::<artifacts::ArtifactSelectionError>(),
        Some(artifacts::ArtifactSelectionError::SelectorRevoked)
    ));
    let mut wrong_generation = selection::IndependentSelectionFixture {
        signed: selected.signed.clone(),
        trust: selected.trust.clone(),
        owner_trust: selected.owner_trust.clone(),
    };
    wrong_generation.signed.artifact_generation = first.request.generation;
    // A valid independent selector signature over the wrong generation must
    // still fail the exact manifest binding, irrespective of check ordering.
    wrong_generation.signed.signature = SigningKey::from_bytes(&[83; 32])
        .sign(&wrong_generation.signed.signing_bytes())
        .to_bytes();
    let error = worker::run_selected(&case.fixture, &published, &wrong_generation, &worker_root)
        .expect_err("the new bytes cannot be loaded under generation one");
    assert!(matches!(
        error.downcast_ref::<artifacts::ArtifactSelectionError>(),
        Some(artifacts::ArtifactSelectionError::ManifestMismatch)
    ));
    let error = selection::checked_current(
        owner,
        &selected.verifier(),
        &selected.signed,
        &published.request.admission.validated_manifest.manifest,
        selected.signed.expires_at + 1,
    )
    .expect_err("original expiry boundary rejects before any request is created");
    assert!(matches!(
        error.downcast_ref::<artifacts::ArtifactSelectionError>(),
        Some(artifacts::ArtifactSelectionError::SelectionContext)
    ));
    assert_eq!(control_bytes(&worker_root), control_before);
    assert!(!worker_root.join("metrics-generation-2").exists());

    let next = worker::run_selected(&case.fixture, &published, &selected, &worker_root)
        .expect("new independent selection and original FinalUse consume actual successor bytes");
    assert_eq!(next.request.generation, case.output_generation);
    assert_eq!(
        next.request.weights_digest,
        published.projection.content_digest
    );
    assert_eq!(next.receipt.drive_q24, vec![2]);
    assert_ne!(next.request.request_id, first.request.request_id);
    assert_ne!(next.receipt.head_digest, first.receipt.head_digest);
    assert_eq!(owner.registry().snapshot(), published_registry);
    assert_eq!(
        std::fs::read(case.root.path().join("proposal.registry")).expect("proposal"),
        journal_before
    );
    assert_eq!(
        std::fs::read(case.root.path().join("proposal.anchor")).expect("anchor"),
        anchor_before
    );
    // The owner registry remains an ordinary published candidate. This test
    // installs no daemon default, lifecycle activation or reusable effect right.
}

fn control_bytes(root: &std::path::Path) -> Vec<u8> {
    let owner = DurableInferenceControl::open(root.join("control"), /*capacity*/ 8)
        .expect("same inference control owner");
    std::fs::read(owner.journal_path()).expect("actual durable control bytes")
}
