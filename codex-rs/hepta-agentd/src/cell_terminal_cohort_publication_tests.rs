//! Real publication/reopen paths; labels, credentials and named I/O fault are fixtures.
use codex_hepta_types::{FixedQ32, Generation};
use std::collections::BTreeMap;
use crate::{CellTerminalHeadProfileV1, CellDecisionSourceErrorV1, SharedTerminalCellError,
    DecisionReplayBindingErrorV1, cell_terminal_feature_schema_v1, cell_terminal_head_scope_v1};
use crate::CellTerminalHeadErrorV1 as Error;
use crate::CellTerminalHeadPublicationErrorV1 as PublicationError;
use crate::SignedDecisionReplayBindingV1;
use crate::FrozenCellTerminalRowV1;
use super::*;

#[path = "shared_terminal_runtime_test_support.rs"]
mod runtime;
#[path = "cell_decision_source_test_support.rs"]
mod source_support;
#[path = "cell_terminal_head_test_support.rs"]
mod head_support;
#[path = "cell_terminal_cohort_test_support.rs"]
mod cohort_support;
#[path = "cell_terminal_cohort_publication_test_support.rs"]
mod support;
use source_support::{d, definition, id};
use head_support::{CommitTiming, GrantScope, Q, batch};
use cohort_support::{Case, SecondRow, commit};
use support::{Prepared, files, paths, post_ack_failing_cell, prepare};

#[tokio::test]
async fn two_source_publish_reopens_real_files_after_cell_progress_and_ignores_binding_order() {
    let mut p = prepare().await;
    let expected = p.attempt.result().expect("original N2 candidate").candidate.clone();
    let mut reversed = p.relations.clone(); reversed.reverse();
    let reordered = p.case.freeze(&p.dataset, &reversed).await.expect("same full source set");
    assert_eq!(frozen_binding(&reordered).expect("keyed reordered relations").source,
        frozen_binding(p.attempt.frozen()).expect("original ordered relations").source);
    let publication = p.publish().await.expect("actual durable ACK");
    assert_eq!(p.owner.acknowledged_publication_receipt(&p.request).expect("historical ACK"), Some(publication.receipt.clone()));
    let Prepared { mut case, dataset, relations, attempt, request: _, owner, root } = p;
    drop(attempt); drop(owner); drop(reordered);
    commit(&mut case.bound, "unrelated-post-fit-cell-step", vec![Q / 2, -Q], /*now*/ 400);
    let owner = runtime::reopen_artifact_owner(&root, case.bound.fixture.signing.now);
    let fresh = case.freeze(&dataset, &relations).await.expect("complete current sources after Cell tail advances");
    let input = batch(&expected, &fresh.rows()[0], expected.generation());
    let expected_output = expected.evaluate(&input).expect("fixture equality oracle");
    let (snapshot, payload) = files(&root, &owner, &publication.load_spec);
    let mut loaded = case.bound.host.load_cell_terminal_cohort_head_v1(fresh, publication.load_spec, snapshot, payload,
        &mut case.bound.cell, &definition(), &case.bound.fixture.learning, &owner).await.expect("actual file-backed head");
    assert_eq!(loaded.head, expected);
    let wrong = batch(&expected, &loaded.frozen.rows()[0], Generation::new(1).expect("behavior generation"));
    assert!(matches!(case.bound.host.evaluate_cell_terminal_cohort_head_v1(&mut loaded, &wrong, &mut case.bound.cell,
        &definition(), &case.bound.fixture.learning, &owner).await,
        Err(PublicationError::Evaluation(codex_hepta_neuron::CellHeadError::GenerationMismatch))));
    assert_eq!(case.bound.host.evaluate_cell_terminal_cohort_head_v1(&mut loaded, &input, &mut case.bound.cell,
        &definition(), &case.bound.fixture.learning, &owner).await.expect("invalid batch did not discard current cache"), expected_output);
    assert_eq!(case.bound.control.calls, 3);
}

