//! Original owner publications exercise duplicate snapshot bytes, not fake grants.
use super::*;
use crate::ArtifactStorageError;
use crate::LoadedPinnedCandidate;
use crate::PinnedCandidateLoadError;
use crate::RegistrySnapshotReceipt;
use crate::VerifiedCurrentArtifactViewV2;
use crate::load_pinned_candidate;
use pretty_assertions::assert_eq;
use std::path::Path;

fn snapshot_path(directory: &TempDir, receipt: RegistrySnapshotReceipt) -> PathBuf {
    directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ))
}

fn payload_path(directory: &TempDir, request: &LearningArtifactPublishRequestV1) -> PathBuf {
    let value = &request.admission.validated_manifest.manifest;
    directory
        .path()
        .join("payloads")
        .join(format!("{}-{}.bin", value.artifact_id, value.bytes_digest))
}

fn compare_loads(
    snapshot: &Path,
    payload: &Path,
    current: &VerifiedCurrentArtifactViewV2,
) -> Result<(crate::PinnedCandidateSpec, Vec<u8>), PinnedCandidateLoadError> {
    let old = load_pinned_candidate(
        fs::File::open(snapshot).fixture("caller snapshot"),
        fs::File::open(payload).fixture("real payload"),
        current.pinned_spec(),
    )
    .map(LoadedPinnedCandidate::into_parts);
    let reused = load_pinned_candidate_v2(
        fs::File::open(snapshot).fixture("caller snapshot"),
        fs::File::open(payload).fixture("real payload"),
        current,
    )
    .map(LoadedPinnedCandidate::into_parts);
    assert_eq!(reused, old);
    reused
}

#[test]
fn owner_v2_snapshot_reuse_matches_original_loader_after_current_change_and_restart() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut owner = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    publish_node(
        &mut owner,
        "a",
        /*generation*/ 1,
        vec![],
        vec![digest("a")],
    );
    publish_node(
        &mut owner,
        "b",
        /*generation*/ 1,
        vec![],
        vec![digest("b")],
    );
    let target = publish_node(
        &mut owner,
        "target",
        /*generation*/ 2,
        vec![id("a"), id("b")],
        vec![digest("a"), digest("b")],
    );
    let current = owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("full owner graph");
    let old_snapshot = snapshot_path(&directory, current.registry_receipt());
    let payload = payload_path(&directory, &target);
    let accepted = compare_loads(&old_snapshot, &payload, &current).fixture("equivalent bytes");

    let next = publish_node(
        &mut owner,
        "other",
        /*generation*/ 1,
        vec![],
        vec![digest("other")],
    );
    assert!(
        owner
            .revalidate_current_artifact_view_v2(&current, /*now*/ 20)
            .is_err()
    );
    config.required_current_head = Some(next.signed_current_head);
    drop(owner);
    let owner = LearningArtifactOwnerService::open(config).fixture("cold owner");
    let refreshed = owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("fresh full graph");
    assert_eq!(
        compare_loads(&old_snapshot, &payload, &refreshed),
        Err(PinnedCandidateLoadError::Storage(
            ArtifactStorageError::Corrupt
        )),
    );
    let exact = snapshot_path(&directory, refreshed.registry_receipt());
    let caller_copy = directory.path().join("caller-exact-copy");
    fs::copy(&exact, &caller_copy).fixture("duplicate input bytes");
    let loaded =
        compare_loads(&caller_copy, &payload, &refreshed).fixture("fresh equivalent bytes");
    assert_eq!(
        (loaded.0.manifest, loaded.1),
        (accepted.0.manifest, accepted.1)
    );
    assert_eq!(
        owner
            .current_registry_view(/*now*/ 20)
            .fixture("current")
            .receipt(),
        refreshed.registry_receipt(),
    );
}

#[test]
fn owner_v2_snapshot_reuse_still_reads_changed_truncated_grown_and_oversized_inputs() {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let target = publish_node(
        &mut owner,
        "target",
        /*generation*/ 1,
        vec![],
        vec![digest("target")],
    );
    let current = owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("owner view");
    let original =
        fs::read(snapshot_path(&directory, current.registry_receipt())).fixture("canonical bytes");
    let payload = payload_path(&directory, &target);
    let mut changed = original.clone();
    changed[0] ^= 1;
    let mut truncated = original.clone();
    truncated.pop();
    let mut grown = original.clone();
    grown.push(b'\n');
    for (label, bytes) in [
        ("changed", changed),
        ("truncated", truncated),
        ("grown", grown),
    ] {
        let caller = directory.path().join(format!("caller-{label}"));
        fs::write(&caller, bytes).fixture("replace caller input");
        assert_eq!(
            compare_loads(&caller, &payload, &current),
            Err(PinnedCandidateLoadError::Storage(
                ArtifactStorageError::Corrupt
            )),
            "{label}",
        );
    }
    let oversized = directory.path().join("caller-oversized");
    let file = fs::File::create(&oversized).fixture("sparse caller input");
    file.set_len(8 * 1024 * 1024 + 1)
        .fixture("over global byte quota");
    drop(file);
    assert_eq!(
        compare_loads(&oversized, &payload, &current),
        Err(PinnedCandidateLoadError::Storage(
            ArtifactStorageError::Capacity
        )),
    );
    let legal = snapshot_path(&directory, current.registry_receipt());
    compare_loads(&legal, &payload, &current).fixture("unmodified owner still usable");
}

#[test]
fn owner_v2_snapshot_reuse_preserves_exclusive_lock_refusal() {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let target = publish_node(
        &mut owner,
        "target",
        /*generation*/ 1,
        vec![],
        vec![digest("target")],
    );
    let current = owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("owner view");
    let snapshot = snapshot_path(&directory, current.registry_receipt());
    let payload = payload_path(&directory, &target);
    let held = fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(&snapshot)
        .fixture("independent exclusive holder");
    held.try_lock().fixture("exclusive snapshot lock");
    assert_eq!(
        compare_loads(&snapshot, &payload, &current),
        Err(PinnedCandidateLoadError::Storage(
            ArtifactStorageError::Busy
        )),
    );
    held.unlock().fixture("release holder");
    compare_loads(&snapshot, &payload, &current).fixture("legal after unlock");
}

#[cfg(unix)]
#[test]
fn owner_v2_snapshot_reuse_preserves_nonregular_file_refusal() {
    let directory = artifact_test_dir();
    let mut owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let target = publish_node(
        &mut owner,
        "target",
        /*generation*/ 1,
        vec![],
        vec![digest("target")],
    );
    let current = owner
        .current_artifact_view_v2(&id("target"), /*now*/ 20)
        .fixture("owner view");
    assert_eq!(
        compare_loads(
            directory.path(),
            &payload_path(&directory, &target),
            &current
        ),
        Err(PinnedCandidateLoadError::Storage(
            ArtifactStorageError::NotRegular
        )),
    );
}
