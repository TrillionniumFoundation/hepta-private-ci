//! Original file/authority fixtures with a separately typed archive read route.

use super::*;
use crate::HistoricalProductEvaluationInputsV1;
use crate::HistoricalProductEvaluationRequestV1;
use crate::HistoricalProductEvaluationV2;
use crate::HistoricalProductNumericProfileV1;
use crate::HistoricalProductQualificationSourceV1;
use crate::HistoricalProductQualificationV1;
use crate::HistoricalProductTemporalEvaluationV2;
use crate::HistoricalProductTemporalReceiptV1;
use crate::HistoricalRetainedProductQualificationV1;
use crate::LegacyProductEvaluationPlanV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;
pub(super) use crate::product_runner::execution_codec::legacy::historical_test_support as archive_codec;
use pretty_assertions::assert_eq;

pub(super) type HistoryEvaluation = HistoricalProductEvaluationV2<Witness>;
pub(super) type HistoryPublication = HistoricalProductQualificationV1<PublicationWitness>;

pub(super) struct HistoryCase {
    case: Case,
    plan: LegacyProductEvaluationPlanV1,
    profile: HistoricalProductNumericProfileV1,
}

impl std::ops::Deref for HistoryCase {
    type Target = Case;

    fn deref(&self) -> &Self::Target {
        &self.case
    }
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct HistoryReadSnapshot {
    storage: StorageSnapshot,
    anchor: ProductInputRetentionAnchorV1,
    attempts: u32,
    unknown: usize,
    unfinished: bool,
    raw_inputs_digest: Option<Digest32>,
}

impl HistoryCase {
    /// Read the authored plan from the literal original complete result.
    /// This does not create a current cohort plan or issue any receipt seal.
    pub(super) fn from_capture(
        case: Case,
        original_result: &[u8],
        profile: HistoricalProductNumericProfileV1,
    ) -> TestResult<Self> {
        let original = archive_codec::decode_result(original_result, result_limits())?;
        assert_eq!(original.numeric_profile()?, profile);
        Ok(Self {
            case,
            plan: original.product_plan,
            profile,
        })
    }

    pub(super) fn request(&self) -> HistoricalProductEvaluationRequestV1<'_> {
        HistoricalProductEvaluationRequestV1 {
            product_plan: &self.plan,
            candidate_plan: &self.fixture.candidate_plan,
            baseline_plan: &self.fixture.baseline_plan,
            numeric_profile: self.profile,
        }
    }

    pub(super) fn recover_history_inputs(
        &self,
        runner: &Runner,
        profile: HistoricalProductNumericProfileV1,
    ) -> RetentionResult<HistoricalProductEvaluationInputsV1> {
        runner.recover_historical_retained_inputs_v1(
            ProductInputRetentionStorageV1 {
                file: self
                    .files
                    .open("inputs")
                    .map_err(|error| ProductInputRetentionErrorV1::Io(error.kind()))?,
                authority: self.witness.clone(),
            },
            &HistoricalProductEvaluationRequestV1 {
                numeric_profile: profile,
                ..self.request()
            },
            self.policy,
        )
    }

    pub(super) fn recover_history_v2(
        &self,
        runner: &Runner,
        profile: HistoricalProductNumericProfileV1,
    ) -> RetentionResult<HistoryEvaluation> {
        runner.recover_historical_retained_evaluation_v2(
            ProductInputRetentionStorageV1 {
                file: self
                    .files
                    .open("evaluation")
                    .map_err(|error| ProductInputRetentionErrorV1::Io(error.kind()))?,
                authority: self.witness.clone(),
            },
            &HistoricalProductEvaluationRequestV1 {
                numeric_profile: profile,
                ..self.request()
            },
            self.v2_policy(),
        )
    }

    pub(super) fn read_v2(
        &self,
        runner: &mut Runner,
        retained: &mut HistoryEvaluation,
    ) -> RetentionResult<Option<HistoricalProductTemporalEvaluationV2>> {
        runner.read_historical_retained_temporal_comparison_v2(&self.request(), retained)
    }

