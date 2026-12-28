//! Test-only reuse of the original File/runner/authority fixture.

use super::*;
use pretty_assertions::assert_eq;

use crate::product_evaluation_journal_v2::FileProductEvaluationJournalV2;
use crate::product_evaluation_journal_v2::ProductEvaluationJournalLimitsV2;
use crate::product_evaluation_journal_v2::StoredInputOriginV2;
use crate::product_input_journal::ProductInputJournalErrorV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;

pub(super) const RESULT_BYTES: usize = 1024 * 1024;
pub(super) type RetainedV2 = RetainedProductEvaluationV2<Witness>;

#[derive(Debug, Eq, PartialEq)]
pub(super) struct StorageSnapshot {
    files: Vec<(std::ffi::OsString, Vec<u8>)>,
    anchors: Vec<(Digest32, HoldoutAnchorV1)>,
    authority_cas_calls: u64,
    provider_releases: usize,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct ReadSnapshot {
    storage: StorageSnapshot,
    anchor: ProductInputRetentionAnchorV1,
    attempts: u32,
    unknown: usize,
    unfinished: bool,
    raw_inputs_digest: Option<Digest32>,
}

pub(super) struct ArchivedResult {
    pub(super) attempt_id: u32,
    pub(super) execution_digest: Digest32,
    pub(super) measured_ns: u64,
    pub(super) origin: StoredInputOriginV2,
    pub(super) raw_inputs_digest: Digest32,
    pub(super) bytes: Vec<u8>,
    pub(super) attempts: Vec<ProductComputeAttemptV1>,
}

impl Case {
    pub(super) fn v2_policy(&self) -> ProductEvaluationRetentionPolicyV2 {
        ProductEvaluationRetentionPolicyV2 {
            input: self.policy,
            max_result_bytes: RESULT_BYTES,
        }
    }

    pub(super) fn create_v2<S: FinalHoldoutCasStoreV1>(
        &self,
        runner: &ProductEvaluationRunnerV1<S>,
        name: &str,
    ) -> RetentionResult<RetainedV2> {
        runner.create_retained_evaluation_v2(
            ProductInputRetentionStorageV1 {
                file: self
                    .files
                    .create(name)
                    .map_err(|error| ProductInputRetentionErrorV1::Io(error.kind()))?,
                authority: self.witness.clone(),
            },
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            self.v2_policy(),
        )
    }

    pub(super) fn recover_v2<S: FinalHoldoutCasStoreV1>(
        &self,
        runner: &ProductEvaluationRunnerV1<S>,
        name: &str,
    ) -> RetentionResult<RetainedV2> {
        runner.recover_retained_evaluation_v2(
            ProductInputRetentionStorageV1 {
                file: self
                    .files
                    .open(name)
                    .map_err(|error| ProductInputRetentionErrorV1::Io(error.kind()))?,
                authority: self.witness.clone(),
            },
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            self.v2_policy(),
        )
    }

    pub(super) fn start_v2<S: FinalHoldoutCasStoreV1>(
        &mut self,
        runner: &mut ProductEvaluationRunnerV1<S>,
        retained: &mut RetainedV2,
    ) -> RetentionResult<RetainedProductTemporalEvaluationV2> {
        runner.start_retained_temporal_comparison_v2(
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            retained,
            &mut self.fixture.provider,
        )
    }

    pub(super) fn recompute_v2<S: FinalHoldoutCasStoreV1>(
        &self,
        runner: &mut ProductEvaluationRunnerV1<S>,
        retained: &mut RetainedV2,
    ) -> RetentionResult<RetainedProductTemporalEvaluationV2> {
        runner.recompute_retained_temporal_comparison_v2(
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            retained,
        )
    }

    pub(super) fn read_v2<S: FinalHoldoutCasStoreV1>(
        &self,
        runner: &mut ProductEvaluationRunnerV1<S>,
        retained: &mut RetainedV2,
    ) -> RetentionResult<Option<RetainedProductTemporalEvaluationV2>> {
        runner.read_retained_temporal_comparison_v2(
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            retained,
        )
    }

