use super::super::PreparedTerminalHeadPublicationV1;
use super::super::cell_head_payload_schema_digest_v1;
use super::*;
use crate::terminal_head_update::PreparedTerminalHeadUpdateV1;
use codex_hepta_neuron::*;
use codex_hepta_types::FixedQ32;
use std::assert_eq;
use std::fs::File;
#[path = "terminal_head_publication_test_support.rs"]
mod warm;
use warm::Fixture;
use warm::digest;
use warm::id;
use warm::owners;
#[path = "terminal_head_cold_test_support.rs"]
mod support;
use support::*;
#[path = "terminal_head_cold_process_tests.rs"]
mod process_tests;
#[test]
fn strict_codecs_preserve_full_original_receipts_and_reject_alternate_bytes() {
    let pair = Pair::new();
    let bytes = pair.pin.canonical_bytes().expect("pin bytes");
    assert_eq!(
        RetainedTerminalHeadColdPinV1::decode(&bytes, pair.pin.digest().expect("independent pin"))
            .expect("strict pin"),
        pair.pin
    );
    let descriptor = pair.descriptor();
    assert_eq!(descriptor.head.admission, pair.head_request.admission);
    assert_eq!(descriptor.dataset, *pair.fixture.frozen.dataset());
    assert_eq!(
        codec::encode_descriptor(&descriptor).expect("exact descriptor"),
        pair.descriptor_request.payload
    );
    assert!(RetainedTerminalHeadColdPinV1::decode(&bytes, digest("wrong pin")).is_err());
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert!(
        RetainedTerminalHeadColdPinV1::decode(&trailing, Digest32::of_bytes(&trailing)).is_err()
    );
    assert!(
        RetainedTerminalHeadColdPinV1::decode(
            &bytes[..bytes.len() - 1],
            Digest32::of_bytes(&bytes[..bytes.len() - 1])
        )
        .is_err()
    );
    let oversized = vec![0; MAX_DESCRIPTOR_BYTES + 1];
    assert!(
        codec::decode_descriptor(
            &oversized,
            Digest32::of_bytes(&oversized),
            owners::now_ms().expect("clock")
        )
        .is_err()
    );
    let mut count = wire::Reader(&[255, 255, 255, 255]);
    assert!(count.digests(wire::MAX_SOURCE_RECORDS).is_err());
}
#[test]
fn replacing_full_manifest_or_source_profile_cannot_reuse_the_head_ack() {
    let pair = Pair::new();
    let mut descriptor = pair.descriptor();
    let now = owners::now_ms().expect("clock");
    descriptor
        .head
        .admission
        .validated_manifest
        .manifest
        .runtime_tuple_digest = digest("different actual runtime");
    descriptor.head.admission.validated_manifest = validate_artifact_manifest_v2(
        descriptor
            .head
            .admission
            .validated_manifest
            .manifest
            .clone(),
        now,
    )
    .expect("structurally valid different manifest");
    let changed =
        codec::encode_descriptor(&descriptor).expect("encoding does not authenticate ACK");
    assert!(codec::decode_descriptor(&changed, Digest32::of_bytes(&changed), now).is_err());
    let mut descriptor = pair.descriptor();
    descriptor.credit_profile_bytes.push(0);
    assert!(codec::encode_descriptor(&descriptor).is_err());
}
#[test]
fn cold_load_evaluates_exact_readout_and_requires_both_actual_ack_markers() {
    for missing in ["publish-terminal-head", "publish-terminal-head-provenance"] {
        let pair = Pair::new();
        let mut loaded = pair.load().expect("two real ACKs");
        let features = warm::batch(&pair.head);
        assert_eq!(
            loaded
                .evaluate(
                    &pair.owner,
                    &pair.fixture.ledger,
                    &features,
                    owners::now_ms().expect("clock")
                )
                .expect("readout"),
            pair.head.evaluate(&features).expect("reference head")
        );
        // Controlled final-marker loss leaves WitnessDurable, not Acknowledged.
        let operation_digest = Digest32::of_bytes(missing.as_bytes());
        std::fs::remove_file(
            pair.config
                .root
                .join("transactions")
                .join(format!("{operation_digest}-4.checkpoint")),
        )
        .expect("remove only final marker");
        let request = if missing == "publish-terminal-head" {
            &pair.head_request
        } else {
            &pair.descriptor_request
        };
        assert!(
            pair.owner
                .acknowledged_publication_receipt(request)
                .expect("actual incomplete publication")
                .is_none()
        );
        assert!(
            pair.load().is_err(),
            "one actual ACK is insufficient in either direction"
        );
    }
}
#[test]
fn tamper_of_either_durable_payload_blocks_cold_loading() {
    for descriptor in [false, true] {
        let pair = Pair::new();
        let manifest = if descriptor {
            &pair.descriptor_request.admission.validated_manifest
        } else {
            &pair.head_request.admission.validated_manifest
        };
        let path = payload_path(&pair.config.root, manifest);
        let mut bytes = std::fs::read(&path).expect("actual durable bytes");
        let last = bytes.len() - 1;
        bytes[last] ^= 1;
        std::fs::write(path, bytes).expect("controlled payload corruption");
        assert!(pair.load().is_err());
    }
}
#[test]
fn source_correction_closes_both_caches_and_preserves_historical_ack_only() {
    let mut pair = Pair::new();
    let mut loaded = pair.load().expect("cold consumer");
    warm::correct_source(&mut pair.fixture, owners::now_ms().expect("clock"));
    assert!(
        loaded
            .evaluate(
                &pair.owner,
                &pair.fixture.ledger,
                &warm::batch(&pair.head),
                owners::now_ms().expect("clock")
            )
            .is_err()
    );
    assert!(matches!(
        loaded.evaluate(
            &pair.owner,
            &pair.fixture.ledger,
            &warm::batch(&pair.head),
            owners::now_ms().expect("clock")
        ),
        Err(TerminalHeadColdErrorV1::Publication(
            TerminalHeadPublicationErrorV1::Pin(PinnedCandidateLoadError::Unavailable)
        ))
    ));
    assert!(pair.load().is_err());
    assert!(
        pair.owner
            .acknowledged_publication_receipt(&pair.head_request)
            .expect("head historical ACK")
            .is_some()
    );
    assert!(
        pair.owner
            .acknowledged_publication_receipt(&pair.descriptor_request)
            .expect("descriptor historical ACK")
            .is_some()
    );
}
#[test]
fn installed_source_withdrawal_blocks_cold_use_and_reload() {
    let mut pair = Pair::new();
    let mut loaded = pair.load().expect("cold consumer");
    let mut withdrawals = pair.owner.withdrawal_registry().clone();
    withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("cold-source-withdrawal"),
            dataset_digest: pair.fixture.frozen.dataset().snapshot.dataset_digest,
            source_tombstone_digest: digest("host-tombstone"),
            authority_id: id("native-dataset-authority"),
            credential_chain_digest: digest("test-host-authenticated-chain"),
            signing_key_digest: digest("test-host-authenticated-key"),
            authority_epoch: 1,
            issued_at: owners::now_ms().expect("clock"),
        })
        .expect("host-authenticated notice");
    pair.owner
        .install_withdrawal_frontier(withdrawals)
        .expect("original monotonic frontier");
    assert!(
        loaded
            .evaluate(
                &pair.owner,
                &pair.fixture.ledger,
                &warm::batch(&pair.head),
                owners::now_ms().expect("clock")
            )
            .is_err()
    );
    assert!(matches!(
        loaded.evaluate(
            &pair.owner,
            &pair.fixture.ledger,
            &warm::batch(&pair.head),
            owners::now_ms().expect("clock")
        ),
        Err(TerminalHeadColdErrorV1::Publication(
            TerminalHeadPublicationErrorV1::Pin(PinnedCandidateLoadError::Unavailable)
        ))
    ));
    assert!(pair.load().is_err());
}