#[tokio::test]
async fn wrong_payload_source_or_invented_prior_artifact_is_rejected_before_publication() {
    enum Change { Payload, Dataset, PriorArtifact, FitLineage, SingleRowSchema }
    let mut p = prepare().await;
    let before = p.owner.registry().snapshot();
    for change in [Change::Payload, Change::Dataset, Change::PriorArtifact, Change::FitLineage, Change::SingleRowSchema] {
        let mut request = p.request.clone();
        let mut manifest = request.admission.validated_manifest.manifest.clone();
        match change {
            Change::Payload => request.payload[0] ^= 1,
            Change::Dataset => manifest.source_dataset_digests = vec![d("wrong-dataset")],
            Change::PriorArtifact => manifest.predecessor_ids = vec![id("unregistered-prior")],
            Change::FitLineage => { manifest.lineage_digests[0] = d("different-numeric-fit"); manifest.lineage_digests.sort_unstable(); manifest.lineage_digests.dedup(); }
            Change::SingleRowSchema => manifest.schema_profile_digest = crate::CellTerminalHeadPublicationBindingV1::schema_profile_digest(),
        }
        request.admission.validated_manifest = artifacts::validate_artifact_manifest_v2(manifest, request.admission.admitted_at).expect("valid proposed manifest");
        assert!(matches!(p.case.bound.host.publish_cell_terminal_cohort_head_v1(&p.attempt, &mut p.case.bound.cell, &definition(),
            &p.case.bound.fixture.learning, &mut p.owner, &request).await, Err(PublicationError::Binding(_))));
    }
    assert_eq!(p.owner.registry().snapshot(), before);
    assert_eq!(p.owner.recovery_required(), None);
    assert_eq!(std::fs::read_dir(p.root.join("transactions")).expect("owner directory").count(), 0);
}

#[tokio::test]
async fn second_memory_source_or_second_outcome_invalidates_the_whole_handle_but_preserves_ack() {
    enum Change { Memory, Outcome }
    for change in [Change::Memory, Change::Outcome] {
        let mut p = prepare().await;
        let published = p.publish().await.expect("publish");
        let mut model = p.load(published.load_spec.clone()).await.expect("complete cold load");
        let input = batch(&model.head, &model.frozen.rows()[0], model.head.generation());
        match change {
            Change::Memory => {
                p.case.bound.fixture.source.revoke_shared_experience(&p.case.bound.access, &p.case.sources[&id("second.decision")])
                    .await.expect("actual second source revocation");
            }
            Change::Outcome => {
                let mut correction = p.case.second_outcome.clone();
                correction.record_id = id("second-correction.record"); correction.outcome_id = id("second-correction.outcome");
                correction.value = Some(FixedQ32::from_raw(3 << 32));
                correction.watermark.correction_predecessor = Some(p.case.second_outcome.outcome_id.clone());
                p.case.bound.append_outcome(correction).expect("actual second label correction");
            }
        }
        assert!(p.case.bound.host.evaluate_cell_terminal_cohort_head_v1(&mut model, &input, &mut p.case.bound.cell,
            &definition(), &p.case.bound.fixture.learning, &p.owner).await.is_err());
        assert!(matches!(p.case.bound.host.evaluate_cell_terminal_cohort_head_v1(&mut model, &input, &mut p.case.bound.cell,
            &definition(), &p.case.bound.fixture.learning, &p.owner).await, Err(PublicationError::Closed)));
        let PublicationError::AcknowledgedUnavailable { receipt, .. } = p.publish().await.expect_err("actual ACK survives denial") else { panic!("ACK lost") };
        assert_eq!(*receipt, published.receipt);
        assert_eq!(p.owner.registry().records().len(), 1);
        assert_eq!(p.owner.status(now_ms().expect("clock")).successful_requests, 1);
        assert_eq!(p.case.bound.control.calls, 2);
    }
}

#[tokio::test]
async fn source_io_failure_after_actual_ack_returns_that_original_receipt() {
    let Prepared { case, attempt, request, mut owner, root, .. } = prepare().await;
    let bound = case.bound;
    drop(bound.cell);
    let mut cell = post_ack_failing_cell(bound.fixture.root.path(), &root, &request.operation_id);
    let error = bound.host.publish_cell_terminal_cohort_head_v1(&attempt, &mut cell, &definition(), &bound.fixture.learning,
        &mut owner, &request).await.expect_err("named witness I/O fault after real ACK");
    let PublicationError::AcknowledgedUnavailable { receipt, source } = error else { panic!("missing original ACK") };
    assert!(matches!(*source, PublicationError::Terminal(_)));
    assert_eq!(Some(*receipt), owner.acknowledged_publication_receipt(&request).expect("pure original ACK read"));
    assert_eq!(owner.registry().records().len(), 1);
    assert_eq!(owner.recovery_required(), None);
    assert_eq!(bound.control.calls, 2);
}

