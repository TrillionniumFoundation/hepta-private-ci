//! Real publication/reopen paths; labels, credentials and named I/O fault are fixtures.
use codex_hepta_types::{FixedQ32, Generation};
use crate::{CellTerminalHeadProfileV1, cell_terminal_feature_schema_v1, cell_terminal_head_scope_v1};
use super::*;

#[path = "shared_terminal_runtime_test_support.rs"]
mod runtime;
#[path = "cell_decision_source_test_support.rs"]
mod source_support;
#[path = "cell_terminal_head_test_support.rs"]
mod head_support;
#[path = "cell_terminal_head_publication_test_support.rs"]
mod support;
use source_support::{d, definition, id};
use head_support::{Target, batch};
use support::{Prepared, files, paths, post_ack_failing_cell, prepare};

#[tokio::test]
async fn real_publish_then_owner_file_reopen_restores_the_entire_head() {
    let mut p = prepare().await;
    let expected = p.attempt.result().expect("original numeric fit").candidate.clone();
    let mut changed_clock = p.attempt.frozen().clone();
    changed_clock.frozen_at = 0;
    assert_eq!(frozen_binding(&changed_clock).expect("same source").source,
        frozen_binding(p.attempt.frozen()).expect("original source").source);
    changed_clock.bindings[0].evidence.signature[0] ^= 1;
    assert_ne!(frozen_binding(&changed_clock).expect("changed signature fingerprint").source,
        frozen_binding(p.attempt.frozen()).expect("original source").source);
    assert_eq!(p.request.now, 0);
    let publication = p.publish().await.expect("actual host clock and durable ACK");
    assert_eq!(p.owner.acknowledged_publication_receipt(&p.request).expect("historical lookup"), Some(publication.receipt.clone()));
    let Prepared { mut bound, dataset, relations, attempt, request: _, owner, root } = p;
    drop(attempt); drop(owner);
    // Retain declarations/signatures and a head used only as an equality oracle;
    // neither fit nor oracle is passed to the loader. This is not daemon recovery.
    let owner = runtime::reopen_artifact_owner(&root, bound.fixture.signing.now);
    let fresh = bound.freeze(&dataset, &relations).await.expect("source re-read");
    let input = batch(&expected, fresh.row(), expected.generation());
    let expected_output = expected.evaluate(&input).expect("reference evaluation");
    let (snapshot, payload) = files(&root, &owner, &publication.load_spec);
    let mut loaded = bound.host.load_cell_terminal_head_v1(fresh, publication.load_spec, snapshot, payload,
        &mut bound.cell, &definition(), &bound.fixture.learning, &owner).await.expect("head from real files");
    assert_eq!(loaded.head, expected);
    let wrong_generation = batch(&expected, loaded.frozen.row(), Generation::new(1).expect("behavior generation"));
    assert!(matches!(bound.host.evaluate_cell_terminal_head_v1(&mut loaded, &wrong_generation, &mut bound.cell,
        &definition(), &bound.fixture.learning, &owner).await, Err(Error::Evaluation(CellHeadError::GenerationMismatch))));
    assert_eq!(bound.host.evaluate_cell_terminal_head_v1(&mut loaded, &input, &mut bound.cell,
        &definition(), &bound.fixture.learning, &owner).await.expect("current read-only evaluation"), expected_output);
    assert_eq!(bound.control.calls, 1);
}

#[tokio::test]
async fn wrong_payload_source_or_invented_prior_artifact_is_rejected_before_publication() {
    enum Change { Payload, Dataset, PriorArtifact, FitLineage }
    let mut p = prepare().await;
    let before = p.owner.registry().snapshot();
    for change in [Change::Payload, Change::Dataset, Change::PriorArtifact, Change::FitLineage] {
        let mut request = p.request.clone();
        let mut manifest = request.admission.validated_manifest.manifest.clone();
        match change {
            Change::Payload => request.payload[0] ^= 1,
            Change::Dataset => manifest.source_dataset_digests = vec![d("wrong-dataset")],
            Change::PriorArtifact => manifest.predecessor_ids = vec![id("unregistered-prior")],
            Change::FitLineage => manifest.lineage_digests[0] = d("different-numeric-fit"),
        }
        request.admission.validated_manifest = artifacts::validate_artifact_manifest_v2(manifest, request.admission.admitted_at).expect("valid proposed manifest");
        assert!(matches!(p.bound.host.publish_cell_terminal_head_v1(&p.attempt, &mut p.bound.cell, &definition(),
            &p.bound.fixture.learning, &mut p.owner, &request).await, Err(Error::Binding(_))));
    }
    assert_eq!(p.owner.registry().snapshot(), before);
    assert_eq!(p.owner.recovery_required(), None);
    assert_eq!(std::fs::read_dir(p.root.join("transactions")).expect("owner directory").count(), 0);
}

