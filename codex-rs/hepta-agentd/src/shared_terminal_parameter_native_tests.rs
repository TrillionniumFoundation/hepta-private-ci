//! Native owner qualification under synthetic, independently signed test roles.
//! The valid proposal is the original NoAdmissibleUpdate path. These tests do
//! not claim a changed model, production feedback, publication of a proposal,
//! independent selection, or an async daemon round trip.

use std::cell::Cell;

use codex_hepta_intelligence::ParameterPlasticityDispositionV1;
use codex_hepta_intelligence::ParameterPlasticityProductErrorV1;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_ledger::LedgerEvent;
use pretty_assertions::assert_eq;

use crate::AgentdPlasticityHostErrorV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::intuition_policy::shared_terminal_runtime_tests::support as native;
use crate::plasticity_runtime::lifetime_tests as sources;

#[path = "shared_terminal_parameter_native_publication.rs"]
mod publication;
#[path = "shared_terminal_parameter_native_support.rs"]
mod support;

#[path = "shared_terminal_parameter_native_update_tests.rs"]
mod update_tests;

use support::NativeCase;
use support::clock;

#[tokio::test]
async fn signed_native_proposal_is_anchored_and_readable_but_restart_loses_context() {
    let mut case = NativeCase::new().await;
    let before = case
        .fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("original learning owner")
        .expect("native ledger snapshot");
    assert!(
        before
            .records()
            .iter()
            .any(|record| { matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)) })
    );
    assert!(
        before
            .records()
            .iter()
            .any(|record| { matches!(record.event, LedgerEvent::AuthenticatedOutcomeV2(_)) })
    );
    let receipt = case.propose().await;
    assert_eq!(
        receipt.disposition,
        ParameterPlasticityDispositionV1::NoAdmissibleUpdate
    );
    let actual = case
        .with_context(
            &receipt.proposal,
            clock,
            |proposal, admission, baseline, _| {
                (proposal.clone(), admission.clone(), baseline.clone())
            },
        )
        .expect("original signed context is revalidated under live owners");
    assert_eq!(
        actual,
        (
            receipt.proposal.clone(),
            case.request.admission.clone(),
            case.baseline.projection.clone()
        )
    );
    // This V2 body comes from the actual owner publish request retained by the
    // fixture. The runtime's V1 projection is not reinterpreted as a V2 body.
    let original_body = &case.baseline.request.admission.validated_manifest;
    assert_eq!(actual.2.support_digest, original_body.manifest_digest);
    assert_eq!(actual.2.content_digest, original_body.manifest.bytes_digest);
    let proposals = case
        .fixture
        .owner
        .as_ref()
        .expect("owner")
        .parameter_plasticity
        .as_ref()
        .expect("parameter owner");
    assert_eq!(
        proposals
            .get_v2(
                &receipt.proposal.proposal_id,
                receipt.proposal.proposal_digest
            )
            .expect("independently acknowledged read"),
        Some(&receipt.proposal)
    );
    assert_eq!(
        proposals.anchor.anchor(),
        Some(receipt.committed_registry_anchor)
    );
    assert_eq!(
        case.fixture
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("original owner")
            .expect("snapshot"),
        before
    );

    let registry_before =
        std::fs::read(case.root.path().join("proposal.registry")).expect("registry");
    let anchor_before = std::fs::read(case.root.path().join("proposal.anchor")).expect("anchor");
    case.reopen_without_retained_context();
    let proposals = case
        .fixture
        .owner
        .as_ref()
        .expect("same native owner")
        .parameter_plasticity
        .as_ref()
        .expect("reopened parameter writer");
    assert_eq!(
        proposals
            .get_v2(
                &receipt.proposal.proposal_id,
                receipt.proposal.proposal_digest
            )
            .expect("original record survives reopen"),
        Some(&receipt.proposal)
    );
    let consumed = Cell::new(/*value*/ false);
    let result = case.with_context(&receipt.proposal, clock, |_, _, _, _| {
        consumed.set(/*val*/ true);
    });
    assert!(matches!(
        result,
        Err(Error::Binding("original signed parameter context missing"))
    ));
    assert!(!consumed.get());
    assert_eq!(
        std::fs::read(case.root.path().join("proposal.registry")).expect("registry"),
        registry_before
    );
    assert_eq!(
        std::fs::read(case.root.path().join("proposal.anchor")).expect("anchor"),
        anchor_before
    );
}

