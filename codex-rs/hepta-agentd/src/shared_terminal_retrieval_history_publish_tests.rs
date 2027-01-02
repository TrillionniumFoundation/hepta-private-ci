//! Original Publish with real durable staging, retry and deadline failures.

use std::collections::BTreeMap;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;

use pretty_assertions::assert_eq;

use crate::SharedRetrievalPublicationHistoryV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::training::publication_request_until;

use super::RetrievalCapture;
use super::append_targets;
use super::artifact_owner_config;
use super::durable_bytes;
use super::freeze;
use super::id;
use super::now;
use super::process_support::HostPins;
use super::process_support::write_new;
use super::require_original_ack;

fn artifact_facts(root: &Path) -> BTreeMap<std::path::PathBuf, Vec<u8>> {
    durable_bytes(root)
        .into_iter()
        .filter(|(path, _)| !path.starts_with("publication-history"))
        .collect()
}

fn historical_bytes(root: &Path, operation: &str) -> Vec<u8> {
    let values = durable_bytes(root)
        .into_iter()
        .filter(|(path, _)| path.file_name().is_some_and(|name| name == "material.hrt"))
        .map(|(_, bytes)| bytes)
        .filter(|bytes| {
            SharedRetrievalPublicationHistoryV1::decode(bytes)
                .expect("bounded history")
                .operation_id()
                .as_str()
                == operation
        })
        .collect::<Vec<_>>();
    assert_eq!(values.len(), 1, "one immutable original operation material");
    values.into_iter().next().expect("one history")
}

