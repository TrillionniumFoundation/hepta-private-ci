//! Real closed owners and original artifact files. Historical input never
//! reconstructs a live model slot; only the original Load creates a new one.
use std::collections::BTreeMap;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::SignedCurrentArtifactHeadV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;
use tokio::task::JoinHandle;

use crate::AgentdError;
use crate::PublishedSharedTerminalCandidateV1;
use crate::SharedRetrievalPublicationHistoryV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intuition_policy::shared_terminal_runtime_tests::support::artifact_owner_config;
use crate::intuition_policy::shared_terminal_runtime_tests::support::reopen_artifact_owner;
use crate::intuition_policy::shared_terminal_runtime_tests::training::publication_request_until;

use super::super::id;
use super::RetrievalCapture;
use super::append_targets;
use super::freeze;
use super::now;
use super::support::cold_reopen_with_artifacts;

struct PublishedCase {
    fixture: RetrievalCapture,
    task: JoinHandle<Result<(), AgentdError>>,
    history: Vec<u8>,
    receipt: ArtifactPublicationReceiptV1,
    request: LearningArtifactPublishRequestV1,
    snapshot: PathBuf,
    payload: PathBuf,
    old_model: SharedTerminalRuntimeModelV1,
}
struct ReopenedCase {
    fixture: RetrievalCapture,
    task: JoinHandle<Result<(), AgentdError>>,
    history: Vec<u8>,
    receipt: ArtifactPublicationReceiptV1,
    snapshot: PathBuf,
    payload: PathBuf,
    old_model: SharedTerminalRuntimeModelV1,
}

fn sync_parent(path: &Path) {
    let parent = path.parent().expect("original parent");
    #[cfg(windows)]
    let directory = {
        use std::os::windows::fs::OpenOptionsExt;
        OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000 | 0x0020_0000)
            .open(parent)
            .expect("original directory")
    };
    #[cfg(not(windows))]
    let directory = File::open(parent).expect("original directory");
    directory.sync_all().expect("durable parent");
}

fn durable_bytes(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    fn walk(base: &Path, path: &Path, output: &mut BTreeMap<PathBuf, Vec<u8>>) {
        for entry in std::fs::read_dir(path).expect("original owner directory") {
            let entry = entry.expect("owner entry");
            let path = entry.path();
            let kind = entry.file_type().expect("entry type");
            assert!(!kind.is_symlink(), "no substituted owner path");
            if kind.is_dir() {
                walk(base, &path, output);
            } else {
                assert!(kind.is_file());
                let mut file = File::open(&path).expect("original durable file");
                let before = file.metadata().expect("original durable metadata");
                assert!(before.is_file());
                let length = usize::try_from(before.len()).expect("addressable original length");
                let mut bytes = vec![0; length];
                // Read the complete physical length, without a speculative read
                // past EOF on an empty, still exclusively locked writer fence.
                // The fence remains in the map and its real length is checked.
                file.read_exact(&mut bytes).expect("original durable bytes");
                let after = file
                    .metadata()
                    .expect("original durable metadata after read");
                assert_eq!(
                    after.len(),
                    before.len(),
                    "durable length changed during read"
                );
                assert_eq!(
                    after.modified().expect("original modified time after read"),
                    before.modified().expect("original modified time"),
                    "durable bytes changed during read"
                );
                output.insert(
                    path.strip_prefix(base).expect("owned path").to_owned(),
                    bytes,
                );
            }
        }
    }
    let mut bytes = BTreeMap::new();
    walk(root, root, &mut bytes);
    bytes
}

