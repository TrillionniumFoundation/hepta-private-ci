use super::FailOnce;
use super::Fixture;
use super::journal_bytes;
use crate::cell_gaussian_journal_types::ReturnedGaussianWorkerV1;
use crate::cell_test_support::FixtureValue;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::id;
use crate::cell_test_support::scope;
use crate::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

#[path = "cell_gaussian_source_tests.rs"]
mod source_pair;

#[path = "cell_gaussian_prior_source_tests.rs"]
mod prior_source;

const MODEL: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/model.bin");
const SEED: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_seed.bin");
const FIRST: &[u8] = include_bytes!("../fixtures/gaussian_pairwise_v1/native_t1.bin");

// Structural journal fixtures only: these tests import original captured
// numerical frames and never execute a worker or claim fresh native provenance.
fn gaussian_definition(model: &[u8]) -> CellDefinitionV1<CellGaussianKernelV1> {
    let old = crate::cell_test_support::definition();
    let kernel = checked(CellGaussianKernelV1::capture(
        model,
        checked(Generation::new(/*value*/ 7)),
        d("normalizer"),
        d("runtime"),
        CellGaussianWorkerBindingV1 {
            worker_digest: d("fixture-worker"),
            archive_digest: d("fixture-static-archive"),
        },
    ));
    let mut runtime = old.runtime;
    runtime.generation = kernel.generation();
    runtime.calibration.generation = kernel.generation();
    runtime.head_digest = kernel.complete_model_digest();
    runtime.weights_digest = kernel.complete_model_digest();
    runtime.native_config_digest = kernel.digest();
    runtime.input_feature_dimension = 1;
    runtime.state_width = 2;
    runtime.resource_envelope.checkpoint_bytes =
        crate::cell_gaussian_checkpoint::CHECKPOINT_BYTES as u64;
    CellDefinitionV1 {
        cell_id: old.cell_id,
        bundle_digest: old.bundle_digest,
        state_schema_digest: d("full-gaussian-state-schema"),
        runtime,
        native: kernel,
        candidates: vec![
            CellCandidateV1 {
                candidate_id: id("a"),
                activation_index: 0,
                kind: CellCandidateKindV1::Action,
            },
            CellCandidateV1 {
                candidate_id: id("abstain"),
                activation_index: 1,
                kind: CellCandidateKindV1::Abstain,
            },
        ],
        max_input_bytes: 1,
        max_queue_age_micros: old.max_queue_age_micros,
        max_resident_bytes: 1024 * 1024,
    }
}

fn partitions(model: &[u8]) -> Vec<CellJournalPartitionV1<CellGaussianKernelV1>> {
    vec![CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: gaussian_definition(model),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }]
}

fn open(fixture: &Fixture) -> CellOwnerJournalV1<FileAnchorWitnessStore, CellGaussianKernelV1> {
    checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        fixture.witness(),
        partitions(MODEL),
        /*max_records*/ 64,
    ))
}

fn input(operation: &str, transition: CellGaussianTransitionV1) -> CellGaussianInputV1 {
    CellGaussianInputV1 {
        scope: scope("run1"),
        operation_id: id(operation),
        source_frontier: d("frontier"),
        objective_digest: d("objective"),
        ndu_digest: d("ndu"),
        transition,
        monotonic_micros: if transition == CellGaussianTransitionV1::Seed {
            10
        } else {
            20
        },
        deadline_micros: 100,
    }
}

fn returned<K: CellKernelV1>(
    admission: &CellGaussianAdmissionV1<K>,
    output: &[u8],
    completed: u64,
) -> ReturnedGaussianWorkerV1 {
    ReturnedGaussianWorkerV1 {
        invocation_digest: admission.invocation_digest(),
        request_digest: Digest32::of_bytes(admission.request().as_bytes()),
        worker_digest: d("fixture-worker"),
        archive_digest: d("fixture-static-archive"),
        completed_at_micros: completed,
        cost: CellGaussianWorkerCostV1 {
            elapsed_micros: 1,
            cpu_micros: None,
            peak_resident_bytes: None,
        },
        output: output.into(),
    }
}

