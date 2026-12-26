//! Restore a historical operation through its real result and anchor owners.
//! There is no create, publish, retry, or current qualification method here.

use super::*;
use super::qualification_codec::QualificationCodecLimitsV1;
use super::qualification_codec::StoredQualificationCapsuleV1;
use super::qualification_codec::StoredQualificationRequestV1;
use super::qualification_codec::StoredQualificationTimingV1;
use crate::product_input_journal::ProductInputJournalAnchorV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;
use crate::qualification_publication_journal::FileQualificationPublicationJournalV1;

#[path = "product_retained_history_qualification_source.rs"]
mod source;
#[path = "product_retained_history_qualification_read.rs"]
mod readback;
#[path = "product_retained_history_qualification_types.rs"]
mod types;

use source::*;
pub use types::HistoricalProductQualificationSourceV1;
pub use types::HistoricalProductQualificationV1;
pub use types::HistoricalRetainedProductQualificationV1;

fn qualification_limits(
    policy: ProductQualificationPublicationPolicyV1,
) -> Result<QualificationCodecLimitsV1, ProductInputRetentionErrorV1> {

    if policy.clock_profile.is_zero()
        || !(1..=1024 * 1024).contains(&policy.max_record_bytes)
        || policy.retention_receipt_digests > 4096
        || policy.snapshot_ids > 4096
    {
        return Err(ProductInputRetentionErrorV1::InvalidPolicy);
    }
    Ok(QualificationCodecLimitsV1 {
        max_bytes: policy.max_record_bytes,
        retention_digests: policy.retention_receipt_digests,
        snapshot_ids: policy.snapshot_ids,
    })

}

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Recover exact history under its original contract and independent anchor.
    pub fn recover_historical_retained_qualification_v1<
        A: HoldoutAnchorAuthorityV1,
        B: HoldoutAnchorAuthorityV1,
    >(
        &mut self,
        source: &mut HistoricalProductQualificationSourceV1<'_, A>,
        storage: ProductInputRetentionStorageV1<B>,
        operation: ProductQualificationOperationV1,
        policy: ProductQualificationPublicationPolicyV1,
    ) -> Result<HistoricalProductQualificationV1<B>, ProductInputRetentionErrorV1> {
        qualification_limits(policy)?;
        let source = self.historical_qualification_source(source)?;
        let job = operation_key(source.namespace, operation)?;
        let contract = contract_digest(source.digest, policy);
        let ProductInputRetentionStorageV1 {
            file,
            mut authority,
        } = storage;
        let acknowledged = authority
            .current_anchor(job)
            .map_err(ProductInputRetentionErrorV1::Authority)?;
        if !(1..=2).contains(&acknowledged.sequence) || acknowledged.head.is_zero() {
            return Err(ProductInputRetentionErrorV1::Binding(
                "qualification authority anchor",
            ));
        }
        let exact = ProductInputJournalAnchorV1 {
            sequence: acknowledged.sequence - 1,
            head: acknowledged.head,
        };
        let journal = FileQualificationPublicationJournalV1::recover(
            file,
            job,
            contract,
            policy.max_record_bytes,
            exact,
        )?;
        Ok(HistoricalProductQualificationV1 {
            journal,
            job,
            contract,
            source_digest: source.digest,
            operation,
            policy,
            authority,
            acknowledged,
            poisoned: false,
        })
    }
}