#[test]
fn empty_writer_fence_remains_in_the_byte_snapshot_and_excludes_another_writer() {
    let root = tempfile::tempdir().expect("independent owner root");
    let fence_path = root.path().join("owner.lock");
    let fence = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&fence_path)
        .expect("original empty fence");
    fence.try_lock().expect("original exclusive writer");
    let snapshots = durable_bytes(root.path());
    assert_eq!(
        snapshots,
        BTreeMap::from([(PathBuf::from("owner.lock"), Vec::new())])
    );
    let contender = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&fence_path)
        .expect("independent contender");
    assert!(matches!(
        contender.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    drop(fence);
    contender
        .try_lock()
        .expect("lock released only after original owner exit");
}

async fn prepare() -> PublishedCase {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let source_bindings = super::super::source_bindings(&fixture, &dataset);
    let inner = &fixture.capture.fixture;
    let configured = artifact_owner_config(&inner.root.path().join("artifacts"), inner.signing.now)
        .expect("original fixture artifact trust");
    // The scenario exercises real fsync and cold recovery. Bind both the
    // manifest and CURRENT to the already signed training evidence instead of
    // introducing an unrelated ten-second lifetime. Every authority retains
    // its original deadline and the actor still samples the real use-time clock.
    let expires_at = source_bindings
        .iter()
        .map(|binding| binding.evidence.expires_at)
        .chain(
            inner
                .signing
                .principals
                .iter()
                .map(|principal| principal.expires_at),
        )
        .chain(std::iter::once(configured.writer_lease.expires_at))
        .chain(
            configured
                .trust
                .writer_signers
                .iter()
                .chain(&configured.trust.head_signers)
                .map(|signer| signer.expires_at),
        )
        .min()
        .expect("original signed credentials provide a bounded lifetime");
    assert!(
        !source_bindings.is_empty(),
        "actual signed training relations"
    );
    let Reply::Candidate(candidate) = inner
        .handle
        .call(Request::TrainRetrievalBound {
            policy_id: fixture.capture.source.policy_id().clone(),
            dataset,
            profile: super::super::profile(),
            source_bindings,
        })
        .await
        .expect("actual retrieval candidate training")
    else {
        panic!("candidate reply");
    };
    let request = publication_request_until(&candidate, now(), expires_at);
    let Reply::Publication(publication) = fixture
        .capture
        .fixture
        .handle
        .call(Request::Publish {
            candidate,
            request: Box::new(request.clone()),
        })
        .await
        .expect("one original durable publication before shutdown")
    else {
        panic!("publication");
    };
    let receipt = publication.receipt().clone();
    let history = publication
        .export_retrieval_history()
        .expect("bounded historical export");
    let history_path = fixture
        .capture
        .fixture
        .root
        .path()
        .join("original-publication.history");
    let mut saved = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&history_path)
        .expect("new external historical evidence file");
    saved.write_all(&history).expect("persist history");
    saved.sync_all().expect("durable original history");
    drop(saved);
    sync_parent(&history_path);
    assert_eq!(
        std::fs::read(&history_path).expect("history readback"),
        history
    );
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("registry snapshots")
        .map(|entry| entry.expect("registry entry").path())
        .find(|path| {
            path.file_name()
                .expect("registry name")
                .to_string_lossy()
                .starts_with(&format!("{}-", receipt.registry_head_digest))
        })
        .expect("actual acknowledged registry snapshot");
    let manifest = &request.admission.validated_manifest.manifest;
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    assert_eq!(
        std::fs::read(&payload).expect("original owner payload"),
        request.payload
    );
    let Reply::Loaded(old_model) = fixture
        .capture
        .fixture
        .handle
        .call(Request::Load {
            publication,
            snapshot: File::open(&snapshot).expect("actual snapshot"),
            payload: File::open(&payload).expect("actual payload"),
        })
        .await
        .expect("original model before shutdown")
    else {
        panic!("model");
    };
    PublishedCase {
        fixture,
        task,
        history,
        receipt,
        request,
        snapshot,
        payload,
        old_model,
    }
}

async fn reopen(case: PublishedCase, anchored: bool) -> ReopenedCase {
    let floor = anchored.then(|| case.request.signed_current_head.clone());
    reopen_with_floor(case, floor).await
}

async fn reopen_with_floor(
    case: PublishedCase,
    trusted_floor: Option<SignedCurrentArtifactHeadV1>,
) -> ReopenedCase {
    let PublishedCase {
        fixture,
        task,
        history,
        receipt,
        request: _,
        snapshot,
        payload,
        old_model,
    } = case;
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let original_files = durable_bytes(&root);
    let history_path = fixture
        .capture
        .fixture
        .root
        .path()
        .join("original-publication.history");
    let mut fixture = cold_reopen_with_artifacts(
        fixture,
        task,
        /*attach_retrieval*/ true,
        move |root, configuration_time| {
            reopen_artifact_owner(
                &root.join("artifacts"),
                configuration_time,
                now(),
                trusted_floor,
            )
            .expect("reopen same original sole artifact owner with independent configuration")
        },
    )
    .await;
    assert_eq!(
        durable_bytes(&root),
        original_files,
        "owner reopen does not repair or republish"
    );
    assert_eq!(
        std::fs::read(history_path).expect("cold persisted history"),
        history
    );
    let task = fixture.capture.fixture.start();
    ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        snapshot,
        payload,
        old_model,
    }
}