// The original research FIRST capture echoed an independent control nonce.
// This structural fixture rebinds only that echoed field to the admitted
// production request. Every numerical byte stays original. This is not a
// new worker observation or execution-provenance test.
fn first_return_fixture(
    admission: &CellGaussianAdmissionV1<CellGaussianKernelV1>,
    completed: u64,
) -> ReturnedGaussianWorkerV1 {
    let packed = admission.request().as_bytes();
    let state_offset = 32 + MODEL.len() + 128;
    assert_eq!(&packed[state_offset..], SEED);
    assert_eq!(
        admission.input().transition,
        CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
    );
    assert_eq!(
        admission.request().decode_output(FIRST),
        Err(GaussianPairwiseFrameErrorV1::Binding),
    );
    let mut frame = FIRST.to_vec();
    let nonce_offset = 32 + MODEL.len() + 80;
    frame[88..120].copy_from_slice(&packed[nonce_offset..nonce_offset + 32]);
    assert_eq!(&frame[..88], &FIRST[..88]);
    assert_eq!(&frame[120..], &FIRST[120..]);
    returned(admission, &frame, completed)
}

fn seed<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W, CellGaussianKernelV1>,
) -> CellGaussianReceiptV1 {
    let dispatch =
        checked(journal.admit_gaussian(input("seed", CellGaussianTransitionV1::Seed), || 11));
    let admission = dispatch.admission();
    checked(journal.record_gaussian_return(
        &scope("run1"),
        &id("seed"),
        admission.semantic_digest(),
        returned(admission, SEED, /*completed*/ 12),
        /*now_micros*/ 13,
    ))
}

#[test]
fn complete_original_model_and_frame_survive_witnessed_reopen() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let receipt = seed(&mut journal);
    let expected = checked(journal.snapshot(&scope("run1")));
    let checkpoint = expected
        .checkpoint
        .as_ref()
        .fixture_value("seed checkpoint");
    assert_eq!(checkpoint.numeric_frame().as_bytes(), SEED);
    assert_eq!(checkpoint.bounded_encoded_bytes(), 19512);
    assert_eq!(
        checkpoint.complete_model_digest(),
        Digest32::of_bytes(MODEL)
    );
    let forecast = checked(checkpoint.forecast_request());
    assert_eq!(&forecast.as_bytes()[32..1744], MODEL);
    assert_eq!(&forecast.as_bytes()[1744..], SEED);
    let bytes = journal_bytes(&mut journal);
    assert!(bytes.windows(SEED.len()).any(|w| w == SEED));
    assert!(bytes.windows(MODEL.len()).any(|w| w == MODEL));
    drop(journal);
    let journal = open(&fixture);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), expected);
    assert_eq!(
        checked(journal.gaussian_receipt(&scope("run1"), &id("seed"), receipt.semantic_digest,)),
        Some(receipt)
    );
    assert_eq!(checked(journal.pending_gaussian(&scope("run1"))), None);
}

#[test]
fn cold_pending_intent_never_authorizes_a_second_dispatch_or_reset() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let dispatch =
        checked(journal.admit_gaussian(input("seed", CellGaussianTransitionV1::Seed), || 11));
    let expected = dispatch.admission().clone();
    drop(dispatch);
    drop(journal);
    let mut journal = open(&fixture);
    assert_eq!(
        checked(journal.pending_gaussian(&scope("run1"))),
        Some(expected.clone())
    );
    assert_eq!(
        checked(journal.gaussian_receipt(&scope("run1"), &id("seed"), expected.semantic_digest(),)),
        None
    );
    assert!(matches!(
        journal.admit_gaussian(input("seed", CellGaussianTransitionV1::Seed), || 12,),
        Err(CellExecutionError::InferencePending)
    ));
    assert_eq!(
        journal.reset_at_frontier(&scope("run1"), d("new-source"), /*writer_epoch*/ 2,),
        Err(CellExecutionError::InferencePending)
    );
    let original = journal_bytes(&mut journal);
    assert_eq!(
        journal.record_host_queue_age(
            &scope("run1"),
            &id("seed"),
            Digest32::of_bytes(expected.request().as_bytes()),
            1,
        ),
        Err(CellExecutionError::InferencePending)
    );
    assert!(matches!(
        journal.witnessed_checkpoint(&scope("run1"), &id("seed"), expected.semantic_digest(),),
        Err(CellExecutionError::InferencePending)
    ));
    assert_eq!(
        journal.lookup(&scope("run1"), &id("seed"), d("changed-semantic")),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        journal.reconcile(&scope("run1"), &id("seed"), d("changed-request")),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(journal_bytes(&mut journal), original);
    assert_eq!(checked(journal.snapshot(&scope("run1"))).checkpoint, None);
}

