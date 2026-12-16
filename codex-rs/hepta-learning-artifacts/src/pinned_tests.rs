use std::fmt::Debug;
use std::fs;
use std::fs::File;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::*;
use crate::ArtifactEvent;
use crate::ArtifactKind;
use crate::ArtifactRegistry;
use crate::ArtifactState;
use crate::CreateOnlyArtifactFile;
use crate::StateChange;
use crate::test_support::artifact_test_dir;
use crate::write_candidate_payload;
use crate::write_registry_snapshot;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected test fixture error: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn manifest(
    artifact_id: &str,
    generation: u64,
    predecessor_id: Option<&str>,
    payload: &[u8],
) -> ArtifactManifest {
    ArtifactManifest {
        artifact_id: id(artifact_id),
        kind: ArtifactKind::Policy,
        generation: must(Generation::new(generation)),
        predecessor_id: predecessor_id.map(id),
        content_digest: Digest32::of_bytes(payload),
        objective_digest: Digest32::of_bytes(b"objective-v1"),
        support_digest: Digest32::of_bytes(b"support-v1"),
        producer_id: id("producer"),
        compatibility_digest: Digest32::of_bytes(b"runtime-compatibility-v1"),
        encoded_size_bytes: payload.len() as u64,
    }
}

fn register(registry: &mut ArtifactRegistry, event_id: &str, manifest: ArtifactManifest) {
    must(registry.append(ArtifactEvent::Register {
        event_id: id(event_id),
        manifest,
    }));
}

fn binding() -> Digest32 {
    Digest32::of_bytes(b"independently-retained-host-epoch-v1")
}

fn write_payload(
    directory: &TempDir,
    registry: &ArtifactRegistry,
    manifest: &ArtifactManifest,
    bytes: &[u8],
) {
    must(write_candidate_payload(
        must(CreateOnlyArtifactFile::create(
            directory.path().join("payload"),
        )),
        registry,
        &manifest.artifact_id,
        bytes,
    ));
}

fn write_snapshot(directory: &TempDir, registry: &ArtifactRegistry) -> RegistrySnapshotReceipt {
    must(write_registry_snapshot(
        must(CreateOnlyArtifactFile::create(
            directory.path().join("snapshot"),
        )),
        registry,
        binding(),
    ))
}

fn load(
    directory: &TempDir,
    registry_receipt: RegistrySnapshotReceipt,
    manifest: ArtifactManifest,
) -> Result<LoadedPinnedCandidate, PinnedCandidateLoadError> {
    load_pinned_candidate(
        must(File::open(directory.path().join("snapshot"))),
        must(File::open(directory.path().join("payload"))),
        PinnedCandidateSpec {
            registry_receipt,
            manifest,
        },
    )
}

#[test]
fn loads_exact_pinned_manifest_and_payload() {
    let directory = artifact_test_dir();
    let bytes = b"policy-v1";
    let expected_manifest = manifest(
        "policy", /*generation*/ 1, /*predecessor_id*/ None, bytes,
    );
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "register-policy", expected_manifest.clone());
    write_payload(&directory, &registry, &expected_manifest, bytes);
    let receipt = write_snapshot(&directory, &registry);

    let expected = PinnedCandidateSpec {
        registry_receipt: receipt,
        manifest: expected_manifest,
    };
    let loaded = must(load(
        &directory,
        expected.registry_receipt,
        expected.manifest.clone(),
    ));
    let (actual_spec, actual_bytes) = loaded.into_parts();
    assert_eq!(actual_spec, expected);
    assert_eq!(actual_bytes, bytes);
}

#[test]
fn wrong_epoch_binding_is_rejected() {
    let directory = artifact_test_dir();
    let bytes = b"policy-v1";
    let expected_manifest = manifest(
        "policy", /*generation*/ 1, /*predecessor_id*/ None, bytes,
    );
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "register-policy", expected_manifest.clone());
    write_payload(&directory, &registry, &expected_manifest, bytes);
    let mut receipt = write_snapshot(&directory, &registry);
    receipt.binding = Digest32::of_bytes(b"wrong-host-epoch");

    assert!(matches!(
        load(&directory, receipt, expected_manifest),
        Err(PinnedCandidateLoadError::Storage(
            ArtifactStorageError::Corrupt
        ))
    ));
}