fn request(fixture: &RetrievalCapture, bytes: &[u8]) -> Request {
    Request::RestoreRetrievalPublication {
        policy_id: fixture.capture.source.policy_id().clone(),
        history: Box::new(
            SharedRetrievalPublicationHistoryV1::decode(bytes)
                .expect("bounded untrusted historical claims"),
        ),
    }
}
async fn restore(
    fixture: &RetrievalCapture,
    history: &[u8],
) -> Box<PublishedSharedTerminalCandidateV1> {
    let Reply::Publication(publication) = fixture
        .capture
        .fixture
        .handle
        .call(request(fixture, history))
        .await
        .expect("read original ACK and fresh owner admission")
    else {
        panic!("publication");
    };
    publication
}
fn require_original_ack(error: &Error, receipt: &ArtifactPublicationReceiptV1) {
    let Some(Recovery::PublicationAcknowledged(actual)) = error.recovery() else {
        panic!("original durable ACK must survive later current-source rejection");
    };
    assert_eq!(&actual, receipt);
}
fn replace_metadata(bytes: &[u8], change: impl FnOnce(&mut serde_json::Value)) -> Vec<u8> {
    let metadata = u64::from_be_bytes(bytes[8..16].try_into().expect("length")) as usize;
    let payload_end = bytes.len() - 32;
    let mut value: serde_json::Value =
        serde_json::from_slice(&bytes[32..32 + metadata]).expect("original metadata");
    change(&mut value);
    let metadata_bytes = serde_json::to_vec(&value).expect("changed untrusted metadata");
    let mut changed = bytes[..32].to_vec();
    changed[8..16].copy_from_slice(&(metadata_bytes.len() as u64).to_be_bytes());
    changed.extend_from_slice(&metadata_bytes);
    changed.extend_from_slice(&bytes[32 + metadata..payload_end]);
    let checksum = Digest32::of_bytes(&changed);
    changed.extend_from_slice(checksum.as_array());
    changed
}

