use super::*;
use crate::test_support::FixtureValue;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).fixture("stable ID")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn publish_fixture() -> (Vec<u8>, PublishArtifactCommandV1) {
    let expected = PublishArtifactCommandV1 {
        operation_id: id("retained-command"),
        expected_withdrawal_head: digest("withdrawal-head"),
        expected_registry_predecessor_head: digest("registry-predecessor"),
        manifest: ArtifactManifestCommandV1 {
            manifest: LearningArtifactManifestV2 {
                artifact_id: id("candidate"),
                kind: ArtifactKind::Model,
                generation: Generation::new(/*value*/ 2).fixture("generation"),
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                source_dataset_digests: vec![digest("dataset")],
                lineage_digests: vec![digest("lineage")],
                predecessor_ids: vec![id("previous")],
                rollback_predecessor: Some(id("rollback")),
                bytes_digest: digest("payload"),
                encoded_size_bytes: 7,
                training_code_digest: digest("training-code"),
                runtime_tuple_digest: digest("runtime"),
                device_profile_digest: digest("device"),
                objective_class_digest: digest("objective"),
                compatibility_digest: digest("compatibility"),
                schema_profile_digest: digest("schema-profile"),
                normalization_digest: digest("normalization"),
                producer_id: id("trainer"),
                created_at: 20,
                expires_at: 1_000,
            },
        },
        payload: b"payload".to_vec(),
        signed_current_head: SignedCurrentArtifactHeadV1 {
            withdrawal_scope_digest: digest("withdrawal-scope"),
            binding: digest("storage-binding"),
            witness: RegistryHeadWitnessV1 {
                registry_id: id("registry"),
                generation: Generation::new(/*value*/ 3).fixture("head generation"),
                head_digest: digest("current-head"),
                predecessor_head_digest: digest("registry-predecessor"),
                authority_epoch: 4,
                signer_id: id("owner-signer"),
                signing_key_digest: digest("signing-key"),
                issued_at: 30,
                expires_at: 900,
            },
            signature: [0; 64],
        },
        now: 40,
    };
    let manifest = &expected.manifest.manifest;
    let head = &expected.signed_current_head;
    let witness = &head.witness;
    let fields = [
        ("schema", PUBLISH_SCHEMA.to_owned()),
        ("operation_id", expected.operation_id.to_string()),
        (
            "expected_withdrawal_head",
            expected.expected_withdrawal_head.to_string(),
        ),
        (
            "expected_registry_predecessor_head",
            expected.expected_registry_predecessor_head.to_string(),
        ),
        ("artifact_id", manifest.artifact_id.to_string()),
        ("kind", "model".to_owned()),
        ("generation", "2".to_owned()),
        ("provenance_mode", "dataset_derived".to_owned()),
        ("source_dataset_digests", digest("dataset").to_string()),
        ("lineage_digests", digest("lineage").to_string()),
        ("predecessor_ids", "previous".to_owned()),
        ("rollback_predecessor", "rollback".to_owned()),
        ("bytes_digest", manifest.bytes_digest.to_string()),
        (
            "encoded_size_bytes",
            manifest.encoded_size_bytes.to_string(),
        ),
        (
            "training_code_digest",
            manifest.training_code_digest.to_string(),
        ),
        (
            "runtime_tuple_digest",
            manifest.runtime_tuple_digest.to_string(),
        ),
        (
            "device_profile_digest",
            manifest.device_profile_digest.to_string(),
        ),
        (
            "objective_class_digest",
            manifest.objective_class_digest.to_string(),
        ),
        (
            "compatibility_digest",
            manifest.compatibility_digest.to_string(),
        ),
        (
            "schema_profile_digest",
            manifest.schema_profile_digest.to_string(),
        ),
        (
            "normalization_digest",
            manifest.normalization_digest.to_string(),
        ),
        ("producer_id", manifest.producer_id.to_string()),
        ("created_at", manifest.created_at.to_string()),
        ("expires_at", manifest.expires_at.to_string()),
        ("payload_hex", "7061796c6f6164".to_owned()),
        (
            "head_withdrawal_scope_digest",
            head.withdrawal_scope_digest.to_string(),
        ),
        ("head_binding", head.binding.to_string()),
        ("head_registry_id", witness.registry_id.to_string()),
        ("head_generation", "3".to_owned()),
        ("head_digest", witness.head_digest.to_string()),
        (
            "head_predecessor_head_digest",
            witness.predecessor_head_digest.to_string(),
        ),
        ("head_authority_epoch", witness.authority_epoch.to_string()),
        ("head_signer_id", witness.signer_id.to_string()),
        (
            "head_signing_key_digest",
            witness.signing_key_digest.to_string(),
        ),
        ("head_issued_at", witness.issued_at.to_string()),
        ("head_expires_at", witness.expires_at.to_string()),
        ("head_signature", "00".repeat(/*n*/ 64)),
        ("now", expected.now.to_string()),
    ];
    let wire = fields
        .into_iter()
        .map(|(name, value)| format!("{name}={value}\n"))
        .collect::<String>()
        .into_bytes();
    (wire, expected)
}