    pub(super) fn result_bytes(
        &self,
        receipt: &HistoricalProductTemporalReceiptV1,
    ) -> TestResult<Vec<u8>> {
        Ok(archive_codec::encode_result(receipt, result_limits())?)
    }

    pub(super) fn read_snapshot(
        &self,
        retained: &HistoryEvaluation,
    ) -> TestResult<HistoryReadSnapshot> {
        Ok(HistoryReadSnapshot {
            storage: self.storage_snapshot()?,
            anchor: retained.anchor(),
            attempts: retained.recorded_compute_attempts(),
            unknown: retained.unknown_compute_attempts(),
            unfinished: retained.latest_compute_unfinished(),
            raw_inputs_digest: retained.raw_inputs_digest(),
        })
    }

    // These helpers call real current cold-start APIs. A historical handle
    // cannot be passed to their current retained parameter types at all.
    pub(super) fn current_input_start<P: FinalHoldoutProviderV1>(
        &self,
        runner: &mut Runner,
        provider: &mut P,
    ) -> RetentionResult<RetainedProductTemporalEvaluationV1> {
        let mut current = self.case.recover(runner, "inputs")?;
        runner.start_retained_temporal_comparison(
            &self.case.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            &mut current,
            provider,
        )
    }

    pub(super) fn current_input_recompute(
        &self,
        runner: &mut Runner,
    ) -> RetentionResult<RetainedProductTemporalEvaluationV1> {
        let mut current = self.case.recover(runner, "inputs")?;
        self.case.recompute(runner, &mut current)
    }

    pub(super) fn current_result_start<P: FinalHoldoutProviderV1>(
        &self,
        runner: &mut Runner,
        provider: &mut P,
    ) -> RetentionResult<RetainedProductTemporalEvaluationV2> {
        let mut current = self.case.recover_v2(runner, "evaluation")?;
        runner.start_retained_temporal_comparison_v2(
            &self.case.frozen,
            &self.fixture.candidate_plan,
            &self.fixture.baseline_plan,
            &mut current,
            provider,
        )
    }

    pub(super) fn current_result_recompute(
        &self,
        runner: &mut Runner,
    ) -> RetentionResult<RetainedProductTemporalEvaluationV2> {
        let mut current = self.case.recover_v2(runner, "evaluation")?;
        self.case.recompute_v2(runner, &mut current)
    }

    fn current_result(
        &self,
        runner: &mut Runner,
    ) -> RetentionResult<RetainedProductTemporalEvaluationV2> {
        let mut current = self.case.recover_v2(runner, "evaluation")?;
        self.case
            .read_v2(runner, &mut current)?
            .ok_or(ProductInputRetentionErrorV1::Binding(
                "complete current result",
            ))
    }

    pub(super) fn current_bundle(
        &self,
        runner: &mut Runner,
        historical: &HistoricalRetainedProductQualificationV1,
    ) -> RetentionResult<crate::IndependentEvaluationBundleV1> {
        let temporal = self.current_result(runner)?;
        Ok(runner.qualification_bundle(temporal.receipt(), historical.context())?)
    }

    pub(super) fn current_qualify(
        &self,
        runner: &mut Runner,
        historical: &HistoricalRetainedProductQualificationV1,
        request: &RequestCase,
        sink: &mut Sink,
    ) -> RetentionResult<ProductQualificationReceiptV1> {
        let temporal = self.current_result(runner)?;
        Ok(runner.qualify_and_persist(
            temporal.receipt(),
            historical.context(),
            historical.evidence(),
            historical.historical_timing(),
            &request.verifier,
            /*now*/ 50,
            sink,
        )?)
    }
}

#[derive(Clone)]
pub(super) struct HistoryPublicationCase {
    pub(super) inner: PublicationCase,
}

impl std::ops::Deref for HistoryPublicationCase {
    type Target = PublicationCase;