#[tokio::test]
async fn cold_publication_fixture_preserves_the_exact_original_current_head_expiry() {
    use codex_hepta_learning_artifacts::ArtifactOwnerCurrentReaderV1;
    use codex_hepta_learning_artifacts::ArtifactOwnerHostError;

    let case = prepare().await;
    let root = case.fixture.capture.fixture.root.path().join("artifacts");
    let before = (case.fixture.bytes(), durable_bytes(&root));
    let configured = artifact_owner_config(&root, case.fixture.capture.fixture.signing.now)
        .expect("original independent fixture trust");
    let deadline = case.request.signed_current_head.witness.expires_at;
    let reader = ArtifactOwnerCurrentReaderV1::open_existing(
        &root,
        configured.trust,
        case.request.signed_current_head.clone(),
        now(),
    )
    .expect("actual existing owner bytes with the independent original floor");
    assert_eq!(
        reader
            .current_registry_view(deadline)
            .expect("original signed head is valid at its exact deadline")
            .receipt()
            .head_digest,
        case.receipt.registry_head_digest
    );
    assert!(matches!(
        reader.current_registry_view(deadline.checked_add(1).expect("bounded fixture deadline")),
        Err(ArtifactOwnerHostError::CurrentHeadExpired)
    ));
    assert_eq!(
        case.request
            .admission
            .validated_manifest
            .manifest
            .expires_at,
        deadline
    );
    assert_eq!((case.fixture.bytes(), durable_bytes(&root)), before);
    case.fixture.capture.fixture.cancellation.cancel();
    case.task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_publication_restores_actual_original_artifacts_and_new_model_without_republishing() {
    let ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        snapshot,
        payload,
        old_model,
    } = reopen(prepare().await, /*anchored*/ true).await;
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let before = fixture.bytes();
    let artifacts = durable_bytes(&root);
    assert!(matches!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::Predict {
                model: old_model,
                sensor: id("native-qualified-state"),
                action: id("read"),
            })
            .await,
        Err(Error::Binding("model runtime owner"))
    ));
    let publication = restore(&fixture, &history).await;
    assert_eq!(publication.receipt(), &receipt);
    assert_eq!(
        publication
            .export_retrieval_history()
            .expect("original history"),
        history
    );
    let Reply::Loaded(model) = fixture
        .capture
        .fixture
        .handle
        .call(Request::Load {
            publication,
            snapshot: File::open(snapshot).expect("same actual snapshot"),
            payload: File::open(payload).expect("same actual payload"),
        })
        .await
        .expect("fresh model from actual original files")
    else {
        panic!("model");
    };
    for (action, expected) in [("read", FixedQ32::ONE), ("abstain", FixedQ32::ZERO)] {
        let Reply::Prediction(value) = fixture
            .capture
            .fixture
            .handle
            .call(Request::Predict {
                model: model.clone(),
                sensor: id("native-qualified-state"),
                action: id(action),
            })
            .await
            .expect("fresh current original owners")
        else {
            panic!("prediction");
        };
        assert_eq!(
            (value.value, value.authority),
            (expected, AuthorityPosture::DENY_ALL)
        );
    }
    assert_eq!(fixture.bytes(), before);
    assert_eq!(durable_bytes(&root), artifacts);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_publication_requires_an_independent_configured_floor_even_for_self_consistent_files()
{
    let ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        ..
    } = reopen(prepare().await, /*anchored*/ false).await;
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let before = (fixture.bytes(), durable_bytes(&root));
    let error = fixture
        .capture
        .fixture
        .handle
        .call(request(&fixture, &history))
        .await
        .err()
        .expect("an unanchored self-consistent store is insufficient");
    require_original_ack(&error, &receipt);
    assert!(error.to_string().contains("CurrentHeadFloorRequired"));
    assert_eq!((fixture.bytes(), durable_bytes(&root)), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_publication_refuses_a_missing_or_substituted_original_ack_without_writing() {
    let ReopenedCase {
        fixture,
        task,
        history,
        ..
    } = reopen(prepare().await, /*anchored*/ true).await;
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let before = (fixture.bytes(), durable_bytes(&root));
    let changed = replace_metadata(&history, |v| {
        v["request"]["operation_id"] = "never-acknowledged-operation".into();
    });
    let error = fixture
        .capture
        .fixture
        .handle
        .call(request(&fixture, &changed))
        .await
        .err()
        .expect("no reconstructed or new ACK");
    assert!(error.recovery().is_none());
    assert_eq!((fixture.bytes(), durable_bytes(&root)), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_historical_ack_does_not_replace_corrupt_or_missing_actual_payload() {
    let ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        snapshot,
        payload,
        ..
    } = reopen(prepare().await, /*anchored*/ true).await;
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let mut bytes = std::fs::read(&payload).expect("real original payload");
    bytes[0] ^= 1;
    let mut corrupt = OpenOptions::new()
        .write(true)
        .truncate(true)
        .open(&payload)
        .expect("fixture corruption");
    corrupt.write_all(&bytes).expect("corrupt original payload");
    corrupt.sync_all().expect("durable corruption");
    drop(corrupt);
    sync_parent(&payload);
    let before = (fixture.bytes(), durable_bytes(&root));
    let publication = restore(&fixture, &history).await;
    assert_eq!(
        publication.receipt(),
        &receipt,
        "ACK remains a historical fact"
    );
    assert!(
        fixture
            .capture
            .fixture
            .handle
            .call(Request::Load {
                publication,
                snapshot: File::open(&snapshot).expect("original snapshot"),
                payload: File::open(&payload).expect("actual corrupted file"),
            })
            .await
            .is_err()
    );
    assert_eq!((fixture.bytes(), durable_bytes(&root)), before);
    std::fs::remove_file(&payload).expect("remove actual payload in this negative fixture");
    sync_parent(&payload);
    let missing = (fixture.bytes(), durable_bytes(&root));
    let publication = restore(&fixture, &history).await;
    assert_eq!(publication.receipt(), &receipt);
    // The original Load requires an opened physical file. Historical payload
    // bytes do not supply that capability or recreate the missing file.
    assert!(File::open(&payload).is_err());
    assert_eq!((fixture.bytes(), durable_bytes(&root)), missing);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_publication_refuses_current_memory_withdrawal_and_retains_the_real_ack() {
    let ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        ..
    } = reopen(prepare().await, /*anchored*/ true).await;
    fixture
        .capture
        .fixture
        .source
        .revoke_shared_experience(&fixture.capture.access, &fixture.capture.source)
        .await
        .expect("actual current source revocation");
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let before = (fixture.bytes(), durable_bytes(&root));
    let error = fixture
        .capture
        .fixture
        .handle
        .call(request(&fixture, &history))
        .await
        .err()
        .expect("current Memory remains required");
    require_original_ack(&error, &receipt);
    assert_eq!((fixture.bytes(), durable_bytes(&root)), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_publication_reopens_revoked_source_memory_and_retains_the_real_ack() {
    let case = prepare().await;
    let source_path = case.fixture.capture.fixture.source.path().to_path_buf();
    let old_source = std::sync::Arc::downgrade(&case.fixture.capture.fixture.source);
    case.fixture
        .capture
        .fixture
        .source
        .revoke_shared_experience(&case.fixture.capture.access, &case.fixture.capture.source)
        .await
        .expect("persist source withdrawal before closing the original pool");
    let ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        ..
    } = reopen(case, /*anchored*/ true).await;
    assert!(
        old_source.upgrade().is_none(),
        "the historical source Arc was released before fresh admission"
    );
    assert_eq!(fixture.capture.fixture.source.path(), source_path.as_path());
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let before = (fixture.bytes(), durable_bytes(&root));
    let error = fixture
        .capture
        .fixture
        .handle
        .call(request(&fixture, &history))
        .await
        .err()
        .expect("the reopened original source still enforces its persisted withdrawal");
    require_original_ack(&error, &receipt);
    assert_eq!((fixture.bytes(), durable_bytes(&root)), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_publication_refuses_current_learning_trust_revocation_and_retains_the_real_ack() {
    let ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        ..
    } = reopen(prepare().await, /*anchored*/ true).await;
    fixture
        .capture
        .fixture
        .learning
        .with_writer(|writer| {
            fixture
                .capture
                .fixture
                .signing
                .revoke_observer(writer, now())
        })
        .expect("original owner lock")
        .expect("actual signed current trust successor");
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let before = (fixture.bytes(), durable_bytes(&root));
    let error = fixture
        .capture
        .fixture
        .handle
        .call(request(&fixture, &history))
        .await
        .err()
        .expect("current original Observer trust remains required");
    require_original_ack(&error, &receipt);
    assert_eq!((fixture.bytes(), durable_bytes(&root)), before);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_publication_refuses_poisoned_original_retrieval_owner_without_repair() {
    let ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        ..
    } = reopen(prepare().await, /*anchored*/ true).await;
    fixture.fail_retrieval_witness_with_real_append();
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let after_fault = (fixture.bytes(), durable_bytes(&root));
    let error = fixture
        .capture
        .fixture
        .handle
        .call(request(&fixture, &history))
        .await
        .err()
        .expect("unacknowledged original retrieval writer is not current");
    require_original_ack(&error, &receipt);
    assert_eq!((fixture.bytes(), durable_bytes(&root)), after_fault);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_publication_checks_original_signed_material_after_a_valid_history_checksum() {
    let ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        ..
    } = reopen(prepare().await, /*anchored*/ true).await;
    let root = fixture.capture.fixture.root.path().join("artifacts");
    let before = (fixture.bytes(), durable_bytes(&root));
    for field in ["head-signature", "admission-digest", "Generator-signature"] {
        let changed = replace_metadata(&history, |v| match field {
            "head-signature" => {
                let signature = &mut v["request"]["signed_current_head"]["signature"];
                signature[0] = (signature[0].as_u64().expect("signature byte") ^ 1).into();
            }
            "admission-digest" => {
                v["request"]["admission"]["admission_digest"] =
                    Digest32::of_bytes(b"foreign admission").to_string().into();
            }
            "Generator-signature" => {
                let signature = &mut v["source_bindings"][0]["evidence"]["signature"];
                signature[0] = (signature[0].as_u64().expect("signature byte") ^ 1).into();
            }
            _ => unreachable!("fixed negative cases"),
        });
        let error = fixture
            .capture
            .fixture
            .handle
            .call(request(&fixture, &changed))
            .await
            .err()
            .expect("checksum cannot authenticate historical material");
        if field == "Generator-signature" {
            require_original_ack(&error, &receipt);
        }
        assert_eq!((fixture.bytes(), durable_bytes(&root)), before);
    }
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn corrupt_or_oversize_publication_history_cannot_inject_a_floor_or_current_authority() {
    let case = prepare().await;
    let root = case.fixture.capture.fixture.root.path().join("artifacts");
    let before = (case.fixture.bytes(), durable_bytes(&root));
    let mut corrupt = case.history.clone();
    corrupt[40] ^= 1;
    assert!(SharedRetrievalPublicationHistoryV1::decode(&corrupt).is_err());
    let mut trailing = case.history.clone();
    trailing.push(0);
    assert!(SharedRetrievalPublicationHistoryV1::decode(&trailing).is_err());
    assert!(
        SharedRetrievalPublicationHistoryV1::decode(&case.history[..case.history.len() - 1])
            .is_err()
    );
    assert!(SharedRetrievalPublicationHistoryV1::decode(&vec![0; 16 * 1024 * 1024 + 1]).is_err());
    for field in [
        "required_current_head",
        "authority",
        "current_registry_view",
        "model_slot",
    ] {
        let changed = replace_metadata(&case.history, |v| {
            v[field] = serde_json::json!({"trusted": true});
        });
        assert!(SharedRetrievalPublicationHistoryV1::decode(&changed).is_err());
    }
    let changed = replace_metadata(&case.history, |v| {
        v["request"]["admission"]["authority"] = serde_json::json!({"execution": true});
    });
    assert!(SharedRetrievalPublicationHistoryV1::decode(&changed).is_err());
    assert_eq!((case.fixture.bytes(), durable_bytes(&root)), before);
    case.fixture.capture.fixture.cancellation.cancel();
    case.task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn cold_publication_keeps_original_ack_under_a_later_legitimate_current_head() {
    use super::super::profile;
    use super::super::source_bindings;
    use crate::SharedRetrievalDatasetHistoryV1;
    use codex_hepta_learning_artifacts as artifacts;
    use codex_hepta_types::Generation;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use pretty_assertions::assert_ne;

    let mut case = prepare().await;
    // Re-admit the original dataset to the live owners. The first historical
    // publication is left byte-for-byte unchanged; this is a distinct second
    // artifact, published once before shutdown, not a retry during recovery.
    let metadata_length =
        u64::from_be_bytes(case.history[8..16].try_into().expect("metadata length")) as usize;
    let dataset_length =
        u64::from_be_bytes(case.history[16..24].try_into().expect("dataset length")) as usize;
    let dataset_start = 32 + metadata_length;
    let Reply::RetrievalDataset(dataset) = case
        .fixture
        .capture
        .fixture
        .handle
        .call(Request::RestoreRetrieval {
            policy_id: case.fixture.capture.source.policy_id().clone(),
            history: Box::new(
                SharedRetrievalDatasetHistoryV1::decode(
                    &case.history[dataset_start..dataset_start + dataset_length],
                )
                .expect("original bounded dataset claims"),
            ),
        })
        .await
        .expect("same current original owners")
    else {
        panic!("dataset");
    };
    let bindings = source_bindings(&case.fixture, &dataset);
    let mut next_profile = profile();
    next_profile.artifact_id = id("later-independent-terminal-artifact");
    let Reply::Candidate(next_candidate) = case
        .fixture
        .capture
        .fixture
        .handle
        .call(Request::TrainRetrievalBound {
            policy_id: case.fixture.capture.source.policy_id().clone(),
            dataset,
            profile: next_profile,
            source_bindings: bindings,
        })
        .await
        .expect("second independent pure training")
    else {
        panic!("candidate");
    };
    let root = case.fixture.capture.fixture.root.path().join("artifacts");
    let configured = artifact_owner_config(&root, case.fixture.capture.fixture.signing.now)
        .expect("original independent fixture trust");
    let reader = artifacts::ArtifactOwnerCurrentReaderV1::open_existing(
        &root,
        configured.trust,
        case.request.signed_current_head.clone(),
        now(),
    )
    .expect("existing authenticated read-only owner path");
    let current = reader
        .current_registry_view(now())
        .expect("actual original CURRENT");
    let registry = current.registry().clone();
    let predecessor = current.receipt().head_digest;
    assert_eq!(predecessor, case.receipt.registry_head_digest);
    let at = now();
    let mut next_request = publication_request_until(
        &next_candidate,
        at,
        case.request.signed_current_head.witness.expires_at,
    );
    next_request.operation_id = id("later-independent-terminal-publication");
    next_request.expected_registry_predecessor_head = predecessor;
    let withdrawals =
        artifacts::DatasetWithdrawalRegistry::new_scoped(artifacts::DatasetWithdrawalScopeV1 {
            authority_domain_id: id("native-dataset-authority"),
            registry_id: id("native-withdrawals"),
            scope_id: id("native-scope"),
        });
    let preview = artifacts::ArtifactPublicationTransactionV1::begin(
        next_request.operation_id.clone(),
        next_request.admission.clone(),
        &withdrawals,
        &registry,
        predecessor,
        at,
    )
    .expect("preview against the actual existing registry prefix");
    let value = &next_request.admission.validated_manifest.manifest;
    let mut staged = registry;
    staged
        .append(artifacts::ArtifactEvent::Register {
            event_id: id(&format!(
                "artifact-publication:{}",
                preview.intent().intent_digest
            )),
            manifest: artifacts::ArtifactManifest {
                artifact_id: value.artifact_id.clone(),
                kind: value.kind,
                generation: value.generation,
                predecessor_id: None,
                content_digest: value.bytes_digest,
                objective_digest: value.objective_class_digest,
                support_digest: next_request.admission.validated_manifest.manifest_digest,
                producer_id: value.producer_id.clone(),
                compatibility_digest: value.compatibility_digest,
                encoded_size_bytes: value.encoded_size_bytes,
            },
        })
        .expect("same original registry transition");
    next_request.signed_current_head.witness.generation =
        Generation::new(case.request.signed_current_head.witness.generation.get() + 1)
            .expect("next independently signed CURRENT generation");
    next_request.signed_current_head.witness.head_digest = staged.snapshot().head_digest;
    next_request
        .signed_current_head
        .witness
        .predecessor_head_digest = predecessor;
    let key = SigningKey::from_bytes(&[9; 32]);
    next_request.signed_current_head.signature = key
        .sign(&next_request.signed_current_head.signing_bytes())
        .to_bytes();
    // This independently retained signed floor is host configuration. It is
    // neither added to the old history nor selected by that history's decoder.
    let independent_floor = next_request.signed_current_head.clone();
    let Reply::Publication(later) = case
        .fixture
        .capture
        .fixture
        .handle
        .call(Request::Publish {
            candidate: next_candidate,
            request: Box::new(next_request),
        })
        .await
        .expect("one real later publication before shutdown")
    else {
        panic!("later publication");
    };
    let latest = later.receipt().registry_head_digest;
    assert_ne!(latest, case.receipt.registry_head_digest);
    case.snapshot = std::fs::read_dir(root.join("registries"))
        .expect("current snapshot directory")
        .map(|entry| entry.expect("snapshot entry").path())
        .find(|path| {
            path.file_name()
                .expect("snapshot name")
                .to_string_lossy()
                .starts_with(&format!("{latest}-"))
        })
        .expect("actual newest snapshot, retaining the original publication as a prefix");
    drop((later, current, reader));
    let ReopenedCase {
        fixture,
        task,
        history,
        receipt,
        snapshot,
        payload,
        ..
    } = reopen_with_floor(case, Some(independent_floor)).await;
    let before = fixture.bytes();
    let original_artifacts = durable_bytes(&root);
    let publication = restore(&fixture, &history).await;
    assert_eq!(publication.receipt(), &receipt);
    assert_eq!(
        publication
            .export_retrieval_history()
            .expect("original history"),
        history
    );
    let Reply::Loaded(model) = fixture
        .capture
        .fixture
        .handle
        .call(Request::Load {
            publication,
            snapshot: File::open(snapshot).expect("latest physical snapshot"),
            payload: File::open(payload).expect("original physical payload"),
        })
        .await
        .expect("original publication remains loadable under legal later CURRENT")
    else {
        panic!("model");
    };
    let Reply::Prediction(prediction) = fixture
        .capture
        .fixture
        .handle
        .call(Request::Predict {
            model,
            sensor: id("native-qualified-state"),
            action: id("read"),
        })
        .await
        .expect("current read-only prediction")
    else {
        panic!("prediction");
    };
    assert_eq!(
        (prediction.value, prediction.authority),
        (FixedQ32::ONE, AuthorityPosture::DENY_ALL)
    );
    assert_eq!(fixture.bytes(), before);
    assert_eq!(durable_bytes(&root), original_artifacts);
    fixture.capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[path = "shared_terminal_retrieval_history_process_tests.rs"]
mod process;
#[path = "shared_terminal_retrieval_history_publish_tests.rs"]
mod process_publish;
#[path = "shared_terminal_retrieval_history_process_test_support.rs"]
mod process_support;