#[tokio::test]
async fn signed_native_context_rechecks_signature_expiry_before_consumption() {
    let mut case = NativeCase::new().await;
    let receipt = case.propose().await;
    case.with_context(&receipt.proposal, clock, |_, _, _, _| ())
        .expect("fresh context");
    // The artifact lease, CURRENT, source receipts and trust remain valid for
    // 60 s. Only the original request attestations have passed their 30 s end.
    let expired_at = case.fixture.signing.now + 30_001;
    let consumed = Cell::new(/*value*/ false);
    let result = case.with_context(
        &receipt.proposal,
        || Ok(expired_at),
        |_, _, _, _| {
            consumed.set(/*val*/ true);
        },
    );
    assert!(matches!(
        result,
        Err(Error::Parameter(AgentdPlasticityHostErrorV1::Product(
            ParameterPlasticityProductErrorV1::GeneratorEvidence(_)
        )))
    ));
    assert!(!consumed.get());
    let proposals = case
        .fixture
        .owner
        .as_ref()
        .expect("owner")
        .parameter_plasticity
        .as_ref()
        .expect("parameter owner");
    assert_eq!(
        proposals
            .get_v2(
                &receipt.proposal.proposal_id,
                receipt.proposal.proposal_digest
            )
            .expect("expiry does not alter the historical anchored record"),
        Some(&receipt.proposal)
    );
}

#[tokio::test]
async fn signed_native_context_uses_live_revoked_trust_not_saved_verifier() {
    let mut case = NativeCase::new().await;
    let receipt = case.propose().await;
    case.with_context(&receipt.proposal, clock, |_, _, _, _| ())
        .expect("original trust accepts fresh context");
    let before = case
        .fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("writer")
        .expect("snapshot");
    let old_trust = case.fixture.signing.verifier.trust_digest();
    case.fixture
        .learning
        .with_writer(|writer| {
            case.fixture
                .signing
                .revoke_observer(writer, clock().expect("native rotation clock"))
                .expect("root-signed trust successor revokes the actual Observer");
            assert_ne!(writer.verifier().trust_digest(), old_trust);
        })
        .expect("rotate the original synchronized owner");
    let consumed = Cell::new(/*value*/ false);
    let result = case.with_context(&receipt.proposal, clock, |_, _, _, _| {
        consumed.set(/*val*/ true);
    });
    assert!(matches!(
        result,
        Err(Error::Parameter(AgentdPlasticityHostErrorV1::Product(
            ParameterPlasticityProductErrorV1::GeneratorEvidence(_)
                | ParameterPlasticityProductErrorV1::AdmissionEvidence(_)
        )))
    ));
    assert!(!consumed.get());
    assert_eq!(
        case.fixture
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("writer")
            .expect("snapshot"),
        before
    );
}

#[tokio::test]
async fn signed_native_context_rejects_actual_current_successor_before_consumption() {
    let mut case = NativeCase::new().await;
    let receipt = case.propose().await;
    case.with_context(&receipt.proposal, clock, |_, _, _, _| ())
        .expect("original exact CURRENT");
    let registry_before =
        std::fs::read(case.root.path().join("proposal.registry")).expect("registry");
    let ledger_before = case
        .fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("writer")
        .expect("snapshot");
    publication::publish(
        &mut case.fixture,
        "policy:later-unrelated",
        ArtifactKind::Policy,
        b"actual-new-current-successor".to_vec(),
        /*registry_generation*/ 5,
    );
    let consumed = Cell::new(/*value*/ false);
    let result = case.with_context(&receipt.proposal, clock, |_, _, _, _| {
        consumed.set(/*val*/ true);
    });
    assert!(matches!(
        result,
        Err(Error::Parameter(
            AgentdPlasticityHostErrorV1::AdmissionDrift
        ))
    ));
    assert!(!consumed.get());
    assert_eq!(
        std::fs::read(case.root.path().join("proposal.registry")).expect("registry"),
        registry_before
    );
    assert_eq!(
        case.fixture
            .learning
            .with_writer(|writer| writer.snapshot())
            .expect("writer")
            .expect("snapshot"),
        ledger_before
    );
}