#[tokio::test]
async fn actual_memory_revocation_or_outcome_correction_closes_use_but_keeps_ack() {
    enum Change { Memory, Outcome }
    for change in [Change::Memory, Change::Outcome] {
        let mut p = prepare().await;
        let published = p.publish().await.expect("publish");
        let mut model = p.load(published.load_spec.clone()).await.expect("real load");
        let input = batch(&model.head, model.frozen.row(), model.head.generation());
        match change {
            Change::Memory => { p.bound.fixture.source.revoke_shared_experience(&p.bound.access, &p.bound.source).await.expect("actual Memory withdrawal"); }
            Change::Outcome => {
                let correction = p.bound.outcome("corrected", Target::Terminal(FixedQ32::from_raw(2 << 32)), Some(id("first.outcome")));
                p.bound.append_outcome(correction).expect("actual correction lineage");
            }
        }
        assert!(p.bound.host.evaluate_cell_terminal_head_v1(&mut model, &input, &mut p.bound.cell,
            &definition(), &p.bound.fixture.learning, &p.owner).await.is_err());
        assert!(matches!(p.bound.host.evaluate_cell_terminal_head_v1(&mut model, &input, &mut p.bound.cell,
            &definition(), &p.bound.fixture.learning, &p.owner).await, Err(Error::Closed)));
        let Error::AcknowledgedUnavailable { receipt, .. } = p.publish().await.expect_err("historical ACK remains distinguishable") else { panic!("ACK lost") };
        assert_eq!(*receipt, published.receipt);
        assert_eq!(p.owner.registry().records().len(), 1);
        assert_eq!(p.owner.status(now_ms().expect("clock")).successful_requests, 1);
        assert_eq!(p.bound.control.calls, 1);
    }
}

#[tokio::test]
async fn source_io_failure_after_actual_ack_returns_that_original_receipt() {
    let Prepared { bound, attempt, request, mut owner, root, .. } = prepare().await;
    drop(bound.cell);
    let mut cell = post_ack_failing_cell(bound.fixture.root.path(), &root, &request.operation_id);
    let error = bound.host.publish_cell_terminal_head_v1(&attempt, &mut cell, &definition(), &bound.fixture.learning,
        &mut owner, &request).await.expect_err("named witness I/O fault after real ACK");
    let Error::AcknowledgedUnavailable { receipt, source } = error else { panic!("missing original ACK") };
    assert!(matches!(*source, Error::Terminal(_)));
    assert_eq!(Some(*receipt), owner.acknowledged_publication_receipt(&request).expect("pure original ACK read"));
    assert_eq!(owner.registry().records().len(), 1);
    assert_eq!(owner.recovery_required(), None);
    assert_eq!(bound.control.calls, 1);
}

#[tokio::test]
async fn real_payload_reconciliation_failure_keeps_the_existing_operation_fence() {
    let mut p = prepare().await;
    let manifest = &p.request.admission.validated_manifest.manifest;
    let payload = p.root.join("payloads").join(format!("{}-{}.bin", manifest.artifact_id, manifest.bytes_digest));
    std::fs::write(payload, b"incomplete-existing-owner-payload").expect("explicit disk fault fixture");
    assert!(matches!(p.publish().await, Err(Error::Owner(_))));
    assert_eq!(p.owner.recovery_required(), Some(&p.request.operation_id));
    assert!(p.owner.registry().records().is_empty());
    assert_eq!(p.owner.acknowledged_publication_receipt(&p.request).expect("no ACK yet"), None);
    let mut different = p.request.clone(); different.operation_id = id("different-operation");
    assert!(matches!(p.bound.host.publish_cell_terminal_head_v1(&p.attempt, &mut p.bound.cell, &definition(),
        &p.bound.fixture.learning, &mut p.owner, &different).await,
        Err(Error::Owner(artifacts::LearningArtifactOwnerServiceError::RecoveryRequired(operation))) if operation == p.request.operation_id));
    assert_eq!(p.bound.control.calls, 1);
}

#[tokio::test]
async fn current_registry_io_failure_cannot_reuse_cache_and_corrupt_payload_cannot_reload() {
    let mut p = prepare().await;
    let published = p.publish().await.expect("publish");
    let mut wrong_owner = published.load_spec.clone(); wrong_owner.owner_trust_digest = d("other-owner-trust");
    assert!(matches!(p.load(wrong_owner).await, Err(Error::Binding(_))));
    let mut model = p.load(published.load_spec.clone()).await.expect("original real files");
    let input = batch(&model.head, model.frozen.row(), model.head.generation());
    let (snapshot, payload) = paths(&p.root, &p.owner, &published.load_spec);
    let held = snapshot.with_extension("held");
    std::fs::rename(&snapshot, &held).expect("actual snapshot temporarily unavailable");
    assert!(matches!(p.bound.host.evaluate_cell_terminal_head_v1(&mut model, &input, &mut p.bound.cell,
        &definition(), &p.bound.fixture.learning, &p.owner).await, Err(Error::Owner(_))));
    std::fs::rename(held, snapshot).expect("restore original file");
    assert!(matches!(p.bound.host.evaluate_cell_terminal_head_v1(&mut model, &input, &mut p.bound.cell,
        &definition(), &p.bound.fixture.learning, &p.owner).await, Err(Error::Closed)));
    std::fs::write(payload, b"tampered-persisted-payload").expect("actual payload mutation fixture");
    assert!(matches!(p.load(published.load_spec).await, Err(Error::Pin(_))));
}