#[test]
fn objective_and_compatibility_drift_are_pin_mismatches() {
    let directory = artifact_test_dir();
    let bytes = b"policy-v1";
    let expected_manifest = manifest(
        "policy", /*generation*/ 1, /*predecessor_id*/ None, bytes,
    );
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "register-policy", expected_manifest.clone());
    write_payload(&directory, &registry, &expected_manifest, bytes);
    let receipt = write_snapshot(&directory, &registry);

    let mut wrong_objective = expected_manifest.clone();
    wrong_objective.objective_digest = Digest32::of_bytes(b"objective-v2");
    assert!(matches!(
        load(&directory, receipt, wrong_objective),
        Err(PinnedCandidateLoadError::PinMismatch)
    ));

    let mut wrong_compatibility = expected_manifest;
    wrong_compatibility.compatibility_digest = Digest32::of_bytes(b"runtime-compatibility-v2");
    assert!(matches!(
        load(&directory, receipt, wrong_compatibility),
        Err(PinnedCandidateLoadError::PinMismatch)
    ));
}

#[test]
fn revoked_ancestor_blocks_loading() {
    let directory = artifact_test_dir();
    let bytes = b"policy-v2";
    let predecessor = manifest(
        "policy-v1",
        /*generation*/ 1,
        /*predecessor_id*/ None,
        b"policy-v1",
    );
    let expected_manifest = manifest("policy-v2", /*generation*/ 2, Some("policy-v1"), bytes);
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "register-v1", predecessor);
    register(&mut registry, "register-v2", expected_manifest.clone());
    write_payload(&directory, &registry, &expected_manifest, bytes);
    must(registry.append(ArtifactEvent::Revoke(StateChange {
        event_id: id("revoke-v1"),
        artifact_id: id("policy-v1"),
        evaluator_id: id("independent-evaluator"),
        reason_digest: Digest32::of_bytes(b"revocation-reason"),
    })));
    let receipt = write_snapshot(&directory, &registry);

    assert_eq!(
        registry.state(&id("policy-v1")),
        Some(ArtifactState::Revoked)
    );
    assert!(matches!(
        load(&directory, receipt, expected_manifest),
        Err(PinnedCandidateLoadError::Storage(
            ArtifactStorageError::Unavailable
        ))
    ));
}

#[test]
fn quarantined_candidate_blocks_loading() {
    let directory = artifact_test_dir();
    let bytes = b"policy-v1";
    let expected_manifest = manifest(
        "policy", /*generation*/ 1, /*predecessor_id*/ None, bytes,
    );
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "register-policy", expected_manifest.clone());
    write_payload(&directory, &registry, &expected_manifest, bytes);
    must(registry.append(ArtifactEvent::Quarantine(StateChange {
        event_id: id("quarantine-policy"),
        artifact_id: expected_manifest.artifact_id.clone(),
        evaluator_id: id("independent-evaluator"),
        reason_digest: Digest32::of_bytes(b"quarantine-reason"),
    })));
    let receipt = write_snapshot(&directory, &registry);

    assert!(matches!(
        load(&directory, receipt, expected_manifest),
        Err(PinnedCandidateLoadError::Storage(
            ArtifactStorageError::Unavailable
        ))
    ));
}

#[test]
fn tampered_payload_is_rejected() {
    let directory = artifact_test_dir();
    let bytes = b"policy-v1";
    let expected_manifest = manifest(
        "policy", /*generation*/ 1, /*predecessor_id*/ None, bytes,
    );
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "register-policy", expected_manifest.clone());
    write_payload(&directory, &registry, &expected_manifest, bytes);
    let receipt = write_snapshot(&directory, &registry);
    must(fs::write(directory.path().join("payload"), b"tampered!"));

    assert!(matches!(
        load(&directory, receipt, expected_manifest),
        Err(PinnedCandidateLoadError::Storage(
            ArtifactStorageError::PayloadMismatch
        ))
    ));
}

fn write_view(
    directory: &TempDir,
    registry: &ArtifactRegistry,
    name: &str,
) -> (File, RegistrySnapshotReceipt) {
    let receipt = must(write_registry_snapshot(
        must(CreateOnlyArtifactFile::create(directory.path().join(name))),
        registry,
        binding(),
    ));
    (must(File::open(directory.path().join(name))), receipt)
}

#[test]
fn cached_consumer_observes_revocation_before_use_and_cannot_revive_from_backup() {
    let directory = artifact_test_dir();
    let bytes = b"cached-policy";
    let selected = manifest(
        "policy", /*generation*/ 1, /*predecessor_id*/ None, bytes,
    );
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "register", selected.clone());
    write_payload(&directory, &registry, &selected, bytes);
    let original = write_snapshot(&directory, &registry);
    let mut cached = RevalidatingCandidate::new(must(load(&directory, original, selected)));
    let (file, current) = write_view(&directory, &registry, "current");
    assert_eq!(
        must(cached.with_unverified_current(file, current, <[u8]>::to_vec)),
        bytes
    );
    must(registry.append(ArtifactEvent::Revoke(StateChange {
        event_id: id("revoke"),
        artifact_id: id("policy"),
        evaluator_id: id("external-observer"),
        reason_digest: Digest32::of_bytes(b"withdrawn"),
    })));
    let (file, current) = write_view(&directory, &registry, "revoked");
    assert_eq!(
        cached.with_unverified_current(file, current, |_| panic!("revoked bytes reached consumer")),
        Err::<(), _>(PinnedCandidateLoadError::Ineligible)
    );
    assert_eq!(
        cached.with_unverified_current(
            must(File::open(directory.path().join("snapshot"))),
            original,
            |_| panic!("backup revived consumer")
        ),
        Err::<(), _>(PinnedCandidateLoadError::Unavailable)
    );
}

