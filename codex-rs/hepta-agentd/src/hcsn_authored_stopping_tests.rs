//! Actual authored Parameters successor and exact retained Generator intent.
//! The keys in these fixtures are test authorities, never production signers.
use super::Fixture;
use super::WitnessMode;
use super::digest;
use super::id;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

#[path = "hcsn_authored_stopping_test_support.rs"]
pub(super) mod support;

#[tokio::test]
async fn authored_real_parameters_publication_requires_original_ack_and_preserves_ledger() {
    let mut f = Fixture::for_objective(WitnessMode::Writable, support::objective()).await;
    let mut baseline = support::baseline(&mut f);
    let intent = support::intent(&f, &baseline);
    let original = support::append(&f, &intent);
    let before = support::learning_files(&f.root.path().join("learning"), &f.learning);
    f.state.mark_app_server_ready().expect("ready");
    let task = f.start();
    let Reply::AuthoredStoppingPublication(receipt) = f
        .handle
        .call(Request::PublishAuthoredStopping {
            request: Box::new(support::request(&intent, &baseline)),
        })
        .await
        .expect("actual publication")
    else {
        panic!("publication");
    };
    assert_eq!(
        receipt.original_decision.append,
        codex_hepta_learning_ledger::AppendReceipt {
            disposition: codex_hepta_learning_ledger::AppendDisposition::IdempotentReplay,
            ..original
        }
    );
    assert_eq!(receipt.candidate_generation.get(), 2);
    assert_eq!(
        receipt.candidate_digest,
        Digest32::of_bytes(super::comparison::support::CANDIDATE)
    );
    assert_eq!(
        receipt.baseline_digest,
        Digest32::of_bytes(super::comparison::support::BASELINE)
    );
    assert_eq!(
        receipt.publication.admission_digest,
        intent.publication.admission.admission_digest
    );
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    baseline.snapshot = support::snapshot(f.root.path(), receipt.publication.registry_head_digest);
    let payload = f.root.path().join("artifacts/payloads").join(format!(
        "{}-{}.bin",
        receipt.candidate_artifact, receipt.candidate_digest,
    ));
    let Reply::Loaded(model) = f
        .handle
        .call(Request::LoadLattice {
            manifest: Box::new(
                intent
                    .publication
                    .admission
                    .validated_manifest
                    .manifest
                    .clone(),
            ),
            snapshot: std::fs::File::open(&baseline.snapshot).expect("current snapshot"),
            payload: std::fs::File::open(payload).expect("published actual candidate"),
        })
        .await
        .expect("read-only current use")
    else {
        panic!("load");
    };
    let Reply::LatticePrediction(prediction) = f
        .handle
        .call(Request::PredictLattice {
            model,
            belief_state: 3,
        })
        .await
        .expect("actual parameter execution")
    else {
        panic!("prediction");
    };
    assert_eq!(prediction.prediction.value, [1965, 2240]);
    assert_eq!(prediction.prediction.head_digest, receipt.candidate_digest);
    assert_eq!(
        before,
        support::learning_files(&f.root.path().join("learning"), &f.learning)
    );
    f.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn authored_bad_current_missing_ack_and_wrong_ledger_leave_no_publication() {
    for case in [
        "missing-ack",
        "wrong-ledger",
        "invalid-current",
        "changed-after-ack",
    ] {
        let mut f = Fixture::for_objective(WitnessMode::Writable, support::objective()).await;
        let baseline = support::baseline(&mut f);
        let mut intent = support::intent(&f, &baseline);
        match case {
            "wrong-ledger" => intent.expected_ledger_binding = digest("another-ledger"),
            "invalid-current" => intent.publication.signed_current_head.signature[0] ^= 1,
            _ => {}
        }
        support::sign(&f, &mut intent);
        if case != "missing-ack" {
            support::append(&f, &intent);
        }
        if case == "changed-after-ack" {
            intent.publication.operation_id = id("another-operation");
        }
        let artifacts = support::files(&f.root.path().join("artifacts"));
        let learning = support::learning_files(&f.root.path().join("learning"), &f.learning);
        f.state.mark_app_server_ready().expect("ready");
        let task = f.start();
        assert!(
            f.handle
                .call(Request::PublishAuthoredStopping {
                    request: Box::new(support::request(&intent, &baseline)),
                })
                .await
                .is_err(),
            "{case}"
        );
        assert_eq!(
            artifacts,
            support::files(&f.root.path().join("artifacts")),
            "{case}"
        );
        assert_eq!(
            learning,
            support::learning_files(&f.root.path().join("learning"), &f.learning),
            "{case}"
        );
        f.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn authored_dropped_reply_and_expired_generator_reconcile_only_exact_history() {
    let mut f = Fixture::for_objective(WitnessMode::Writable, support::objective()).await;
    let mut baseline = support::baseline(&mut f);
    let mut intent = support::intent(&f, &baseline);
    let expires = crate::authbus_ingress::now_ms().expect("clock") + 2_000;
    support::sign_until(&f, &mut intent, expires);
    support::append(&f, &intent);
    let (sender, receiver) = tokio::sync::oneshot::channel();
    f.handle
        .sender
        .try_send(super::super::protocol::Command {
            request: Request::PublishAuthoredStopping {
                request: Box::new(support::request(&intent, &baseline)),
            },
            response: sender,
        })
        .map_err(|_| ())
        .expect("single admitted original command");
    drop(receiver);
    f.state.mark_app_server_ready().expect("ready");
    let task = f.start();
    tokio::task::yield_now().await;
    let Reply::HistoricalAuthoredStoppingPublication(Some(receipt)) = f
        .handle
        .call(Request::HistoricalAuthoredStopping {
            intent: Box::new(intent.clone()),
        })
        .await
        .expect("lost reply exact ACK")
    else {
        panic!("history");
    };
    baseline.snapshot = support::snapshot(f.root.path(), receipt.publication.registry_head_digest);
    let wait = expires.saturating_sub(crate::authbus_ingress::now_ms().expect("clock")) + 25;
    tokio::time::sleep(std::time::Duration::from_millis(wait)).await;
    let artifacts = support::files(&f.root.path().join("artifacts"));
    let learning = support::learning_files(&f.root.path().join("learning"), &f.learning);
    let Reply::HistoricalAuthoredStoppingPublication(Some(after)) = f
        .handle
        .call(Request::HistoricalAuthoredStopping {
            intent: Box::new(intent.clone()),
        })
        .await
        .expect("historical expiry is not renewed authority")
    else {
        panic!("history");
    };
    assert_eq!(receipt, after);
    assert!(
        f.handle
            .call(Request::PublishAuthoredStopping {
                request: Box::new(support::request(&intent, &baseline)),
            })
            .await
            .is_err(),
        "expired Generator cannot submit a current operation"
    );
    let mut changed = intent.clone();
    changed.original_decision.predecessor = digest("other-intent");
    assert!(
        f.handle
            .call(Request::HistoricalAuthoredStopping {
                intent: Box::new(changed)
            })
            .await
            .is_err()
    );
    assert_eq!(artifacts, support::files(&f.root.path().join("artifacts")));
    assert_eq!(
        learning,
        support::learning_files(&f.root.path().join("learning"), &f.learning)
    );
    f.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn authored_wire_preserves_original_signatures_and_bounds_before_owner_queue() {
    let mut f = Fixture::for_objective(WitnessMode::Writable, support::objective()).await;
    let baseline = support::baseline(&mut f);
    let intent = support::intent(&f, &baseline);
    let bytes =
        crate::encode_hcsn_authored_stopping_intent_v1(&intent).expect("complete original wire");
    let decoded =
        crate::decode_hcsn_authored_stopping_intent_v1(&bytes, intent.publication.payload.clone())
            .expect("roundtrip");
    assert_eq!(
        decoded.original_decision.decision,
        intent.original_decision.decision
    );
    assert_eq!(
        decoded.original_decision.evidence,
        intent.original_decision.evidence
    );
    assert_eq!(
        decoded.original_decision.predecessor,
        intent.original_decision.predecessor
    );
    assert_eq!(
        decoded.publication.signed_current_head,
        intent.publication.signed_current_head
    );
    assert_eq!(decoded.publication.admission, intent.publication.admission);
    assert_eq!(
        crate::hcsn_authored_stopping_intent_digest_v1(&decoded).expect("digest"),
        crate::hcsn_authored_stopping_intent_digest_v1(&intent).expect("digest")
    );
    let mut changed: serde_json::Value = serde_json::from_slice(&bytes).expect("JSON");
    changed["admission_digest"] = serde_json::json!(digest("substitute").to_string());
    assert!(
        crate::decode_hcsn_authored_stopping_intent_v1(
            &serde_json::to_vec(&changed).expect("JSON"),
            intent.publication.payload.clone()
        )
        .is_err()
    );
    let mut oversized = intent;
    oversized.publication.payload.resize(16_385, 0);
    assert!(matches!(
        f.handle
            .call(Request::HistoricalAuthoredStopping {
                intent: Box::new(oversized)
            })
            .await,
        Err(Error::Binding("authored stopping intent bounds"))
    ));
}

#[tokio::test]
async fn authored_current_use_rejects_unacknowledged_suffix_while_original_history_remains_read_only()
 {
    use super::super::authored::OriginUse;
    use super::super::authored::original_ack;
    use codex_hepta_learning_ledger::HistoricalAppendStateV1;
    use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
    use codex_hepta_learning_ledger::LedgerAnchor;
    use codex_hepta_learning_ledger::decision_signing_payload_v2;

    let (root, identity, intent, retained_witness, descriptor) = {
        let mut f = Fixture::for_objective(WitnessMode::Writable, support::objective()).await;
        let baseline = support::baseline(&mut f);
        let intent = support::intent(&f, &baseline);
        let acknowledged = support::append(&f, &intent);
        let retained = f
            .learning
            .with_writer(codex_hepta_learning_ledger::LedgerWriter::durable_bytes_for_qualification)
            .expect("same original learning writer")
            .expect("complete acknowledged prefix")
            .1;
        let descriptor = crate::shared_terminal_process_ledger::tests::descriptor(
            &f,
            LedgerAnchor {
                sequence: acknowledged.sequence.get(),
                chain_digest: acknowledged.chain_digest,
            },
        );
        let mut tail = crate::intuition_policy::shared_terminal_runtime_tests::support::decision(
            "authored-unacknowledged-tail",
        );
        tail.objective_digest = support::objective();
        let evidence = f.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_signing_payload_v2(&tail).expect("tail payload"),
        );
        f.learning
            .with_writer(|ledger| {
                ledger.append_decision(
                    acknowledged.chain_digest,
                    tail,
                    &evidence,
                    crate::authbus_ingress::now_ms().expect("native clock"),
                )
            })
            .expect("same writer")
            .expect("actual tail");
        (f.root, f.identity, intent, retained, descriptor)
    };
    // Model a crash after a real ledger append but before its witness ACK.
    // Every owner above is dropped before this fixture-only prefix restoration.
    std::fs::write(root.path().join("learning/witness"), retained_witness)
        .expect("original witnessed prefix");
    let bytes = serde_json::to_vec(&descriptor).expect("descriptor");
    let path = root
        .path()
        .canonicalize()
        .expect("canonical fixture")
        .join("pending-owner.json");
    std::fs::write(&path, &bytes).expect("descriptor");
    let before = support::files(&root.path().join("learning"));
    let (learning, _) =
        crate::load_shared_terminal_learning_owner_v1(&path, Digest32::of_bytes(&bytes), &identity)
            .expect("actual recovered owner with one unacknowledged record");
    learning
        .with_writer(|ledger| {
            let now = crate::authbus_ingress::now_ms().expect("native clock");
            assert!(matches!(
                original_ack(&intent, ledger, OriginUse::Current, now),
                Err(Error::Binding(
                    "authored publication requires the acknowledged ledger frontier"
                ))
            ));
            let (_, original) = original_ack(&intent, ledger, OriginUse::Historical, now)
                .expect("individual historical ACK retains its meaning");
            assert_eq!(original.state, HistoricalAppendStateV1::WitnessAcknowledged);
            assert_eq!(ledger.snapshot().expect("snapshot").records().len(), 2);
            assert_eq!(
                ledger.witness_frontier().expect("witness").anchor.sequence,
                1
            );
        })
        .expect("same recovered writer");
    assert_eq!(
        before,
        support::learning_files(&root.path().join("learning"), &learning)
    );
}