#[test]
fn mismatched_invocation_or_worker_preserves_complete_owner_and_journal() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let dispatch =
        checked(journal.admit_gaussian(input("seed", CellGaussianTransitionV1::Seed), || 11));
    let admission = dispatch.admission().clone();
    let snapshot = checked(journal.snapshot(&scope("run1")));
    let original = journal_bytes(&mut journal);
    for field in 0..4 {
        let mut response = returned(&admission, SEED, /*completed*/ 12);
        match field {
            0 => response.invocation_digest = d("wrong-invocation"),
            1 => response.request_digest = d("wrong-request"),
            2 => response.worker_digest = d("wrong-worker"),
            3 => response.archive_digest = d("wrong-archive"),
            _ => unreachable!(),
        }
        assert_eq!(
            journal.record_gaussian_return(
                &scope("run1"),
                &id("seed"),
                admission.semantic_digest(),
                response,
                /*now_micros*/ 13,
            ),
            Err(CellExecutionError::ModelBindingMismatch)
        );
        assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
        assert_eq!(journal_bytes(&mut journal), original);
        assert_eq!(
            checked(journal.pending_gaussian(&scope("run1"))),
            Some(admission.clone())
        );
    }
}

#[test]
fn durable_admission_crossing_deadline_returns_no_dispatch_handle() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let mut reads = 0;
    assert!(matches!(
        journal.admit_gaussian(input("seed", CellGaussianTransitionV1::Seed), || {
            reads += 1;
            if reads == 1 { 11 } else { 100 }
        },),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    assert_eq!(reads, 2);
    let pending = checked(journal.pending_gaussian(&scope("run1")));
    assert!(pending.is_some());
    drop(journal);
    let journal = open(&fixture);
    assert_eq!(checked(journal.pending_gaussian(&scope("run1"))), pending);
    assert_eq!(checked(journal.snapshot(&scope("run1"))).checkpoint, None);
}

#[test]
fn late_complete_output_keeps_original_checkpoint_and_unknown_cost_fields() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let _ = seed(&mut journal);
    let before = checked(journal.snapshot(&scope("run1")));
    let dispatch = checked(journal.admit_gaussian(
        input(
            "first",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    ));
    let admission = dispatch.admission();
    let response = first_return_fixture(admission, /*completed*/ 22);
    let expected_frame = response.output.clone();
    let receipt = checked(journal.record_gaussian_return(
        &scope("run1"),
        &id("first"),
        admission.semantic_digest(),
        response,
        /*now_micros*/ 100,
    ));
    let after = checked(journal.snapshot(&scope("run1")));
    assert_eq!(after.checkpoint, before.checkpoint);
    assert_eq!(after.revision, before.revision + 1);
    assert_eq!(receipt.disposition(), CellGaussianDispositionV1::Expired);
    assert_eq!(receipt.returned_frame(), expected_frame.as_ref());
    assert_eq!(
        receipt.cost(),
        &CellGaussianWorkerCostV1 {
            elapsed_micros: 1,
            cpu_micros: None,
            peak_resident_bytes: None,
        }
    );
    assert_eq!(
        receipt.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    drop(journal);
    let journal = open(&fixture);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), after);
    assert_eq!(
        checked(journal.gaussian_receipt(&scope("run1"), &id("first"), receipt.semantic_digest,)),
        Some(receipt)
    );
}

