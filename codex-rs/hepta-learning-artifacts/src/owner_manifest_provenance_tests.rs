//! Normal publisher/restart contracts; preparation is not a durable revocation.

use super::current_reader_tests::publish_next;
use super::tests::digest;
use super::tests::id;
use super::tests::lease;
use super::tests::manifest;
use super::tests::signer;
use super::tests::trust;
use super::tests::withdrawal_scope;
use super::*;
use crate::ArtifactState;
use crate::DatasetRevocationError;
use crate::DatasetRevocationRequest;
use crate::manifest_provenance::decode;
use crate::manifest_provenance::encode;
use crate::prepare_dataset_revocation;
use crate::test_support::FixtureError;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use pretty_assertions::assert_eq;

#[test]
fn published_manifest_survives_restart_and_selects_real_dataset() {
    let directory = artifact_test_dir();
    let key = signer();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        now,
    )
    .fixture("owner");
    let mut registry = ArtifactRegistry::new();
    let head = publish_next(
        &owner,
        &withdrawals,
        &mut registry,
        "candidate",
        /*generation*/ 1,
        now,
    );
    let before = registry.snapshot();
    let request = DatasetRevocationRequest {
        operation_id: id("dataset-withdrawal"),
        dataset_digest: digest("dataset"),
        source_revocation_digest: digest("authenticated-source-notice"),
        evaluator_id: id("evaluator"),
    };
    assert_eq!(
        prepare_dataset_revocation(&registry, before.head_digest, &request)
            .fixture_error("V1 support is the manifest commitment, not the dataset"),
        DatasetRevocationError::NoMatchingArtifacts
    );
    drop(owner);
    let reopened = LearningArtifactOwnerHost::open_with_required_current_head(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        head,
        now,
    )
    .fixture("restart actual owner");
    let prepared = reopened
        .prepare_published_dataset_revocation(before.head_digest, &request, now)
        .fixture("verified persisted provenance selects actual dataset");
    assert_eq!(prepared.summary().direct_artifacts, vec![id("candidate")]);
    assert_eq!(
        prepared.registry().state(&id("candidate")),
        Some(ArtifactState::Revoked)
    );
    assert_eq!(
        reopened
            .recover_current_registry(now)
            .fixture("unchanged CURRENT")
            .snapshot(),
        before
    );
    let unrelated = DatasetRevocationRequest {
        dataset_digest: digest("unrelated-dataset"),
        ..request
    };
    assert!(matches!(
        reopened
            .prepare_published_dataset_revocation(before.head_digest, &unrelated, now)
            .fixture_error("a different dataset has no target"),
        ArtifactOwnerHostError::DatasetRevocation(DatasetRevocationError::NoMatchingArtifacts)
    ));
}

#[test]
fn legacy_store_without_manifest_preimage_is_explicitly_incomplete() {
    let directory = artifact_test_dir();
    let key = signer();
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(withdrawal_scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    let now = 20;
    let owner = LearningArtifactOwnerHost::open(
        directory.path(),
        trust(&key, scope),
        lease(&key, scope),
        now,
    )
    .fixture("owner");
    let mut registry = ArtifactRegistry::new();
    publish_next(
        &owner,
        &withdrawals,
        &mut registry,
        "candidate",
        /*generation*/ 1,
        now,
    );
    // Retain a valid old-format owner store with no V2 preimage. Do not infer
    // the lost dataset relation from the V1 commitment or an input receipt.
    let commitment = registry
        .manifest(&id("candidate"))
        .fixture("registered candidate")
        .support_digest;
    fs::rename(
        directory
            .path()
            .join("manifest-provenance-v1")
            .join(format!("{commitment}.manifest")),
        directory.path().join("retained-legacy-fixture-preimage"),
    )
    .fixture("retain provenance outside the legacy store");
    let request = DatasetRevocationRequest {
        operation_id: id("dataset-withdrawal"),
        dataset_digest: digest("dataset"),
        source_revocation_digest: digest("authenticated-source-notice"),
        evaluator_id: id("evaluator"),
    };
    assert!(matches!(
        owner
            .prepare_published_dataset_revocation(registry.snapshot().head_digest, &request, now)
            .fixture_error("missing preimage cannot silently omit a registration"),
        ArtifactOwnerHostError::ManifestProvenanceMissing
    ));
    assert_eq!(
        owner
            .recover_current_registry(now)
            .fixture("legacy CURRENT remains readable")
            .snapshot(),
        registry.snapshot()
    );
}

#[test]
fn provenance_round_trips_full_supported_lineage_and_exact_projection() {
    let mut value = manifest();
    value.lineage_digests = (0..crate::closure_v2::MAX_LINEAGE_DIGESTS)
        .map(|index| digest(&format!("lineage-{index}")))
        .collect();
    let checked = crate::validate_artifact_manifest_v2(value, /*now*/ 20).fixture("full lineage");
    let bytes = encode(&checked).fixture("encode full original manifest");
    assert!(bytes.len() > MAX_SMALL_RECORD_BYTES);
    assert_eq!(
        decode(
            &bytes,
            &checked
                .compatibility_manifest()
                .fixture("compatible manifest")
        )
        .fixture("read exact full preimage"),
        checked
    );
    let other =
        crate::validate_artifact_manifest_v2(manifest(), /*now*/ 20).fixture("other manifest");
    assert!(matches!(
        decode(
            &bytes,
            &other
                .compatibility_manifest()
                .fixture("other compatible manifest")
        )
        .fixture_error("a distinct legitimate object is not this projection"),
        ArtifactOwnerHostError::ManifestProvenanceMismatch
    ));
}