    pub(super) fn ordinary_result(&self) -> TestResult<ProductTemporalEvaluationReceiptV1> {
        let mut runner = self.runner("ordinary-v2-control")?;
        let mut provider = fixture().provider;
        Ok(runner.evaluate_temporal_comparison_strict_support_v3(
            &self.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            &mut provider,
        )?)
    }

    pub(super) fn result_bytes(
        &self,
        receipt: &ProductTemporalEvaluationReceiptV1,
    ) -> TestResult<Vec<u8>> {
        Ok(crate::product_runner::result_codec::encode(
            receipt,
            ResultCodecLimitsV1 {
                max_bytes: self.v2_policy().max_result_bytes,
                metrics: 128,
                evaluation_rows: self.policy.limits.evaluation_rows,
                snapshot_ids: self.policy.limits.snapshot_ids,
                future_window_ids: self.policy.limits.future_window_ids,
            },
        )?)
    }

    pub(super) fn storage_snapshot(&self) -> TestResult<StorageSnapshot> {
        let mut files = Vec::new();
        for entry in fs::read_dir(&self.files.0)? {
            let entry = entry?;
            files.push((entry.file_name(), fs::read(entry.path())?));
        }
        files.sort_by(|left, right| left.0.cmp(&right.0));
        let anchors = self
            .witness
            .anchors
            .lock()
            .map_err(|_| std::io::Error::other("test authority lock"))?
            .clone();
        Ok(StorageSnapshot {
            files,
            anchors,
            authority_cas_calls: self.witness.anchor_cas_calls.load(Ordering::SeqCst),
            provider_releases: self.fixture.provider.release_count,
        })
    }

    pub(super) fn read_snapshot(&self, retained: &RetainedV2) -> TestResult<ReadSnapshot> {
        Ok(ReadSnapshot {
            storage: self.storage_snapshot()?,
            anchor: retained.anchor(),
            attempts: retained.recorded_compute_attempts(),
            unknown: retained.unknown_compute_attempts(),
            unfinished: retained.latest_compute_unfinished(),
            raw_inputs_digest: retained.raw_inputs_digest(),
        })
    }

    fn job_anchor(&self) -> TestResult<(Digest32, HoldoutAnchorV1)> {
        let anchors = self
            .witness
            .anchors
            .lock()
            .map_err(|_| std::io::Error::other("test authority lock"))?;
        match anchors.as_slice() {
            [entry] => Ok(*entry),
            _ => Err(std::io::Error::other("expected one authority job").into()),
        }
    }

    fn journal_limits(&self) -> TestResult<ProductEvaluationJournalLimitsV2> {
        Ok(ProductEvaluationJournalLimitsV2 {
            max_input_bytes: self.codec_limits().maximum_encoded_len()?,
            max_result_bytes: self.v2_policy().max_result_bytes,
            max_attempts: self.policy.limits.max_recorded_compute_attempts,
        })
    }

    pub(super) fn archived_result(&self, name: &str) -> TestResult<ArchivedResult> {
        let (job, anchor) = self.job_anchor()?;
        let journal = journal_result(FileProductEvaluationJournalV2::recover(
            self.files.open(name)?,
            job,
            self.journal_limits()?,
            ProductInputJournalAnchorV1 {
                sequence: anchor.sequence - 1,
                head: anchor.head,
            },
        ))?;
        let result = match journal.result() {
            Some(result) => result,
            None => return Err(std::io::Error::other("missing fixture result").into()),
        };
        Ok(ArchivedResult {
            attempt_id: result.attempt_id,
            execution_digest: result.execution_digest,
            measured_ns: result.measured_ns,
            origin: result.origin,
            raw_inputs_digest: result.raw_inputs_digest,
            bytes: result.bytes.to_vec(),
            attempts: journal.attempts().to_vec(),
        })
    }