#[test]
fn retained_publish_command_preserves_complete_untrusted_identity() {
    let (wire, expected) = publish_fixture();
    assert_eq!(PublishArtifactCommandV1::decode(&wire), Ok(expected));
}

#[test]
fn retained_publish_command_rejects_payload_drift_before_dispatch() {
    let (wire, _) = publish_fixture();
    let text = String::from_utf8(wire).fixture("fixture UTF-8");
    for (from, to, error) in [
        (
            "encoded_size_bytes=7\n",
            "encoded_size_bytes=8\n",
            ArtifactOwnerCommandDecodeError::PayloadLength,
        ),
        (
            "payload_hex=7061796c6f6164\n",
            "payload_hex=7061796c6f6165\n",
            ArtifactOwnerCommandDecodeError::PayloadDigest,
        ),
        (
            "payload_hex=7061796c6f6164\n",
            "payload_hex=7061796c6f616g\n",
            ArtifactOwnerCommandDecodeError::InvalidHex,
        ),
    ] {
        let changed = text.replace(from, to);
        assert_ne!(changed, text);
        assert_eq!(
            PublishArtifactCommandV1::decode(changed.as_bytes()),
            Err(error)
        );
    }
}

#[test]
fn retained_publish_command_rejects_duplicate_truncated_and_oversized_input() {
    let (mut duplicate, _) = publish_fixture();
    duplicate.extend_from_slice(b"operation_id=replacement\n");
    assert_eq!(
        PublishArtifactCommandV1::decode(&duplicate),
        Err(ArtifactOwnerCommandDecodeError::NonCanonical)
    );
    let (mut truncated, _) = publish_fixture();
    truncated.pop();
    assert_eq!(
        PublishArtifactCommandV1::decode(&truncated),
        Err(ArtifactOwnerCommandDecodeError::NonCanonical)
    );
    assert_eq!(
        PublishArtifactCommandV1::decode(&vec![b'x'; MAX_COMMAND_BYTES + 1]),
        Err(ArtifactOwnerCommandDecodeError::Capacity)
    );
}

#[test]
fn retained_withdrawal_command_keeps_path_and_receipt_as_untrusted_data() {
    let directory = crate::test_support::artifact_test_dir();
    let snapshot_path = directory.path().join("not-created.snapshot");
    let receipt = DatasetWithdrawalSnapshotReceiptV1 {
        binding: digest("binding"),
        scope_digest: digest("scope"),
        head_digest: digest("head"),
        file_digest: digest("file"),
        records: 3,
        encoded_bytes: 123,
    };
    let path = snapshot_path.to_str().fixture("fixture path UTF-8");
    let wire = format!(
        "schema={INSTALL_WITHDRAWAL_SCHEMA}\nsnapshot_path={path}\nbinding={}\nscope_digest={}\nhead_digest={}\nfile_digest={}\nrecords={}\nencoded_bytes={}\n",
        receipt.binding,
        receipt.scope_digest,
        receipt.head_digest,
        receipt.file_digest,
        receipt.records,
        receipt.encoded_bytes,
    );
    assert_eq!(
        InstallWithdrawalSnapshotCommandV1::decode(wire.as_bytes()),
        Ok(InstallWithdrawalSnapshotCommandV1 {
            snapshot_path: snapshot_path.clone(),
            receipt,
        })
    );
    assert!(!snapshot_path.exists());
    let relative = wire.replace(
        &format!("snapshot_path={path}\n"),
        "snapshot_path=relative.snapshot\n",
    );
    assert_eq!(
        InstallWithdrawalSnapshotCommandV1::decode(relative.as_bytes()),
        Err(ArtifactOwnerCommandDecodeError::InvalidPath)
    );
}