#[tokio::test]
async fn current_dataset_withdrawal_is_checked_without_rejecting_an_unrelated_extension() {
    let mut p = prepare().await;
    let published = p.publish().await.expect("publish");
    let mut model = p.load(published.load_spec.clone()).await.expect("load");
    let input = batch(&model.head, model.frozen.row(), model.head.generation());
    let expected = model.head.evaluate(&input).expect("head result");
    for (name, dataset) in [("unrelated", d("other-dataset")), ("selected", published.load_spec.binding.dataset_digest)] {
        let mut withdrawals = p.owner.withdrawal_registry().clone();
        withdrawals.append(artifacts::DatasetWithdrawalNoticeV1 { notice_id: id(name), dataset_digest: dataset,
            source_tombstone_digest: d(name), authority_id: id("native-dataset-authority"),
            credential_chain_digest: d("withdrawal-fixture-credential"), signing_key_digest: d("withdrawal-fixture-key"),
            authority_epoch: 1, issued_at: now_ms().expect("clock") }).expect("fixture authority notice");
        p.owner.install_withdrawal_frontier(withdrawals).expect("actual owner prefix extension");
        let result = p.bound.host.evaluate_cell_terminal_head_v1(&mut model, &input, &mut p.bound.cell,
            &definition(), &p.bound.fixture.learning, &p.owner).await;
        if dataset == published.load_spec.binding.dataset_digest { assert!(matches!(result, Err(Error::Manifest(_)))); }
        else { assert_eq!(result.expect("unrelated dataset leaves this artifact eligible"), expected); }
    }
    assert_eq!(p.owner.acknowledged_publication_receipt(&p.request).expect("historical ACK"), Some(published.receipt));
    assert!(matches!(p.bound.host.evaluate_cell_terminal_head_v1(&mut model, &input, &mut p.bound.cell,
        &definition(), &p.bound.fixture.learning, &p.owner).await, Err(Error::Closed)));
}

#[tokio::test]
async fn final_source_check_rejects_elapsed_original_windows_without_sleep_or_resigning() {
    let mut bound = head_support::Bound::new(head_support::CommitTiming::Timely,
        vec![id("read"), id("abstain")], head_support::GrantScope::ExactProfile).await;
    bound.append_outcome(bound.outcome("final-clock", Target::Terminal(FixedQ32::ONE), None))
        .expect("actual Observer append");
    let (dataset, relations) = bound.dataset("final-clock-dataset");
    let frozen = bound.freeze(&dataset, &relations).await.expect("current owner-derived row");
    bound.fixture.learning.with_writer(|writer| {
        let records = writer.read_dataset_records(&dataset, now_ms().expect("actual read clock"))
            .expect("same real signed Ledger records");
        let observed_now = now_ms().expect("clock after I/O");
        let evidence_end = frozen.bindings[0].evidence.expires_at;
        let producer_end = frozen.dataset.producer.expires_at;
        let source_end = u64::try_from(frozen.source.expires_at_unix_seconds())
            .expect("positive original grant expiry").checked_mul(1000).expect("millisecond range");
        assert!(observed_now <= evidence_end && evidence_end < producer_end && producer_end < source_end);
        // No records, credentials, source revision or verifier are replaced.
        validate_final_source_at(&frozen, &records, writer.verifier(), observed_now)
            .expect("original valid observation");
        validate_final_source_at(&frozen, &records, writer.verifier(), evidence_end)
            .expect("original Generator evidence accepts its inclusive endpoint");
        assert!(matches!(validate_final_source_at(&frozen, &records, writer.verifier(),
            evidence_end.checked_add(1).expect("evidence clock range")),
            Err(Error::Relation(DecisionReplayBindingErrorV1::Evidence(
                codex_hepta_learning_ledger::SignedEvidenceError::ValidityWindow)))));
        assert!(matches!(validate_final_source_at(&frozen, &records, writer.verifier(),
            producer_end.checked_add(1).expect("producer clock range")),
            Err(Error::Relation(DecisionReplayBindingErrorV1::Dataset(_)))));
        // Memory's original endpoint is exclusive, independently of the earlier
        // evidence expiry. This first source check also rejects a later instant.
        for ended in [source_end, source_end.checked_add(1000).expect("source clock range")] {
            assert!(matches!(validate_final_source_at(&frozen, &records, writer.verifier(), ended),
                Err(Error::Source(_))));
        }
    }).expect("same owner writer lock");
    assert_eq!(bound.control.calls, 1);
}