    /// Negative-test archive, using genuine File journal append/CAS operations.
    /// Its altered bytes are NOT asserted to have come from the evaluator.
    pub(super) fn archive_validation_case(
        &mut self,
        name: &str,
        inputs: Vec<u8>,
        original: &RetainedProductTemporalEvaluationV2,
        altered: &ProductTemporalEvaluationReceiptV1,
    ) -> TestResult {
        let (job, _) = self.job_anchor()?;
        let bytes = self.result_bytes(altered)?;
        self.witness = Witness::default();
        let mut journal = journal_result(FileProductEvaluationJournalV2::create(
            self.files.create(name)?,
            job,
            self.journal_limits()?,
        ))?;
        acknowledge(&mut self.witness, job, &journal)?;
        journal_result(journal.mark_release_started(original.receipt().holdout.record_digest))?;
        acknowledge(&mut self.witness, job, &journal)?;
        journal_result(journal.retain_inputs(inputs))?;
        acknowledge(&mut self.witness, job, &journal)?;
        let attempt = journal_result(journal.begin_compute())?;
        acknowledge(&mut self.witness, job, &journal)?;
        journal_result(journal.finish_with_result(
            attempt,
            altered.execution_digest,
            original.compute_ns(),
            StoredInputOriginV2::FreshProvider,
            original.raw_inputs_digest(),
            bytes,
        ))?;
        acknowledge(&mut self.witness, job, &journal)
    }
}

fn journal_result<T>(result: Result<T, ProductInputJournalErrorV1>) -> TestResult<T> {
    result.map_err(|error| std::io::Error::other(format!("V2 journal: {error:?}")).into())
}

fn acknowledge(
    witness: &mut Witness,
    job: Digest32,
    journal: &FileProductEvaluationJournalV2,
) -> TestResult {
    let previous = witness.current_anchor(job)?;
    let local = journal.anchor();
    let next = HoldoutAnchorV1 {
        sequence: local.sequence + 1,
        head: local.head,
    };
    assert_eq!(next.sequence, previous.sequence + 1);
    assert!(witness.compare_and_swap_anchor(job, previous, next)?);
    Ok(())
}

pub(super) fn present(
    result: Option<RetainedProductTemporalEvaluationV2>,
) -> RetainedProductTemporalEvaluationV2 {
    match result {
        Some(result) => result,
        None => panic!("expected the original complete result"),
    }
}

pub(super) fn assert_historical(
    actual: &RetainedProductTemporalEvaluationV2,
    original: &RetainedProductTemporalEvaluationV2,
    retained: &RetainedV2,
) {
    assert_eq!(actual.receipt(), original.receipt());
    assert_eq!(actual.raw_inputs_digest(), original.raw_inputs_digest());
    assert_eq!(actual.attempt_id(), original.attempt_id());
    assert_eq!(actual.input_origin(), original.input_origin());
    assert_eq!(actual.compute_ns(), original.compute_ns());
    assert_eq!(
        actual.delivery(),
        ProductEvaluationResultDeliveryV2::HistoricalReadback
    );
    assert_eq!(actual.anchor(), retained.anchor());
}

#[derive(Clone)]
pub(super) struct SharedFileCas(pub(super) Arc<Mutex<LockedFileFinalHoldoutCasStoreV1>>);

impl FinalHoldoutCasStoreV1 for SharedFileCas {
    fn load(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<crate::FinalHoldoutCasRecordV1>, crate::FinalHoldoutCasStoreError> {
        self.0
            .lock()
            .map_err(|_| crate::FinalHoldoutCasStoreError::Indeterminate)?
            .load(binding)
    }

    fn compare_and_swap(
        &mut self,
        binding: Digest32,
        expected: Option<Digest32>,
        next: &crate::FinalHoldoutCasRecordV1,
    ) -> Result<(), crate::FinalHoldoutCasStoreError> {
        self.0
            .lock()
            .map_err(|_| crate::FinalHoldoutCasStoreError::Indeterminate)?
            .compare_and_swap(binding, expected, next)
    }
}
