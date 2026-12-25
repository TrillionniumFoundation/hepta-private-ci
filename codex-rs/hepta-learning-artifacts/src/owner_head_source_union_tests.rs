use super::tests as fixture;
use super::*;
use crate::OriginalArtifactPublicationContextV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

struct HeadSourceFixture {
    directory: tempfile::TempDir,
    owner: LearningArtifactOwnerHost,
    proof: OriginalArtifactRegistryDurableV1,
    config: ArtifactHeadSigningConfigV1,
}

fn head_source_fixture(complete: bool, parent: bool) -> HeadSourceFixture {
    let directory = artifact_test_dir();
    let key = fixture::signer();
    let scope = fixture::withdrawal_scope();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope.clone());
    let mut trust = fixture::trust(&key, scope.digest());
    // The native HEAD protocol requires its registered signer to be distinct
    // from every writer signer. Keep the ordinary witness fixture unchanged.
    let head_key = SigningKey::from_bytes(&[19; 32]);
    let mut head_signer = trust
        .head_signers
        .first()
        .fixture("existing witness signer")
        .clone();
    head_signer.signer_id = fixture::id("native-head-authority");
    head_signer.verifying_key = head_key.verifying_key().to_bytes();
    trust.head_signers.push(head_signer);
    let lease = fixture::lease(&key, scope.digest());
    let owner = if complete {
        LearningArtifactOwnerHost::open_with_complete_provenance(
            directory.path(),
            trust.clone(),
            lease.clone(),
            None,
            20,
        )
    } else {
        LearningArtifactOwnerHost::open(directory.path(), trust.clone(), lease.clone(), 20)
    }
    .fixture("same actual writer");
    let binding = fixture::digest("binding");
    let mut registry = ArtifactRegistry::new();
    if parent {
        let mut manifest = fixture::manifest();
        manifest.artifact_id = fixture::id("head-parent");
        manifest.expires_at = 50;
        let admission = admit_manifest_at_withdrawal_head_v3(
            &withdrawals,
            withdrawals.head_digest(),
            manifest,
            20,
        )
        .fixture("short-lived actual parent admission");
        let mut transaction = owner
            .begin_publication(
                fixture::id("head-parent-publication"),
                admission,
                &withdrawals,
                &registry,
                Digest32::ZERO,
                20,
            )
            .fixture("parent begin");
        owner
            .stage_compatibility_registration(&transaction, &mut registry, 20)
            .fixture("parent registry projection");
        owner
            .ensure_payload_durable(&mut transaction, &registry, b"payload", 20)
            .fixture("parent payload");
        owner
            .ensure_registry_durable(&mut transaction, &registry, &withdrawals, binding, 20)
            .fixture("parent registry");
        let mut head = fixture::signed_head(&key, scope.digest(), registry.snapshot().head_digest);
        head.witness.expires_at = 50;
        head.signature = key.sign(&head.signing_bytes()).to_bytes();
        owner
            .ensure_witness_durable(&mut transaction, &head, &withdrawals, 20)
            .fixture("parent witness");
        owner
            .acknowledge(&mut transaction, &withdrawals, 20)
            .fixture("parent actual ACK");
    }
    let predecessor = registry.snapshot().head_digest;
    let mut manifest = fixture::manifest();
    manifest.artifact_id = fixture::id("head-child");
    if parent {
        manifest.generation = Generation::new(2).fixture("child generation");
        manifest.predecessor_ids = vec![fixture::id("head-parent")];
        manifest.rollback_predecessor = Some(fixture::id("head-parent"));
    }
    let admission =
        admit_manifest_at_withdrawal_head_v3(&withdrawals, withdrawals.head_digest(), manifest, 20)
            .fixture("original child admission");
    let context = OriginalArtifactPublicationContextV1 {
        operation_id: fixture::id("head-child-publication"),
        admission,
        expected_registry_predecessor_head: predecessor,
    };
    let mut transaction = owner
        .begin_original_registry_publication(
            context.operation_id.clone(),
            context.admission.clone(),
            &withdrawals,
            &registry,
            predecessor,
            20,
        )
        .fixture("original child begin");
    owner
        .stage_compatibility_registration(&transaction, &mut registry, 20)
        .fixture("child registry projection");
    owner
        .ensure_payload_durable(&mut transaction, &registry, b"payload", 20)
        .fixture("child payload");
    owner
        .ensure_registry_durable(&mut transaction, &registry, &withdrawals, binding, 20)
        .fixture("child registry");
    let proof = owner
        .read_original_registry_durable(&context, &withdrawals, binding, &|| Ok(20))
        .fixture("actual complete original read");
    let config = ArtifactHeadSigningConfigV1 {
        publication: context,
        trust,
        writer_lease: lease,
        storage_binding: binding,
        signer_id: fixture::id("native-head-authority"),
        authority_epoch: 1,
        signature_expires_at: 1_000,
    };
    HeadSourceFixture {
        directory,
        owner,
        proof,
        config,
    }
}

