use super::*;
use pretty_assertions::assert_eq;

struct UnavailableReadAfterWrite {
    inner: MemoryCas,
    read_unavailable: bool,
}

impl FinalHoldoutCasStoreV1 for UnavailableReadAfterWrite {
    fn load(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<crate::FinalHoldoutCasRecordV1>, crate::FinalHoldoutCasStoreError> {
        if self.read_unavailable {
            return Err(crate::FinalHoldoutCasStoreError::Indeterminate);
        }
        self.inner.load(binding)
    }

    fn compare_and_swap(
        &mut self,
        binding: Digest32,
        expected: Option<Digest32>,
        next: &crate::FinalHoldoutCasRecordV1,
    ) -> Result<(), crate::FinalHoldoutCasStoreError> {
        self.inner.compare_and_swap(binding, expected, next)?;
        self.read_unavailable = true;
        Ok(())
    }
}

#[test]
fn fresh_consumption_uses_original_ack_when_later_reads_fail() {
    let mut fixture = fixture();
    let frozen = freeze_product_evaluation_plan_v1(
        fixture.cross_fold,
        fixture.roles,
        fixture.sources,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    )
    .expect("freeze the original evaluation plan");
    let binding = digest("read-unavailable-after-ack");
    let owner = FencedFinalHoldoutOwnerV1::initialize(
        UnavailableReadAfterWrite {
            inner: MemoryCas::default(),
            read_unavailable: false,
        },
        binding,
        HoldoutWriterFenceV1 {
            owner_id: id("original-evaluation-owner"),
            generation: 1,
            lease_digest: digest("original-lease"),
        },
    )
    .expect("initialize the original owner");
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    // Current production requires a readable real owner after the CAS ACK.
    // Preserve the original unavailable-read scenario, but do not release data
    // or invent a result when that ownership cannot be confirmed.
    assert!(matches!(
        runner.evaluate_temporal_comparison(
            &frozen,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            &mut fixture.provider,
        ),
        Err(ProductEvaluationError::Holdout(
            FencedHoldoutError::Indeterminate
        ))
    ));
    assert_eq!(fixture.provider.release_count, 0);
    let anchor = runner.holdout_anchor();
    assert_eq!(anchor.record_count, 1);
    assert!(matches!(
        runner.evaluate_temporal_comparison(
            &frozen,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            &mut fixture.provider,
        ),
        Err(ProductEvaluationError::Holdout(
            FencedHoldoutError::Poisoned
        ))
    ));
    assert_eq!(fixture.provider.release_count, 0);
    assert_eq!(runner.holdout_anchor(), anchor);
    let mut store = runner.holdout.into_store();
    assert_eq!(
        store.load(binding).err(),
        Some(crate::FinalHoldoutCasStoreError::Indeterminate)
    );
}
