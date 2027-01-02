//! Independent trusted test bootstrap, never model-envelope authority.
use super::*;

pub(super) fn owner_files(
    root: &Path,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
) -> (File, File) {
    let receipt = owner.current_registry_view(/*now*/ 50).unwrap().receipt();
    let manifest = &request.admission.validated_manifest.manifest;
    (
        File::open(root.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        )))
        .unwrap(),
        File::open(root.join("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.bytes_digest
        )))
        .unwrap(),
    )
}

pub(super) fn files(
    root: &Path,
    artifacts: &Path,
    owner: &LearningArtifactOwnerService,
    predecessor: &LearningArtifactPublishRequestV1,
    candidate: &LearningArtifactPublishRequestV1,
) -> RidgeReadoutRestoreFilesV3 {
    let (predecessor_snapshot, predecessor_payload) = owner_files(artifacts, owner, predecessor);
    let (candidate_snapshot, candidate_payload) = owner_files(artifacts, owner, candidate);
    RidgeReadoutRestoreFilesV3 {
        predecessor_restore: File::open(root.join("g2.restore")).unwrap(),
        predecessor_snapshot,
        predecessor_payload,
        candidate_restore: File::open(root.join("g3.restore")).unwrap(),
        candidate_snapshot,
        candidate_payload,
    }
}

pub(super) fn staged<T>(path: &Path, action: impl FnOnce(File) -> T) -> T {
    let temporary = path.with_extension("staged");
    let result = action(create(&temporary));
    fs::rename(temporary, path).unwrap();
    let parent = path.parent().unwrap();
    #[cfg(windows)]
    let directory = {
        use std::os::windows::fs::OpenOptionsExt;
        use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS;
        use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;

        // Match the existing fixture directory-flush contract without creating state.
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)
            .open(parent)
            .unwrap()
    };
    #[cfg(not(windows))]
    let directory = File::open(parent).unwrap();
    sync_directory_handle(&directory).unwrap();
    result
}

pub(super) fn output(value: &CellHeadOutputV1) -> serde_json::Value {
    serde_json::json!({
        "cell_id": value.cell_id.as_str(), "head_digest": value.head_digest.to_string(),
        "action_digest": value.action_digest.to_string(), "logits": value.action_logits_q24.as_ref(),
        "value": value.value_q24, "uncertainty": value.uncertainty_q24, "abstain": value.abstain,
    })
}

pub(super) fn owner_config(
    root: &Path,
    entry: &serde_json::Value,
) -> LearningArtifactOwnerServiceConfigV1 {
    let artifact_root = PathBuf::from(entry["artifact_root"].as_str().unwrap());
    assert!(artifact_root.starts_with(root));
    let empty = DatasetWithdrawalRegistry::new_scoped(DatasetWithdrawalScopeV1 {
        authority_domain_id: id("dataset-authority"),
        registry_id: id("withdrawals"),
        scope_id: id("scope"),
    });
    let scope = empty.scope_digest().unwrap();
    let key: Vec<u8> = serde_json::from_value(entry["public_key"].clone()).unwrap();
    let verifying_key: [u8; 32] = key.try_into().unwrap();
    let signature: Vec<u8> =
        serde_json::from_value(entry["writer_lease_signature"].clone()).unwrap();
    let signer = TrustedArtifactSignerV1 {
        signer_id: id("owner-authority"),
        verifying_key,
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 10,
        valid_from: 1,
        expires_at: 10_000,
        revoked_at: None,
    };
    let trust = ArtifactOwnerTrustV1 {
        registry_id: id("learning-artifacts"),
        withdrawal_scope_digest: scope,
        minimum_registry_generation: Generation::new(/*value*/ 1).unwrap(),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer.clone()],
        head_signers: vec![signer],
    };
    let writer_lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("writer-lease"),
        producer_id: id("ridge-trainer"),
        registry_id: trust.registry_id.clone(),
        withdrawal_scope_digest: scope,
        signer_id: id("owner-authority"),
        signing_key_digest: Digest32::of_bytes(&verifying_key),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: 10,
        expires_at: 1_000,
        signature: signature.try_into().unwrap(),
    };
    let saved = &entry["withdrawal"];
    let withdrawal_registry = read_dataset_withdrawal_snapshot(
        File::open(root.join(entry["withdrawal_file"].as_str().unwrap())).unwrap(),
        DatasetWithdrawalSnapshotReceiptV1 {
            binding: digest("readout-restore-withdrawal-binding-v3"),
            scope_digest: scope,
            head_digest: saved["head"].as_str().unwrap().parse().unwrap(),
            file_digest: saved["file"].as_str().unwrap().parse().unwrap(),
            records: saved["records"].as_u64().unwrap().try_into().unwrap(),
            encoded_bytes: saved["bytes"].as_u64().unwrap().try_into().unwrap(),
        },
    )
    .unwrap();
    LearningArtifactOwnerServiceConfigV1 {
        root: artifact_root,
        trust,
        writer_lease,
        required_current_head: None,
        withdrawal_registry,
        storage_binding: digest("shared-terminal-owner-binding"),
        now: 50,
    }
}