#[test]
fn legacy_head_source_keeps_original_wire_and_fixed_window() {
    let fixture = head_source_fixture(false, false);
    assert_eq!(fixture.proof.provenance_eligible_until(), None);
    assert_eq!(
        fixture.owner.writer_lease_digest(),
        fixture.proof.checkpoint().original_writer_lease_digest
    );
    let encoded = fixture
        .proof
        .encode_for_original_head_source(&fixture.config)
        .fixture("original wire remains usable");
    assert_eq!(&encoded[..8], b"HARDP001");
    let observed = UntrustedArtifactRegistryDurableV1::decode(&encoded, &fixture.config)
        .fixture("original source DTO");
    assert_eq!(observed.checkpoint(), fixture.proof.checkpoint());
    assert!(!observed.authority().grants_any());
    observed
        .authenticate_current(&fixture.config, 1_000)
        .fixture("inclusive original window");
    assert!(
        observed
            .authenticate_current(&fixture.config, 1_001)
            .is_err()
    );
    assert!(fixture.directory.path().is_dir());
}

#[test]
fn current_head_source_cannot_extend_actual_parent_provenance() {
    let mut fixture = head_source_fixture(true, true);
    assert_eq!(fixture.proof.provenance_eligible_until(), Some(50));
    let wide_binding = fixture.config.binding().fixture("wide fixed config");
    assert!(matches!(
        fixture
            .proof
            .encode_for_original_head_source(&fixture.config)
            .fixture_error("long child lifetime cannot extend its physical parent"),
        ArtifactOwnerHostError::WriterLeaseContext
    ));
    fixture.config.signature_expires_at = 50;
    assert_ne!(
        fixture.config.binding().fixture("bounded fixed config"),
        wide_binding
    );
    let encoded = fixture
        .proof
        .encode_for_original_head_source(&fixture.config)
        .fixture("bounded original source encoding");
    assert_eq!(&encoded[..8], b"HARDP001");
    let observed = UntrustedArtifactRegistryDurableV1::decode(&encoded, &fixture.config)
        .fixture("same original DTO format");
    assert!(!observed.authority().grants_any());
    observed
        .authenticate_current(&fixture.config, 50)
        .fixture("last eligible parent instant");
    assert!(observed.authenticate_current(&fixture.config, 51).is_err());
    assert!(fixture.config.unsigned_head(&observed, 51).is_err());
    assert_eq!(
        fixture.owner.writer_lease_digest(),
        fixture.proof.checkpoint().original_writer_lease_digest
    );
    assert!(fixture.directory.path().is_dir());
}

#[test]
fn low_level_wrong_phase_is_rejected_before_registry_or_witness_effect() {
    let directory = artifact_test_dir();
    let key = fixture::signer();
    let scope = fixture::withdrawal_scope();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope.clone());
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        fixture::trust(&key, scope.digest()),
        fixture::lease(&key, scope.digest()),
        20,
    )
    .fixture("actual owner");
    let admission = admit_manifest_at_withdrawal_head_v3(
        &withdrawals,
        withdrawals.head_digest(),
        fixture::manifest(),
        20,
    )
    .fixture("admission");
    let mut registry = ArtifactRegistry::new();
    let mut transaction = owner
        .begin_publication(
            fixture::id("wrong-phase"),
            admission,
            &withdrawals,
            &registry,
            Digest32::ZERO,
            20,
        )
        .fixture("prepared");
    owner
        .stage_compatibility_registration(&transaction, &mut registry, 20)
        .fixture("registry preview");
    let before = transaction.snapshot();
    let mut wrong_phase = transaction.clone();
    // Public ordinary wrappers first validate the actual payload. Establish
    // those real bytes through the correct owner entrance, while retaining
    // the original Prepared value for the independent phase refusal cases.
    let relative = owner
        .ensure_payload_durable(&mut transaction, &registry, b"payload", 20)
        .fixture("correct payload phase before testing wrong Prepared values");
    let retained = fs::read(directory.path().join(&relative)).fixture("retained payload");
    assert_eq!(retained, b"payload");
    assert_eq!(
        transaction.phase(),
        ArtifactPublicationPhaseV1::PayloadDurable
    );
    assert!(matches!(
        owner.ensure_registry_durable(
            &mut wrong_phase,
            &registry,
            &withdrawals,
            fixture::digest("binding"),
            20,
        ),
        Err(ArtifactOwnerHostError::CheckpointMismatch)
    ));
    let signed = fixture::signed_head(&key, scope.digest(), registry.snapshot().head_digest);
    assert!(matches!(
        owner.ensure_witness_durable(&mut wrong_phase, &signed, &withdrawals, 20),
        Err(ArtifactOwnerHostError::CheckpointMismatch)
    ));
    assert!(matches!(
        owner.acknowledge(&mut wrong_phase, &withdrawals, 20),
        Err(ArtifactOwnerHostError::CheckpointMismatch)
    ));
    assert_eq!(wrong_phase.snapshot(), before);
    for name in ["registries", "witnesses", "heads"] {
        assert!(
            fs::read_dir(directory.path().join(name))
                .fixture("effect directory")
                .next()
                .is_none()
        );
    }
    let after_payload = transaction.snapshot();
    assert!(matches!(
        owner.ensure_payload_durable(&mut transaction, &registry, b"payload", 20),
        Err(ArtifactOwnerHostError::CheckpointMismatch)
    ));
    assert_eq!(transaction.snapshot(), after_payload);
    assert_eq!(
        fs::read(directory.path().join(&relative)).fixture("unchanged payload"),
        retained
    );
    owner
        .ensure_registry_durable(
            &mut transaction,
            &registry,
            &withdrawals,
            fixture::digest("binding"),
            20,
        )
        .fixture("correct registry phase remains usable");
    assert_eq!(
        transaction.phase(),
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert_eq!(
        fs::read(directory.path().join(&relative)).fixture("payload after valid transition"),
        retained
    );
}