#[path = "terminal_head_cold_revocation_tests.rs"]
mod revocation_tests;

fn registry_snapshot_path(root: &std::path::Path, head: Digest32) -> std::path::PathBuf {
    let prefix = format!("{head}-");
    std::fs::read_dir(root.join("registries"))
        .expect("actual owner snapshots")
        .map(|entry| entry.expect("snapshot entry").path())
        .find(|path| {
            path.file_name()
                .expect("snapshot name")
                .to_string_lossy()
                .starts_with(&prefix)
        })
        .expect("exact original owner snapshot")
}
#[test]
fn public_evaluate_stays_closed_after_current_view_corruption_is_repaired() {
    let pair = Pair::new();
    let mut loaded = pair.load().expect("cold consumer");
    let current = pair
        .owner
        .current_registry_view(owners::now_ms().expect("clock"))
        .expect("actual current owner");
    let path = registry_snapshot_path(&pair.config.root, current.receipt().head_digest);
    let saved = std::fs::read(&path).expect("original current snapshot bytes");
    let mut corrupt = saved.clone();
    let last = corrupt.len() - 1;
    corrupt[last] ^= 1;
    std::fs::write(&path, corrupt).expect("controlled current view corruption");
    assert!(matches!(
        loaded.evaluate(
            &pair.owner,
            &pair.fixture.ledger,
            &warm::batch(&pair.head),
            owners::now_ms().expect("clock")
        ),
        Err(TerminalHeadColdErrorV1::Publication(
            TerminalHeadPublicationErrorV1::Owner(_)
        ))
    ));
    std::fs::write(&path, saved).expect("restore exact original owner bytes");
    pair.owner
        .current_registry_view(owners::now_ms().expect("clock"))
        .expect("owner reads restored snapshot");
    assert!(matches!(
        loaded.evaluate(
            &pair.owner,
            &pair.fixture.ledger,
            &warm::batch(&pair.head),
            owners::now_ms().expect("clock")
        ),
        Err(TerminalHeadColdErrorV1::Publication(
            TerminalHeadPublicationErrorV1::Pin(PinnedCandidateLoadError::Unavailable)
        ))
    ));
    let mut reloaded = pair.load().expect("explicit fresh load after repair");
    assert_eq!(
        reloaded
            .evaluate(
                &pair.owner,
                &pair.fixture.ledger,
                &warm::batch(&pair.head),
                owners::now_ms().expect("clock")
            )
            .expect("fresh owner use"),
        pair.head
            .evaluate(&warm::batch(&pair.head))
            .expect("actual reference head")
    );
}
#[test]
fn public_loader_rejects_actual_snapshot_files_from_different_owner_cohorts() {
    let pair = Pair::new();
    let historical_head = pair.head_request.signed_current_head.witness.head_digest;
    assert_ne!(
        historical_head,
        pair.owner.registry().snapshot().head_digest
    );
    let historical = registry_snapshot_path(&pair.config.root, historical_head);
    for replace_descriptor in [false, true] {
        let mut files = pair.files();
        if replace_descriptor {
            files.descriptor_snapshot = File::open(&historical).expect("actual head-only cohort");
        } else {
            files.head_snapshot = File::open(&historical).expect("actual head-only cohort");
        }
        assert!(
            load_terminal_head_cold_v1(
                pair.pin.clone(),
                &pair.owner,
                &pair.fixture.ledger,
                files,
                owners::now_ms().expect("clock")
            )
            .is_err()
        );
    }
    pair.load()
        .expect("both actual current cohort files remain valid");
}