#[test]
fn cached_consumer_rejects_longer_fork_and_backwards_frontier() {
    for fork in [false, true] {
        let directory = artifact_test_dir();
        let selected = manifest(
            "policy", /*generation*/ 1, /*predecessor_id*/ None, b"value",
        );
        let mut registry = ArtifactRegistry::new();
        register(&mut registry, "register", selected.clone());
        write_payload(&directory, &registry, &selected, b"value");
        let old = write_snapshot(&directory, &registry);
        let mut cached = RevalidatingCandidate::new(must(load(&directory, old, selected.clone())));
        register(
            &mut registry,
            "other",
            manifest(
                "other", /*generation*/ 1, /*predecessor_id*/ None, b"other",
            ),
        );
        let (file, current) = write_view(&directory, &registry, "extended");
        must(cached.with_unverified_current(file, current, |_| ()));
        let (file, receipt) = if fork {
            let mut forked = ArtifactRegistry::new();
            register(&mut forked, "different-event", selected);
            register(
                &mut forked,
                "fork-2",
                manifest(
                    "fork-2", /*generation*/ 1, /*predecessor_id*/ None, b"two",
                ),
            );
            register(
                &mut forked,
                "fork-3",
                manifest(
                    "fork-3", /*generation*/ 1, /*predecessor_id*/ None, b"three",
                ),
            );
            write_view(&directory, &forked, "fork")
        } else {
            (must(File::open(directory.path().join("snapshot"))), old)
        };
        assert_eq!(
            cached.with_unverified_current(file, receipt, |_| panic!("bad history consumed")),
            Err::<(), _>(PinnedCandidateLoadError::FrontierMismatch)
        );
    }
}

#[test]
fn cached_consumer_rejects_new_scope_and_corrupt_current_file_without_calling_consumer() {
    for scope_change in [false, true] {
        let directory = artifact_test_dir();
        let selected = manifest(
            "policy", /*generation*/ 1, /*predecessor_id*/ None, b"value",
        );
        let mut registry = ArtifactRegistry::new();
        register(&mut registry, "register", selected.clone());
        write_payload(&directory, &registry, &selected, b"value");
        let old = write_snapshot(&directory, &registry);
        let mut cached = RevalidatingCandidate::new(must(load(&directory, old, selected)));
        let (file, mut current) = write_view(&directory, &registry, "current");
        if scope_change {
            current.binding = Digest32::of_bytes(b"different-host");
        } else {
            must(fs::write(directory.path().join("current"), b"truncated"));
        }
        assert!(
            cached
                .with_unverified_current(file, current, |_| panic!("invalid view consumed"))
                .is_err()
        );
        assert_eq!(
            cached.with_unverified_current(
                must(File::open(directory.path().join("snapshot"))),
                old,
                |_| ()
            ),
            Err(PinnedCandidateLoadError::Unavailable)
        );
    }
}

#[test]
fn current_view_acquisition_failure_permanently_closes_cached_consumer() {
    let directory = artifact_test_dir();
    let selected = manifest(
        "policy", /*generation*/ 1, /*predecessor_id*/ None, b"value",
    );
    let mut registry = ArtifactRegistry::new();
    register(&mut registry, "register", selected.clone());
    write_payload(&directory, &registry, &selected, b"value");
    let old = write_snapshot(&directory, &registry);
    let mut cached = RevalidatingCandidate::new(must(load(&directory, old, selected)));

    let error = PinnedCandidateLoadError::from(ArtifactStorageError::Unavailable);
    assert_eq!(
        cached.with_current_result(Err(error), |_| panic!("failed acquisition consumed")),
        Err::<(), _>(error)
    );
    let (file, current) = write_view(&directory, &registry, "current");
    assert_eq!(
        cached.with_unverified_current(file, current, |_| panic!("closed cache consumed")),
        Err::<(), _>(PinnedCandidateLoadError::Unavailable)
    );
}

#[path = "pinned_provenance_tests.rs"]
mod provenance_tests;