pub(super) async fn publish(host: &Path, deadline: bool) {
    let mut fixture = RetrievalCapture::new(/*exposed*/ true).await;
    let root = fixture
        .capture
        .fixture
        .root
        .path()
        .canonicalize()
        .expect("original root");
    let history_root = root.join("artifacts/publication-history");
    let owner = fixture.capture.fixture.owner.as_mut().expect("not started");
    owner.enable_retrieval_history();
    let delayed_at = if deadline {
        owner.pause_retrieval_history_for_test(Duration::from_secs(2))
    } else {
        Arc::new(AtomicU64::new(0))
    };
    let task = fixture.capture.fixture.start();
    let relations = append_targets(&fixture).await;
    let dataset = freeze(&fixture, relations).await;
    let bindings = super::super::super::source_bindings(&fixture, &dataset);
    let configured =
        artifact_owner_config(&root.join("artifacts"), fixture.capture.fixture.signing.now)
            .expect("original artifact configuration");
    let expires_at = bindings
        .iter()
        .map(|binding| binding.evidence.expires_at)
        .chain(
            fixture
                .capture
                .fixture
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
        .expect("original bounded credentials");
    let policy_id = fixture.capture.source.policy_id().clone();
    let Reply::Candidate(candidate) = fixture
        .capture
        .fixture
        .handle
        .call(Request::TrainRetrievalBound {
            policy_id: policy_id.clone(),
            dataset,
            profile: super::super::super::profile(),
            source_bindings: bindings,
        })
        .await
        .expect("same actual training owners")
    else {
        panic!("candidate");
    };
    let request_at = now();
    if deadline {
        assert!(
            expires_at > request_at + 5_000,
            "all original non-artifact credentials remain live"
        );
    }
    let expires_at = if deadline {
        request_at + 1_000
    } else {
        expires_at
    };
    let request = publication_request_until(&candidate, request_at, expires_at);
    if deadline {
        let before = (fixture.bytes(), artifact_facts(&root.join("artifacts")));
        let error = fixture
            .capture
            .fixture
            .handle
            .call(Request::Publish {
                candidate,
                request: Box::new(request.clone()),
            })
            .await
            .err()
            .expect("fresh clock must reject the expired original signed head");
        let delayed_at = delayed_at.load(Ordering::SeqCst);
        assert!(
            (request.now..expires_at).contains(&delayed_at),
            "real material was synchronized before expiry"
        );
        assert!(
            now() > expires_at,
            "controlled persistence returned after expiry"
        );
        assert!(matches!(error,
            crate::SharedTerminalRuntimeErrorV1::Cell(crate::SharedTerminalCellError::Publication(
                crate::SharedTerminalPublicationErrorV1::Owner(
                    codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError::RequestMismatch
                )
            ))
        ), "the original artifact admission rejects the now-expired witness");
        let encoded = historical_bytes(&history_root, request.operation_id.as_str());
        let historical = SharedRetrievalPublicationHistoryV1::decode(&encoded)
            .expect("complete pending history");
        assert!(historical.prepared_at() < expires_at);
        let error = fixture
            .capture
            .fixture
            .handle
            .call(Request::RestoreStoredRetrievalPublication {
                policy_id,
                operation_id: request.operation_id,
            })
            .await
            .err()
            .expect("unacknowledged history cannot restore");
        assert!(error.recovery().is_none());
        assert_eq!(
            (fixture.bytes(), artifact_facts(&root.join("artifacts"))),
            before
        );
        let _closed = close_fixture(fixture, task).await;
        return;
    }

    // The original signature checks also guard the owner's historical-material
    // port. An invalid first request creates neither a reservation nor an ACK.
    let mut invalid = request.clone();
    invalid.operation_id = id("invalid-unacknowledged");
    invalid.signed_current_head.signature[0] ^= 1;
    let before_invalid = (fixture.bytes(), durable_bytes(&root.join("artifacts")));
    let error = fixture
        .capture
        .fixture
        .handle
        .call(Request::Publish {
            candidate: candidate.clone(),
            request: Box::new(invalid),
        })
        .await
        .err()
        .expect("original artifact signature refusal");
    assert!(error.recovery().is_none());
    assert!(!history_root.exists());
    assert_eq!(
        (fixture.bytes(), durable_bytes(&root.join("artifacts"))),
        before_invalid
    );

    let before = now();
    let Reply::Publication(publication) = fixture
        .capture
        .fixture
        .handle
        .call(Request::Publish {
            candidate: candidate.clone(),
            request: Box::new(request.clone()),
        })
        .await
        .expect("original owner publishes exactly once")
    else {
        panic!("publication");
    };
    let after = now();
    let receipt = publication.receipt().clone();
    let encoded = historical_bytes(&history_root, request.operation_id.as_str());
    assert_eq!(
        encoded,
        publication
            .export_retrieval_history()
            .expect("original codec")
    );
    let decoded = SharedRetrievalPublicationHistoryV1::decode(&encoded).expect("same HRTART01");
    assert!(
        (before..=after).contains(&decoded.prepared_at()),
        "actor's actual preparation clock"
    );
    assert!(decoded.prepared_at() <= receipt.acknowledged_at && receipt.acknowledged_at <= after);
    let durable = (
        fixture.bytes(),
        durable_bytes(&root.join("artifacts")),
        durable_bytes(&history_root),
    );

    tokio::time::sleep(Duration::from_millis(2)).await;
    let Reply::Publication(retry) = fixture
        .capture
        .fixture
        .handle
        .call(Request::Publish {
            candidate: candidate.clone(),
            request: Box::new(request.clone()),
        })
        .await
        .expect("idempotent original operation with fresh use-time clock")
    else {
        panic!("retry");
    };
    assert_eq!(retry.receipt(), &receipt);
    assert_eq!(
        retry
            .export_retrieval_history()
            .expect("same first history"),
        encoded
    );
    assert_eq!(
        (
            fixture.bytes(),
            durable_bytes(&root.join("artifacts")),
            durable_bytes(&history_root)
        ),
        durable
    );

    let mut changed_payload = request.clone();
    changed_payload.payload[0] ^= 1;
    let conflict = fixture
        .capture
        .fixture
        .handle
        .call(Request::Publish {
            candidate: candidate.clone(),
            request: Box::new(changed_payload),
        })
        .await
        .err()
        .expect("original prepare rejects changed payload before history retention");
    require_original_ack(&conflict, &receipt);
    assert_eq!(
        (
            fixture.bytes(),
            durable_bytes(&root.join("artifacts")),
            durable_bytes(&history_root)
        ),
        durable
    );

    let mut different = request.clone();
    different.signed_current_head.signature[0] ^= 1;
    let conflict = fixture
        .capture
        .fixture
        .handle
        .call(Request::Publish {
            candidate,
            request: Box::new(different),
        })
        .await
        .err()
        .expect("same operation must not overwrite different material");
    require_original_ack(&conflict, &receipt);
    assert_eq!(
        (
            fixture.bytes(),
            durable_bytes(&root.join("artifacts")),
            durable_bytes(&history_root)
        ),
        durable
    );

    let snapshot = std::fs::read_dir(root.join("artifacts/registries"))
        .expect("original snapshots")
        .map(|entry| entry.expect("snapshot").path())
        .find(|path| {
            path.file_name()
                .expect("name")
                .to_string_lossy()
                .starts_with(&format!("{}-", receipt.registry_head_digest))
        })
        .expect("ACK snapshot");
    let manifest = &request.admission.validated_manifest.manifest;
    let payload = root.join("artifacts/payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    assert_eq!(
        std::fs::read(&payload).expect("original payload"),
        request.payload
    );
    let pins = HostPins {
        producer_pid: std::process::id(),
        root,
        retrieval_root: fixture
            .retrieval_root
            .path()
            .canonicalize()
            .expect("retrieval root"),
        source_path: fixture.capture.fixture.source.path().to_path_buf(),
        configured_at: fixture.capture.fixture.signing.now,
        policy_id: policy_id.as_str().to_owned(),
        operation_id: request.operation_id.to_string(),
        snapshot,
        payload,
        floor: (&request.signed_current_head).into(),
        ack: (&receipt).into(),
    };
    write_new(&host.join("host-pins.json"), &pins);
    let (root, retrieval_root) = close_fixture(fixture, task).await;
    let _ = root.keep();
    let _ = retrieval_root.keep();
}

async fn close_fixture(
    fixture: RetrievalCapture,
    task: tokio::task::JoinHandle<Result<(), crate::AgentdError>>,
) -> (tempfile::TempDir, tempfile::TempDir) {
    fixture.capture.fixture.cancellation.cancel();
    task.await
        .expect("join original actor")
        .expect("original actor stopped");
    let RetrievalCapture {
        capture,
        retrieval_root,
        sink,
        ..
    } = fixture;
    let Fixture {
        root,
        config,
        state,
        learning,
        source,
        handle,
        cancellation,
        owner,
        ..
    } = capture.fixture;
    assert!(owner.is_none());
    drop((config, state, learning, sink, handle, cancellation, owner));
    Arc::try_unwrap(source)
        .unwrap_or_else(|_| panic!("all original source handles dropped"))
        .close()
        .await;
    (root, retrieval_root)
}
