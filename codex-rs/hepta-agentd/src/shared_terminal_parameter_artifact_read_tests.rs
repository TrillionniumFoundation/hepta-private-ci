//! Real publisher files are required; a remembered V1 digest is insufficient.

use std::cell::Cell;
use std::fs;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactOwnerHostError;
use codex_hepta_learning_artifacts::ArtifactStorageError;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError as Error;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::head;
use super::native;
use super::publication;
use super::support;

#[tokio::test]
async fn published_v2_read_refuses_wrong_pin_bound_missing_body_and_corrupt_files() {
    let (_proposal_root, mut fixture, _resolver) = support::bootstrap().await;
    let published = publication::publish(
        &mut fixture,
        "artifact:read-baseline",
        ArtifactKind::Model,
        head::baseline().to_canonical_bytes_v1(),
        /*registry_generation*/ 1,
    );
    let owner = &fixture.owner.as_ref().expect("native owner").artifacts;
    let before = owner.registry().snapshot();
    let current = before.head_digest;
    let consumed = Cell::new(/*value*/ false);
    let clock = || Ok(native::owners::now_ms().expect("native clock"));
    let read = |manifest: &codex_hepta_learning_artifacts::ArtifactManifest, head, maximum| {
        consumed.set(/*val*/ false);
        owner.with_current_published_artifact_v1(
            manifest,
            head,
            maximum,
            clock,
            |full, bytes, _| {
                consumed.set(/*val*/ true);
                (full.clone(), bytes.to_vec())
            },
        )
    };
    let actual = read(&published.projection, current, 16_764).expect("actual publisher files");
    assert_eq!(
        actual,
        (
            published.request.admission.validated_manifest.clone(),
            published.request.payload.clone(),
        )
    );
    assert!(consumed.get());
    assert!(matches!(
        read(
            &published.projection,
            native::digest("wrong-current"),
            16_764
        ),
        Err(Error::RequestMismatch)
    ));
    assert!(!consumed.get());
    let mut wrong_generation = published.projection.clone();
    wrong_generation.generation = Generation::new(/*value*/ 2).expect("different generation");
    assert!(matches!(
        read(&wrong_generation, current, 16_764),
        Err(Error::RequestMismatch)
    ));
    assert!(!consumed.get());
    assert!(matches!(
        read(
            &published.projection,
            current,
            published.request.payload.len() - 1
        ),
        Err(Error::Host(ArtifactOwnerHostError::Capacity))
    ));
    assert!(!consumed.get());

    let provenance_path = fixture
        .root
        .path()
        .join("artifacts/manifest-provenance-v1")
        .join(format!("{}.manifest", published.projection.support_digest));
    let provenance = fs::read(&provenance_path).expect("ordinary publisher's original V2 sidecar");
    let held_path = provenance_path.with_extension("held");
    fs::rename(&provenance_path, &held_path).expect("isolate only this test's missing provenance");
    assert!(matches!(
        read(&published.projection, current, 16_764),
        Err(Error::Host(
            ArtifactOwnerHostError::ManifestProvenanceMissing
        ))
    ));
    assert!(!consumed.get());
    fs::rename(&held_path, &provenance_path).expect("restore exact original inode and bytes");
    let mut corrupt = provenance.clone();
    corrupt[0] ^= 1;
    fs::write(&provenance_path, corrupt).expect("corrupt this isolated sidecar");
    assert!(matches!(
        read(&published.projection, current, 16_764),
        Err(Error::Host(
            ArtifactOwnerHostError::ManifestProvenanceMismatch
        ))
    ));
    assert!(!consumed.get());
    fs::write(&provenance_path, &provenance).expect("restore exact sidecar");

    let payload_path = fixture.root.path().join("artifacts/payloads").join(format!(
        "{}-{}.bin",
        published.projection.artifact_id, published.projection.content_digest,
    ));
    let mut corrupt = published.request.payload.clone();
    corrupt[0] ^= 1;
    fs::write(&payload_path, corrupt).expect("same-size isolated payload corruption");
    assert!(matches!(
        read(&published.projection, current, 16_764),
        Err(Error::Host(ArtifactOwnerHostError::Storage(
            ArtifactStorageError::PayloadMismatch
        )))
    ));
    assert!(!consumed.get());
    fs::write(&payload_path, &published.request.payload).expect("restore exact payload");
    assert_eq!(
        read(&published.projection, current, 16_764).expect("restored source"),
        actual
    );
    assert_eq!(owner.registry().snapshot(), before);
}

