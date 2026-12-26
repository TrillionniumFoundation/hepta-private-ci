use std::cell::Cell;

use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;

use super::*;
use crate::ArtifactPublicationPhaseV1;
use crate::DatasetWithdrawalRegistry;
use crate::LearningArtifactOwnerHost;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::owner_host::tests::digest;
use crate::owner_host::tests::id;
use crate::owner_host::tests::lease;
use crate::owner_host::tests::manifest;
use crate::owner_host::tests::signed_head;
use crate::owner_host::tests::signer;
use crate::owner_host::tests::trust;
use crate::owner_host::tests::withdrawal_scope;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

fn publish(
    owner: &LearningArtifactOwnerHost,
    withdrawals: &DatasetWithdrawalRegistry,
    predecessor: &ArtifactRegistry,
    number: u64,
    now: u64,
) -> (ArtifactRegistry, SignedCurrentArtifactHeadV1) {
    let key = signer();
    let scope = withdrawal_scope().digest();
    let mut value = manifest();
    value.artifact_id = id(&format!("clock-candidate-{number}"));
    value.generation = Generation::new(number).fixture("candidate generation");
    if number > 1 {
        value.predecessor_ids = vec![id(&format!("clock-candidate-{}", number - 1))];
    }
    let admission =
        admit_manifest_at_withdrawal_head_v3(withdrawals, withdrawals.head_digest(), value, now)
            .fixture("actual owner admission");
    let prior_head = predecessor.snapshot().head_digest;
    let mut transaction = owner
        .begin_publication(
            id(&format!("clock-publication-{number}")),
            admission,
            withdrawals,
            predecessor,
            prior_head,
            now,
        )
        .fixture("actual owner transaction");
    let mut registry = predecessor.clone();
    owner
        .stage_compatibility_registration(&transaction, &mut registry, now)
        .fixture("original registry staging");
    owner
        .ensure_payload_durable(&mut transaction, &registry, b"payload", now)
        .fixture("actual durable payload");
    owner
        .ensure_registry_durable(
            &mut transaction,
            &registry,
            withdrawals,
            digest("binding"),
            now,
        )
        .fixture("actual durable registry");
    let mut head = signed_head(&key, scope, registry.snapshot().head_digest);
    head.witness.generation = Generation::new(number).fixture("registry generation");
    head.witness.predecessor_head_digest = prior_head;
    head.witness.issued_at = now;
    head.signature = key.sign(&head.signing_bytes()).to_bytes();
    owner
        .ensure_witness_durable(&mut transaction, &head, withdrawals, now)
        .fixture("actual signed CURRENT");
    owner
        .acknowledge(&mut transaction, withdrawals, now)
        .fixture("actual owner acknowledgement");
    assert_eq!(
        transaction.phase(),
        ArtifactPublicationPhaseV1::Acknowledged
    );
    (registry, head)
}

#[test]
fn owner_current_clock_reader_observes_live_publication_without_a_second_writer() {
    let directory = artifact_test_dir();
    let key = signer();
    let scope = withdrawal_scope();
    let scope_digest = scope.digest();
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope_digest),
        lease(&key, scope_digest),
        20,
    )
    .fixture("sole live owner");
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
    let (first, floor) = publish(&owner, &withdrawals, &ArtifactRegistry::new(), 1, 20);
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&key, scope_digest),
        floor,
        20,
    )
    .fixture("independently retained floor");
    let mut samples = [Ok(20), Ok(21)].into_iter();
    let first_view = reader
        .current_registry_view_with_clock(|| samples.next().fixture("host clock sample"))
        .fixture("actual current while writer lives");
    assert_eq!(first_view.receipt().records, 1);
    assert_eq!(
        first_view.receipt().head_digest,
        first.snapshot().head_digest
    );
    assert!(matches!(
        LearningArtifactOwnerHost::open(
            directory.path(),
            trust(&key, scope_digest),
            lease(&key, scope_digest),
            21,
        ),
        Err(ArtifactOwnerHostError::WriterFenceBusy)
    ));

    let (second, _) = publish(&owner, &withdrawals, &first, 2, 22);
    let mut samples = [Ok(22), Ok(23)].into_iter();
    let second_view = reader
        .current_registry_view_with_clock(|| samples.next().fixture("host clock sample"))
        .fixture("fresh owner head after publication");
    assert_eq!(second_view.receipt().records, 2);
    assert_eq!(
        second_view.receipt().head_digest,
        second.snapshot().head_digest
    );
    assert!(second_view.registry().is_eligible(&id("clock-candidate-2")));
    assert_eq!(first_view.receipt().records, 1);
}

#[test]
fn owner_current_clock_rejects_expiry_regression_and_clock_failure_after_read() {
    let directory = artifact_test_dir();
    let key = signer();
    let scope = withdrawal_scope();
    let scope_digest = scope.digest();
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope_digest),
        lease(&key, scope_digest),
        20,
    )
    .fixture("sole owner");
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope);
    let (_, floor) = publish(&owner, &withdrawals, &ArtifactRegistry::new(), 1, 20);
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        directory.path(),
        trust(&key, scope_digest),
        floor,
        20,
    )
    .fixture("reader");
    reader
        .current_registry_view(20)
        .fixture("valid at acquisition");

    let samples = Cell::new(0);
    let expired = reader.current_registry_view_with_clock(|| {
        let sample = samples.get();
        samples.set(sample + 1);
        Ok(if sample == 0 { 20 } else { 1_001 })
    });
    assert_eq!(samples.get(), 2);
    assert!(matches!(
        expired,
        Err(ArtifactOwnerHostError::CurrentHeadContext)
    ));

    let mut samples = [Ok(20), Ok(19)].into_iter();
    assert!(matches!(
        reader.current_registry_view_with_clock(|| samples.next().fixture("regressed clock")),
        Err(ArtifactOwnerHostError::CurrentHeadContext)
    ));
    let mut samples = [Ok(20), Err(ArtifactOwnerHostError::Indeterminate)].into_iter();
    assert!(matches!(
        reader.current_registry_view_with_clock(|| samples.next().fixture("failed clock")),
        Err(ArtifactOwnerHostError::Indeterminate)
    ));
}