#[test]
fn lost_witness_ack_recovers_the_original_full_return_without_dispatch() {
    let fixture = Fixture::new();
    let fail = Arc::new(AtomicBool::new(false));
    let witness = FailOnce {
        inner: fixture.witness(),
        fail: Arc::clone(&fail),
    };
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        witness,
        partitions(MODEL),
        /*max_records*/ 64,
    ));
    let dispatch =
        checked(journal.admit_gaussian(input("seed", CellGaussianTransitionV1::Seed), || 11));
    let admission = dispatch.admission().clone();
    fail.store(true, Ordering::SeqCst);
    assert_eq!(
        journal.record_gaussian_return(
            &scope("run1"),
            &id("seed"),
            admission.semantic_digest(),
            returned(&admission, SEED, /*completed*/ 12),
            /*now_micros*/ 13,
        ),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        journal.gaussian_receipt(&scope("run1"), &id("seed"), admission.semantic_digest(),),
        Err(CellExecutionError::CommitUncertain)
    );
    checked(journal.recover());
    let receipt =
        checked(journal.gaussian_receipt(&scope("run1"), &id("seed"), admission.semantic_digest()))
            .fixture_value("recovered computational receipt");
    assert_eq!(receipt.returned_frame(), SEED);
    assert_eq!(receipt.disposition(), CellGaussianDispositionV1::Committed);
    assert_eq!(checked(journal.pending_gaussian(&scope("run1"))), None);
    assert!(matches!(
        journal.admit_gaussian(input("seed", CellGaussianTransitionV1::Seed), || 14,),
        Err(CellExecutionError::OperationAlreadyCommitted)
    ));
    let expected = checked(journal.snapshot(&scope("run1")));
    drop(journal);
    let journal = open(&fixture);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), expected);
}

