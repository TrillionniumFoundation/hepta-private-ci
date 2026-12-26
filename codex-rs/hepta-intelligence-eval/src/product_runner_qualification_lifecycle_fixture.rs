//! Test-only composition of the original E3 File and independently held witness.

use super::*;
use pretty_assertions::assert_eq;

#[derive(Clone, Default)]
pub(super) struct PublicationWitness {
    pub(super) inner: Witness,
    pub(super) reject_once: Arc<AtomicBool>,
}

impl HoldoutAnchorAuthorityV1 for PublicationWitness {
    fn current_anchor(
        &mut self,
        binding: Digest32,
    ) -> Result<HoldoutAnchorV1, DurableHoldoutError> {
        self.inner.current_anchor(binding)
    }

    fn compare_and_swap_anchor(
        &mut self,
        binding: Digest32,
        expected: HoldoutAnchorV1,
        next: HoldoutAnchorV1,
    ) -> Result<bool, DurableHoldoutError> {
        if next.sequence == 2 && self.reject_once.swap(/*val*/ false, Ordering::SeqCst) {
            self.inner
                .anchor_cas_calls
                .fetch_add(/*val*/ 1, Ordering::SeqCst);
            return Ok(false);
        }
        self.inner.compare_and_swap_anchor(binding, expected, next)
    }
}

pub(super) type Publication = RetainedProductQualificationV1<PublicationWitness>;

#[derive(Clone)]
pub(super) struct PublicationCase {
    pub(super) name: &'static str,
    pub(super) witness: PublicationWitness,
    pub(super) operation: ProductQualificationOperationV1,
    pub(super) policy: ProductQualificationPublicationPolicyV1,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct PublicationSnapshot {
    source: ReadSnapshot,
    publication_anchors: Vec<(Digest32, HoldoutAnchorV1)>,
    publication_cas_calls: u64,
}

impl PublicationCase {
    pub(super) fn new(name: &'static str) -> Self {
        Self {
            name,
            witness: PublicationWitness::default(),
            operation: ProductQualificationOperationV1 {
                publication_namespace: digest("authored-publication-test-namespace"),
                operation_id: digest(name),
            },
            policy: ProductQualificationPublicationPolicyV1 {
                clock_profile: digest("authored-microsecond-test-clock"),
                max_record_bytes: 1024 * 1024,
                retention_receipt_digests: 4,
                snapshot_ids: 16,
            },
        }
    }

    pub(super) fn create<S: FinalHoldoutCasStoreV1>(
        &self,
        case: &Case,
        runner: &mut ProductEvaluationRunnerV1<S>,
        evaluation: &mut RetainedV2,
    ) -> RetentionResult<Publication> {
        runner.create_retained_qualification_v1(
            &mut source(case, evaluation),
            ProductInputRetentionStorageV1 {
                file: case
                    .files
                    .create(self.name)
                    .map_err(|error| ProductInputRetentionErrorV1::Io(error.kind()))?,
                authority: self.witness.clone(),
            },
            self.operation,
            self.policy,
        )
    }

    pub(super) fn recover<S: FinalHoldoutCasStoreV1>(
        &self,
        case: &Case,
        runner: &mut ProductEvaluationRunnerV1<S>,
        evaluation: &mut RetainedV2,
    ) -> RetentionResult<Publication> {
        runner.recover_retained_qualification_v1(
            &mut source(case, evaluation),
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

    pub(super) fn read<S: FinalHoldoutCasStoreV1>(
        &self,
        case: &Case,
        runner: &mut ProductEvaluationRunnerV1<S>,
        evaluation: &mut RetainedV2,
        publication: &mut Publication,
    ) -> RetentionResult<Option<RetainedProductQualificationReceiptV1>> {
        runner.read_retained_qualification_v1(&mut source(case, evaluation), publication)
    }

    pub(super) fn snapshot(
        &self,
        case: &Case,
        evaluation: &RetainedV2,
    ) -> TestResult<PublicationSnapshot> {
        Ok(PublicationSnapshot {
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
}

pub(super) fn source<'a>(
    case: &'a Case,
    evaluation: &'a mut RetainedV2,
) -> ProductQualificationSourceV1<'a, Witness> {
    ProductQualificationSourceV1 {
        product_plan: &case.frozen,
        candidate_plan: &case.fixture.candidate_plan,
        baseline_plan: &case.fixture.baseline_plan,
        retained_evaluation: evaluation,
    }
}

pub(super) fn published(
    value: Option<RetainedProductQualificationReceiptV1>,
) -> RetainedProductQualificationReceiptV1 {
    value.expect("actual retained publication")
}

pub(super) fn assert_history(
    actual: &RetainedProductQualificationReceiptV1,
    original: &RetainedProductQualificationReceiptV1,
) {
    assert_eq!(actual.receipt(), original.receipt());
    assert_eq!(actual.context().generator, original.context().generator);
    assert_eq!(actual.context().evaluator, original.context().evaluator);
    assert_eq!(
        actual.context().retention_receipt_digests,
        original.context().retention_receipt_digests
    );
    assert_eq!(
        actual.context().unlearning_receipt_digest,
        original.context().unlearning_receipt_digest
    );
    assert_eq!(actual.evidence(), original.evidence());
    assert_eq!(actual.qualified_at(), original.qualified_at());
    assert_eq!(actual.source_digest(), original.source_digest());
    assert_eq!(actual.anchor(), original.anchor());
    assert_eq!(
        actual.delivery(),
        ProductQualificationDeliveryV1::HistoricalReadback
    );
    match (actual.historical_timing(), original.historical_timing()) {
        (ProductTimingEvidenceV1::Qualification, ProductTimingEvidenceV1::Qualification) => {}
        (
            ProductTimingEvidenceV1::SystemLongitudinal {
                timing: a,
                minimum_window_micros: am,
            },
            ProductTimingEvidenceV1::SystemLongitudinal {
                timing: b,
                minimum_window_micros: bm,
            },
        ) => {
            assert_eq!(a, b);
            assert_eq!(am, bm);
        }
        _ => panic!("historical timing variant changed"),
    }
}

// Reuse the *actual* new publication digest for a complete old-path comparison.
// This is a test sink, not a second external publication or a minted seal.
pub(super) struct OriginalSink {
    pub(super) publication: Digest32,
    pub(super) observed: Vec<(Digest32, SignedEvaluationDecisionV1)>,
}

impl ProductQualificationEvidenceSinkV1 for OriginalSink {
    fn persist(
        &mut self,
        execution: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<Digest32, ProductEvidenceSinkErrorV1> {
        self.observed.push((execution, decision.clone()));
        Ok(self.publication)
    }
}