    fn deref(&self) -> &Self::Target {
        &self.inner
    }
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct HistoryPublicationSnapshot {
    source: HistoryReadSnapshot,
    publication_anchors: Vec<(Digest32, HoldoutAnchorV1)>,
    publication_cas_calls: u64,
}

impl HistoryPublicationCase {
    pub(super) fn recover(
        &self,
        case: &HistoryCase,
        runner: &mut Runner,
        evaluation: &mut HistoryEvaluation,
    ) -> RetentionResult<HistoryPublication> {
        runner.recover_historical_retained_qualification_v1(
            &mut history_source(case, evaluation),
            ProductInputRetentionStorageV1 {
                file: case
                    .files
                    .open(self.name)
                    .map_err(|error| ProductInputRetentionErrorV1::Io(error.kind()))?,
                authority: self.witness.clone(),
            },
            self.operation,
            self.policy,
        )
    }

    pub(super) fn read(
        &self,
        case: &HistoryCase,
        runner: &mut Runner,
        evaluation: &mut HistoryEvaluation,
        publication: &mut HistoryPublication,
    ) -> RetentionResult<Option<HistoricalRetainedProductQualificationV1>> {
        runner.read_historical_retained_qualification_v1(
            &mut history_source(case, evaluation),
            publication,
        )
    }

    pub(super) fn snapshot(
        &self,
        case: &HistoryCase,
        evaluation: &HistoryEvaluation,
    ) -> TestResult<HistoryPublicationSnapshot> {
        Ok(HistoryPublicationSnapshot {
            source: case.read_snapshot(evaluation)?,
            publication_anchors: self
                .witness
                .inner
                .anchors
                .lock()
                .map_err(|_| std::io::Error::other("publication test witness lock"))?
                .clone(),
            publication_cas_calls: self.witness.inner.anchor_cas_calls.load(Ordering::SeqCst),
        })
    }

    pub(super) fn current_revalidate(
        &self,
        case: &HistoryCase,
        runner: &mut Runner,
        request: &RequestCase,
    ) -> RetentionResult<Option<SignedEvaluationDecisionV1>> {
        let mut evaluation = case.case.recover_v2(runner, "evaluation")?;
        let mut publication = self.inner.recover(&case.case, runner, &mut evaluation)?;
        runner.revalidate_retained_qualification_v1(
            &mut source(&case.case, &mut evaluation),
            &mut publication,
            ProductQualificationCurrentUseV1 {
                verifier: &request.verifier,
                now: 50,
                clock_profile: self.policy.clock_profile,
                timing: ProductQualificationCurrentTimingV1::Qualification,
            },
        )
    }

    pub(super) fn current_publish(
        &self,
        case: &HistoryCase,
        runner: &mut Runner,
        request: &RequestCase,
    ) -> RetentionResult<RetainedProductQualificationReceiptV1> {
        let mut evaluation = case.case.recover_v2(runner, "evaluation")?;
        let mut publication = self.inner.recover(&case.case, runner, &mut evaluation)?;
        runner.publish_retained_qualification_v1(
            &mut source(&case.case, &mut evaluation),
            &mut publication,
            request.request(50),
        )
    }

    pub(super) fn current_create(
        &self,
        case: &HistoryCase,
        runner: &mut Runner,
        storage: ProductInputRetentionStorageV1<PublicationWitness>,
    ) -> RetentionResult<Publication> {
        let mut evaluation = case.case.recover_v2(runner, "evaluation")?;
        runner.create_retained_qualification_v1(
            &mut source(&case.case, &mut evaluation),
            storage,
            self.operation,
            self.policy,
        )
    }
}

pub(super) fn history_source<'a>(
    case: &'a HistoryCase,
    evaluation: &'a mut HistoryEvaluation,
) -> HistoricalProductQualificationSourceV1<'a, Witness> {
    HistoricalProductQualificationSourceV1 {
        product_plan: &case.plan,
        candidate_plan: &case.fixture.candidate_plan,
        baseline_plan: &case.fixture.baseline_plan,
        retained_evaluation: evaluation,
        numeric_profile: case.profile,
    }
}

pub(super) fn result_limits() -> ResultCodecLimitsV1 {
    ResultCodecLimitsV1 {
        max_bytes: RESULT_BYTES,
        metrics: 128,
        evaluation_rows: 128,
        snapshot_ids: 16,
        future_window_ids: 16,
    }
}

pub(super) fn published_history(
    value: Option<HistoricalRetainedProductQualificationV1>,
) -> HistoricalRetainedProductQualificationV1 {
    value.expect("actual original historical publication")
}