#[test]
fn different_complete_model_with_same_opaque_tag_cannot_reopen_original_state() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let _ = seed(&mut journal);
    let original = journal_bytes(&mut journal);
    drop(journal);
    let mut changed = MODEL.to_vec();
    changed[1448] ^= 1;
    assert_eq!(&changed[32..64], &MODEL[32..64]);
    assert!(matches!(
        CellOwnerJournalV1::open(
            fixture.file("journal"),
            fixture.witness(),
            partitions(&changed),
            /*max_records*/ 64,
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    let mut journal = open(&fixture);
    assert_eq!(journal_bytes(&mut journal), original);
}

#[test]
fn ordinary_sparse_partition_rejects_native_domain_before_any_append() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let before = journal_bytes(&mut journal);
    assert!(matches!(
        journal.admit_gaussian(input("seed", CellGaussianTransitionV1::Seed), || 11,),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    assert_eq!(journal_bytes(&mut journal), before);
    assert_eq!(checked(journal.pending_gaussian(&scope("run1"))), None);
}

#[test]
fn gaussian_legacy_model_path_rejects_before_encoding_or_admission() {
    struct CountingEncoder(std::cell::Cell<usize>);
    impl CellInputEncoderV1<CellGaussianKernelV1> for CountingEncoder {
        fn encode(
            &self,
            _request: &CellEncodingRequestV1<'_, CellGaussianKernelV1>,
        ) -> Result<CellEncodedInputV1, CellExecutionError> {
            self.0.set(self.0.get() + 1);
            Err(CellExecutionError::EncodingMismatch)
        }
    }
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let before = journal_bytes(&mut journal);
    let encoder = CountingEncoder(std::cell::Cell::new(0));
    assert!(matches!(
        prepare_cell_step(
            &gaussian_definition(MODEL),
            &journal,
            &encoder,
            crate::cell_test_support::input("run1"),
            /*now_micros*/ 11,
        ),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    assert_eq!(encoder.0.get(), 0);
    assert_eq!(checked(journal.pending_inference(&scope("run1"))), None);
    assert_eq!(checked(journal.pending_gaussian(&scope("run1"))), None);
    assert_eq!(journal_bytes(&mut journal), before);
}

#[test]
fn full_native_return_reservation_uses_the_original_shared_record_limit() {
    let first = Fixture::new();
    let mut insufficient = checked(CellOwnerJournalV1::open(
        first.file("journal"),
        first.witness(),
        partitions(MODEL),
        /*max_records*/ 1,
    ));
    let before = journal_bytes(&mut insufficient);
    assert!(matches!(
        insufficient.admit_gaussian(input("seed", CellGaussianTransitionV1::Seed), || 11,),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert_eq!(journal_bytes(&mut insufficient), before);
    assert_eq!(checked(insufficient.pending_gaussian(&scope("run1"))), None);

    let second = Fixture::new();
    let mut exact = checked(CellOwnerJournalV1::open(
        second.file("journal"),
        second.witness(),
        partitions(MODEL),
        /*max_records*/ 2,
    ));
    let _ = seed(&mut exact);
    let full = journal_bytes(&mut exact);
    let snapshot = checked(exact.snapshot(&scope("run1")));
    assert!(matches!(
        exact.admit_gaussian(
            input(
                "first",
                CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative)
            ),
            || 21,
        ),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert_eq!(journal_bytes(&mut exact), full);
    assert_eq!(checked(exact.snapshot(&scope("run1"))), snapshot);
}

#[test]
fn linked_observe_fixture_commits_full_state_and_reopen_derives_the_next_request() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let _ = seed(&mut journal);
    let before = checked(journal.snapshot(&scope("run1")));
    let before_checkpoint = before.checkpoint.as_ref().fixture_value("seed checkpoint");
    let dispatch = checked(journal.admit_gaussian(
        input(
            "first",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    ));
    let admission = dispatch.admission();
    let response = first_return_fixture(admission, /*completed*/ 22);
    let expected_frame = response.output.clone();
    let receipt = checked(journal.record_gaussian_return(
        &scope("run1"),
        &id("first"),
        admission.semantic_digest(),
        response,
        /*now_micros*/ 23,
    ));
    let after = checked(journal.snapshot(&scope("run1")));
    let checkpoint = after
        .checkpoint
        .as_ref()
        .fixture_value("observed checkpoint");
    assert_eq!(receipt.disposition(), CellGaussianDispositionV1::Committed);
    assert_eq!(receipt.checkpoint_before, before_checkpoint.digest());
    assert_eq!(receipt.checkpoint_after(), checkpoint.digest());
    assert_ne!(checkpoint.digest(), before_checkpoint.digest());
    assert_eq!(after.revision, before.revision + 1);
    assert_eq!(checkpoint.sequence(), 2);
    assert_eq!(checkpoint.numeric_frame().sequence(), 1);
    assert_eq!(checkpoint.numeric_frame().cursor(), 1);
    assert_eq!(
        checkpoint.numeric_frame().as_bytes(),
        expected_frame.as_ref()
    );
    assert_eq!(checked(journal.pending_gaussian(&scope("run1"))), None);
    drop(journal);

    let mut journal = open(&fixture);
    let reopened = checked(journal.snapshot(&scope("run1")));
    assert_eq!(reopened, after);
    assert_eq!(
        checked(journal.gaussian_receipt(&scope("run1"), &id("first"), receipt.semantic_digest,)),
        Some(receipt)
    );
    let checkpoint = reopened
        .checkpoint
        .as_ref()
        .fixture_value("cold observed checkpoint");
    let expected_request = checked(GaussianPairwiseRequestV1::step(
        MODEL,
        checkpoint.numeric_frame(),
        GaussianPairwiseObservationV1::Positive,
    ));
    let mut next = input(
        "second",
        CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Positive),
    );
    next.monotonic_micros = 30;
    let dispatch = checked(journal.admit_gaussian(next, || 31));
    assert_eq!(dispatch.admission().request(), &expected_request);
    let state_offset = 32 + MODEL.len() + 128;
    assert_eq!(
        &dispatch.admission().request().as_bytes()[state_offset..],
        checkpoint.numeric_frame().as_bytes(),
    );
    assert_ne!(
        &dispatch.admission().request().as_bytes()[state_offset..],
        SEED
    );
    assert_eq!(
        checked(journal.snapshot(&scope("run1"))).checkpoint,
        reopened.checkpoint
    );
}

#[path = "cell_gaussian_failure_tests.rs"]
mod failure;

#[path = "cell_gaussian_lineage_journal_tests.rs"]
mod lineage;

#[path = "cell_gaussian_source_fence_tests.rs"]
mod source_fence;

#[path = "cell_gaussian_migration_plan_tests.rs"]
mod migration_plan;

#[path = "cell_gaussian_genesis_tests.rs"]
mod migration_genesis;

#[path = "cell_gaussian_origin_tests.rs"]
mod migration_origin;

#[path = "cell_gaussian_lineage_fence_tests.rs"]
mod lineage_fence;