#[tokio::test]
async fn real_payload_reconciliation_failure_keeps_the_existing_operation_fence() {
    let mut p = prepare().await;
    let manifest = &p.request.admission.validated_manifest.manifest;
    let payload = p.root.join("payloads").join(format!("{}-{}.bin", manifest.artifact_id, manifest.bytes_digest));
    std::fs::write(payload, b"incomplete-existing-owner-payload").expect("explicit disk fault fixture");
    assert!(matches!(p.publish().await, Err(PublicationError::Owner(_))));
    assert_eq!(p.owner.recovery_required(), Some(&p.request.operation_id));
    assert!(p.owner.registry().records().is_empty());
    assert_eq!(p.owner.acknowledged_publication_receipt(&p.request).expect("no ACK yet"), None);
    let mut different = p.request.clone(); different.operation_id = id("different-operation");
    assert!(matches!(p.case.bound.host.publish_cell_terminal_cohort_head_v1(&p.attempt, &mut p.case.bound.cell, &definition(),
        &p.case.bound.fixture.learning, &mut p.owner, &different).await,
        Err(PublicationError::Owner(artifacts::LearningArtifactOwnerServiceError::RecoveryRequired(operation))) if operation == p.request.operation_id));
    assert_eq!(p.case.bound.control.calls, 2);
}

#[tokio::test]
async fn current_registry_io_failure_cannot_reuse_cache_and_corrupt_payload_cannot_reload() {
    let mut p = prepare().await;
    let published = p.publish().await.expect("publish");
    let mut wrong_owner = published.load_spec.clone(); wrong_owner.owner_trust_digest = d("other-owner-trust");
    assert!(matches!(p.load(wrong_owner).await, Err(PublicationError::Binding(_))));
    let mut wrong_source = published.load_spec.clone(); wrong_source.binding.source_closure_digest = d("only-a-different-source");
    assert!(matches!(p.load(wrong_source).await, Err(PublicationError::Binding(_))));
    let mut wrong_storage = published.load_spec.clone(); wrong_storage.storage_binding = d("different-storage-binding");
    assert!(matches!(p.load(wrong_storage).await, Err(PublicationError::Binding(_))));
    let mut model = p.load(published.load_spec.clone()).await.expect("original real files");
    let input = batch(&model.head, &model.frozen.rows()[0], model.head.generation());
    let (snapshot, payload) = paths(&p.root, &p.owner, &published.load_spec);
    let held = snapshot.with_extension("held");
    std::fs::rename(&snapshot, &held).expect("actual snapshot temporarily unavailable");
    assert!(matches!(p.case.bound.host.evaluate_cell_terminal_cohort_head_v1(&mut model, &input, &mut p.case.bound.cell,
        &definition(), &p.case.bound.fixture.learning, &p.owner).await, Err(PublicationError::Owner(_))));
    std::fs::rename(held, snapshot).expect("restore original file");
    assert!(matches!(p.case.bound.host.evaluate_cell_terminal_cohort_head_v1(&mut model, &input, &mut p.case.bound.cell,
        &definition(), &p.case.bound.fixture.learning, &p.owner).await, Err(PublicationError::Closed)));
    std::fs::write(payload, b"tampered-persisted-payload").expect("actual payload mutation fixture");
    assert!(matches!(p.load(published.load_spec).await, Err(PublicationError::Pin(_))));
}

