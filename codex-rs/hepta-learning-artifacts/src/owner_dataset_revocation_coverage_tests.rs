use super::*;
use pretty_assertions::assert_eq;

use crate::LearningArtifactRevokeRequestV1;
use crate::StateChange;

fn scalar_revoke(
    owner: &LearningArtifactOwnerHost,
    withdrawals: &DatasetWithdrawalRegistry,
    previous: &SignedCurrentArtifactHeadV1,
    target: &str,
) -> SignedCurrentArtifactHeadV1 {
    let registry = owner
        .recover_current_registry(/*now*/ 20)
        .fixture("actual predecessor");
    let change = StateChange {
        event_id: id("scalar-revoke-operation"),
        artifact_id: id(target),
        evaluator_id: id("owner-authority"),
        reason_digest: digest("independent-administrative-reason"),
    };
    let mut staged = registry.clone();
    staged
        .append(ArtifactEvent::Revoke(change.clone()))
        .fixture("scalar preview");
    let mut signed = previous.clone();
    signed.witness.generation = previous
        .witness
        .generation
        .next()
        .fixture("next generation");
    signed.witness.predecessor_head_digest = registry.snapshot().head_digest;
    signed.witness.head_digest = staged.snapshot().head_digest;
    signed.signature = signer().sign(&signed.signing_bytes()).to_bytes();
    let request = LearningArtifactRevokeRequestV1 {
        operation_id: change.event_id.clone(),
        change,
        signed_current_head: signed.clone(),
        expected_registry_predecessor_head: registry.snapshot().head_digest,
        now: 20,
    };
    let (checkpoint, actual) = owner
        .apply_revocation(&request, &registry, withdrawals.head_digest())
        .fixture("original four-phase scalar publication");
    assert_eq!(checkpoint.phase, ArtifactPublicationPhaseV1::Acknowledged);
    assert_eq!(actual.snapshot(), staged.snapshot());
    signed
}

fn retain_scalar_history_outside_the_journal(root: &Path) {
    let retained = root.join("retained-scalar-checkpoints");
    fs::create_dir(&retained).fixture("independent retained fixture bytes");
    let prefix = format!(
        "{}-",
        Digest32::of_bytes(id("scalar-revoke-operation").as_str().as_bytes())
    );
    let mut moved = 0;
    for entry in fs::read_dir(root.join("transactions")).fixture("original journal") {
        let entry = entry.fixture("original checkpoint entry");
        if entry.file_name().to_string_lossy().starts_with(&prefix) {
            fs::rename(entry.path(), retained.join(entry.file_name()))
                .fixture("retain exact original scalar checkpoint");
            moved += 1;
        }
    }
    assert_eq!(moved, 4);
}

#[test]
fn strict_scalar_proof_rejects_erased_checkpoint_chain_after_later_register() {
    let fixture = fixture();
    let revoked = scalar_revoke(
        &fixture.owner,
        &fixture.withdrawals,
        &fixture.before,
        "candidate",
    );
    let latest = later_clean_register(&fixture.owner, &fixture.withdrawals);
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        fixture.directory.path(),
        trust(&signer(), withdrawal_scope().digest()),
        revoked,
        /*now*/ 20,
    )
    .fixture("reader after scalar acknowledgement");
    let valid = reader
        .current_registry_view_with_revocation_proof(/*now*/ 20)
        .fixture("complete scalar history through later ordinary publication");
    assert_eq!(valid.signed_head(), &latest);
    assert_eq!(
        valid.registry().state(&id("candidate")),
        Some(ArtifactState::Revoked)
    );
    retain_scalar_history_outside_the_journal(fixture.directory.path());
    let before = immutable_store_files(fixture.directory.path());
    assert!(
        reader
            .current_registry_view_with_revocation_proof(/*now*/ 20)
            .is_err()
    );
    assert_eq!(immutable_store_files(fixture.directory.path()), before);
    assert!(
        super::super::super::dataset_revocation_records::latest(fixture.directory.path())
            .fixture("no dataset checkpoint was used")
            .is_empty()
    );
}

#[test]
fn mixed_scalar_and_dataset_histories_remain_independently_required() {
    for missing_family in ["dataset", "scalar"] {
        let mut fixture = fixture();
        fixture
            .owner
            .publish_dataset_revocation(
                &fixture.request,
                &fixture.after,
                &fixture.withdrawals,
                /*now*/ 20,
            )
            .fixture("first dataset denial");
        let ordinary = later_clean_register(&fixture.owner, &fixture.withdrawals);
        let scalar = scalar_revoke(
            &fixture.owner,
            &fixture.withdrawals,
            &ordinary,
            "clean-candidate",
        );
        let mut registry = fixture
            .owner
            .recover_current_registry(/*now*/ 20)
            .fixture("both actual revocations");
        let mut clean = manifest();
        clean.artifact_id = id("last-clean-candidate");
        clean.source_dataset_digests = vec![digest("last-clean-dataset")];
        let latest = publish_manifest(
            &fixture.owner,
            &fixture.withdrawals,
            &mut registry,
            clean,
            /*generation*/ 5,
            /*now*/ 20,
        );
        let reader = ArtifactOwnerCurrentReaderV1::open_existing(
            fixture.directory.path(),
            trust(&signer(), withdrawal_scope().digest()),
            scalar,
            /*now*/ 20,
        )
        .fixture("reader discovers later ordinary head");
        let valid = reader
            .current_registry_view_with_revocation_proof(/*now*/ 20)
            .fixture("both complete proof families compose");
        assert_eq!(valid.signed_head(), &latest);
        assert_eq!(valid.registry().snapshot(), registry.snapshot());
        assert_eq!(
            valid.registry().state(&id("candidate")),
            Some(ArtifactState::Revoked)
        );
        assert_eq!(
            valid.registry().state(&id("clean-candidate")),
            Some(ArtifactState::Revoked)
        );
        assert_eq!(
            valid.registry().state(&id("last-clean-candidate")),
            Some(ArtifactState::Candidate)
        );
        if missing_family == "dataset" {
            fs::rename(
                fixture.directory.path().join("dataset-revocations-v1"),
                fixture
                    .directory
                    .path()
                    .join("retained-dataset-checkpoints"),
            )
            .fixture("remove only dataset checkpoint family");
        } else {
            retain_scalar_history_outside_the_journal(fixture.directory.path());
            assert_eq!(
                super::super::super::dataset_revocation_records::latest(fixture.directory.path())
                    .fixture("dataset history remains complete")
                    .len(),
                1
            );
        }
        let before = immutable_store_files(fixture.directory.path());
        assert!(
            reader
                .current_registry_view_with_revocation_proof(/*now*/ 20)
                .is_err()
        );
        assert_eq!(immutable_store_files(fixture.directory.path()), before);
    }
}