#[tokio::test]
async fn published_v2_read_samples_time_after_io_and_before_releasing_prepared_value() {
    let (_proposal_root, mut fixture, _resolver) = support::bootstrap().await;
    let published = publication::publish(
        &mut fixture,
        "artifact:read-clock",
        ArtifactKind::Model,
        head::baseline().to_canonical_bytes_v1(),
        /*registry_generation*/ 1,
    );
    let owner = &fixture.owner.as_ref().expect("native owner").artifacts;
    let current = owner.registry().snapshot().head_digest;
    let now = native::owners::now_ms().expect("native clock");
    let consumed = Cell::new(/*value*/ false);
    let sample = Cell::new(/*value*/ 0);
    let expired = published.request.signed_current_head.witness.expires_at + 1;
    let result = owner.with_current_published_artifact_v1(
        &published.projection,
        current,
        /*maximum_payload_bytes*/ 16_764,
        || {
            let index = sample.replace(sample.get() + 1);
            Ok(if index == 0 { now } else { expired })
        },
        |_, _, _| consumed.set(/*val*/ true),
    );
    assert!(matches!(
        result,
        Err(Error::Host(ArtifactOwnerHostError::CurrentHeadExpired))
    ));
    assert!(!consumed.get());
    sample.set(/*val*/ 0);
    let result = owner.with_current_published_artifact_v1(
        &published.projection,
        current,
        /*maximum_payload_bytes*/ 16_764,
        || {
            let index = sample.replace(sample.get() + 1);
            Ok(if index < 3 { now } else { now - 1 })
        },
        |_, _, _| {
            consumed.set(/*val*/ true);
            42_u32
        },
    );
    assert!(consumed.get());
    assert!(matches!(result, Err(Error::NonMonotonicTime)));
    // Initial loading, the first CURRENT reread and preparation remain in
    // window. Only the clock observation after the final durable reread changes.
    // The original three-sample implementation incorrectly released 42 here.
    let read_final_window = |final_now| {
        sample.set(/*val*/ 0);
        consumed.set(/*val*/ false);
        owner.with_current_published_artifact_v1(
            &published.projection,
            current,
            /*maximum_payload_bytes*/ 16_764,
            || {
                let index = sample.replace(sample.get() + 1);
                Ok(if index < 4 { now } else { final_now })
            },
            |_, _, _| {
                consumed.set(/*val*/ true);
                42_u32
            },
        )
    };
    let result = read_final_window(expired);
    assert!(consumed.get());
    assert!(matches!(
        result,
        Err(Error::Host(ArtifactOwnerHostError::CurrentHeadExpired))
    ));
    let result = read_final_window(now - 1);
    assert!(consumed.get());
    assert!(matches!(result, Err(Error::NonMonotonicTime)));

    let view = owner
        .current_registry_view(now)
        .expect("original current snapshot");
    let snapshot = fixture
        .root
        .path()
        .join("artifacts/registries")
        .join(format!(
            "{}-{}.snapshot",
            view.receipt().head_digest,
            view.receipt().file_digest,
        ));
    let original = fs::read(&snapshot).expect("exact durable CURRENT snapshot");
    let mut corrupt = original.clone();
    corrupt[0] ^= 1;
    let result = owner.with_current_published_artifact_v1(
        &published.projection,
        current,
        /*maximum_payload_bytes*/ 16_764,
        || Ok(now),
        |_, _, _| {
            // Fault injection only in this fixture: an in-memory owner check
            // cannot detect changed durable bytes after preparation.
            fs::write(&snapshot, &corrupt).expect("isolated durable snapshot corruption");
            42_u32
        },
    );
    assert!(matches!(result, Err(Error::Host(_))));
    fs::write(snapshot, original).expect("restore the exact durable registry bytes");
    assert_eq!(owner.registry().snapshot().head_digest, current);
}