#[tokio::test]
async fn current_dataset_withdrawal_is_checked_without_rejecting_an_unrelated_extension() {
    let mut p = prepare().await;
    let published = p.publish().await.expect("publish");
    let mut model = p.load(published.load_spec.clone()).await.expect("load");
    let input = batch(&model.head, &model.frozen.rows()[0], model.head.generation());
    let expected = model.head.evaluate(&input).expect("head result");
    for (name, dataset) in [("unrelated", d("other-dataset")), ("selected", published.load_spec.binding.dataset_digest)] {
        let mut withdrawals = p.owner.withdrawal_registry().clone();
        withdrawals.append(artifacts::DatasetWithdrawalNoticeV1 { notice_id: id(name), dataset_digest: dataset,
            source_tombstone_digest: d(name), authority_id: id("native-dataset-authority"),
            credential_chain_digest: d("withdrawal-fixture-credential"), signing_key_digest: d("withdrawal-fixture-key"),
            authority_epoch: 1, issued_at: now_ms().expect("clock") }).expect("fixture authority notice");
        p.owner.install_withdrawal_frontier(withdrawals).expect("actual owner prefix extension");
        let result = p.case.bound.host.evaluate_cell_terminal_cohort_head_v1(&mut model, &input, &mut p.case.bound.cell,
            &definition(), &p.case.bound.fixture.learning, &p.owner).await;
        if dataset == published.load_spec.binding.dataset_digest { assert!(matches!(result, Err(PublicationError::Manifest(_)))); }
        else { assert_eq!(result.expect("unrelated dataset leaves this artifact eligible"), expected); }
    }
    assert_eq!(p.owner.acknowledged_publication_receipt(&p.request).expect("historical ACK"), Some(published.receipt));
    assert!(matches!(p.case.bound.host.evaluate_cell_terminal_cohort_head_v1(&mut model, &input, &mut p.case.bound.cell,
        &definition(), &p.case.bound.fixture.learning, &p.owner).await, Err(PublicationError::Closed)));
}

#[tokio::test]
async fn final_clock_checks_each_original_source_and_generator_and_dataset_endpoint() {
    for seconds in [45, 120] {
        let mut case = Case::new(CommitTiming::Timely, vec![id("read"), id("abstain")],
            SecondRow::Terminal(FixedQ32::ONE), GrantScope::ExactProfile).await;
        // Original owner revision precedes the Dataset and relation signatures.
        // A short second grant independently exposes a first-source-only check.
        let source = case.sources[&id("second.decision")].clone();
        let updated = case.bound.fixture.source.grant_shared_experience(&case.bound.access,
            &codex_hepta_memory::SharedExperienceGrantV1 { memory_id: source.memory().id.memory_id.clone(),
                memory_revision: source.memory().id.revision, consumer: source.consumer().clone(), purpose: source.purpose().clone(),
                expires_at_unix_seconds: (case.bound.fixture.signing.now / 1000) as i64 + seconds }, source.policy_revision())
            .await.expect("explicit same-purpose grant revision before the original Dataset freeze");
        case.sources.insert(id("second.decision"), updated);
        let (dataset, relations) = case.dataset("cohort-final-clock");
        let frozen = case.freeze(&dataset, &relations).await.expect("actual complete sources");
        case.bound.fixture.learning.with_writer(|writer| {
            let records = writer.read_dataset_records(&dataset, now_ms().expect("read clock")).expect("original complete records");
            let now = now_ms().expect("actual final clock");
            let evidence_end = relations[0].evidence.expires_at;
            let source_end = case.sources[&id("second.decision")].expires_at_unix_seconds() as u64 * 1000;
            assert!(now <= evidence_end && evidence_end < source_end.min(dataset.producer.expires_at));
            validate_final_source_at(&frozen, &records, writer.verifier(), now).expect("original current windows");
            validate_final_source_at(&frozen, &records, writer.verifier(), evidence_end).expect("original inclusive Generator endpoint");
            assert!(matches!(validate_final_source_at(&frozen, &records, writer.verifier(), evidence_end + 1),
                Err(PublicationError::Terminal(Error::Source(CellDecisionSourceErrorV1::Source(SharedTerminalCellError::SourceRelation(
                    DecisionReplayBindingErrorV1::Evidence(codex_hepta_learning_ledger::SignedEvidenceError::ValidityWindow))))))));
            if seconds == 45 {
                assert!(source_end < dataset.producer.expires_at);
                for ended in [source_end, source_end + 1000] {
                    assert!(matches!(validate_final_source_at(&frozen, &records, writer.verifier(), ended),
                        Err(PublicationError::Terminal(Error::Source(CellDecisionSourceErrorV1::Source(SharedTerminalCellError::Source(_))))))));
                }
            } else {
                assert!(dataset.producer.expires_at + 1 < source_end);
                assert!(matches!(validate_final_source_at(&frozen, &records, writer.verifier(), dataset.producer.expires_at + 1),
                    Err(PublicationError::Terminal(Error::Source(CellDecisionSourceErrorV1::Source(SharedTerminalCellError::SourceRelation(
                        DecisionReplayBindingErrorV1::Dataset(_))))))));
            }
        }).expect("same original records and signatures, no sleep or re-signing");
        assert_eq!(case.bound.control.calls, 2);
    }
}
