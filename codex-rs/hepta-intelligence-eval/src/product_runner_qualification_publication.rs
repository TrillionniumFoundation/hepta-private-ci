//! One actual local qualification publication, with explicit historical recovery.
//! Independent source and publication authorities are checked at their own
//! boundaries; this is not an atomic transaction across those authorities.

use super::qualification_codec;
use super::qualification_codec::QualificationCodecLimitsV1;
use super::qualification_codec::StoredQualificationCapsuleV1;
use super::qualification_codec::StoredQualificationRequestV1;
use super::qualification_codec::StoredQualificationTimingV1;
use super::qualification_prepare::prepare_verified_qualification;
use super::qualification_prepare::seal_prepared_qualification;
use super::*;

// The source is the current cohort-bound strict result owner. Its exact job
// profile and full plan are checked before publication; no legacy result
// decoder or caller-authored temporal receipt is admitted here.
use crate::HoldoutAnchorAuthorityV1;
use crate::HoldoutAnchorV1;
use crate::product_input_journal::ProductInputJournalAnchorV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;
use crate::qualification_publication_journal::FileQualificationPublicationJournalV1;

#[path = "product_runner_qualification_publication_read.rs"]
mod readback;
#[path = "product_runner_qualification_publication_source.rs"]
mod source;
#[path = "product_runner_qualification_publication_types.rs"]
mod types;
use source::*;
pub use types::ProductQualificationCurrentTimingV1;
pub use types::ProductQualificationCurrentUseV1;
pub use types::ProductQualificationDeliveryV1;
pub use types::ProductQualificationOperationV1;
pub use types::ProductQualificationPublicationPolicyV1;
pub use types::ProductQualificationPublicationRequestV1;
pub use types::ProductQualificationSourceV1;
pub use types::RetainedProductQualificationReceiptV1;
pub use types::RetainedProductQualificationV1;

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Declare one local operation after reading the actual retained E3 source.
    /// The host owns durable file/directory creation and namespace admission.
    pub fn create_retained_qualification_v1<
        A: HoldoutAnchorAuthorityV1,
        B: HoldoutAnchorAuthorityV1,
    >(
        &mut self,
        source: &mut ProductQualificationSourceV1<'_, A>,
        storage: ProductInputRetentionStorageV1<B>,
        operation: ProductQualificationOperationV1,
        policy: ProductQualificationPublicationPolicyV1,
    ) -> Result<RetainedProductQualificationV1<B>, ProductInputRetentionErrorV1> {
        policy.codec()?;
        let source = self.qualification_source(source)?;
        source.result.receipt().validate_integrity()?;
        if source.result.receipt().snapshot_ids.len() > policy.snapshot_ids {
            return Err(ProductInputRetentionErrorV1::Capacity);
        }
        let job = operation_key(source.namespace, operation)?;
        let contract = contract_digest(source.digest, policy);
        let ProductInputRetentionStorageV1 {
            file,
            mut authority,
        } = storage;
        let absent = HoldoutAnchorV1 {
            sequence: 0,
            head: Digest32::ZERO,
        };
        if authority
            .current_anchor(job)
            .map_err(ProductInputRetentionErrorV1::Authority)?
            != absent
        {
            return Err(ProductInputRetentionErrorV1::AlreadyStarted);
        }
        let journal = FileQualificationPublicationJournalV1::create(
            file,
            job,
            contract,
            policy.max_record_bytes,
        )?;
        let mut retained = RetainedProductQualificationV1 {
            journal,
            job,
            contract,
            source_digest: source.digest,
            operation,
            policy,
            authority,
            acknowledged: absent,
            poisoned: false,
        };
        retained.acknowledge_append()?;
        Ok(retained)
    }

    /// The independent authority is read directly. Any complete but unacknowledged
    /// file tail is rejected; no old sink, V1 input journal or unknown is migrated.
    pub fn recover_retained_qualification_v1<
        A: HoldoutAnchorAuthorityV1,
        B: HoldoutAnchorAuthorityV1,
    >(
        &mut self,
        source: &mut ProductQualificationSourceV1<'_, A>,
        storage: ProductInputRetentionStorageV1<B>,
        operation: ProductQualificationOperationV1,
        policy: ProductQualificationPublicationPolicyV1,
    ) -> Result<RetainedProductQualificationV1<B>, ProductInputRetentionErrorV1> {
        policy.codec()?;
        let source = self.qualification_source(source)?;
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
        Ok(RetainedProductQualificationV1 {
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

    /// Verify with the original qualification logic, seal privately, then commit
    /// the complete capsule in one frame and obtain the actual authority ACK.
    /// Existing publications require explicit historical readback, never retry.
    pub fn publish_retained_qualification_v1<
        A: HoldoutAnchorAuthorityV1,
        B: HoldoutAnchorAuthorityV1,
    >(
        &mut self,
        source: &mut ProductQualificationSourceV1<'_, A>,
        retained: &mut RetainedProductQualificationV1<B>,
        request: ProductQualificationPublicationRequestV1<'_>,
    ) -> Result<RetainedProductQualificationReceiptV1, ProductInputRetentionErrorV1> {
        let source = self.qualification_source(source)?;
        source.result.receipt().validate_integrity()?;
        check_binding(&source, retained)?;
        retained.ensure_current()?;
        if retained.journal.publication_bytes().is_some() {
            return Err(ProductInputRetentionErrorV1::AlreadyStarted);
        }
        let limits = retained.policy.codec()?;
        if source.result.receipt().snapshot_ids.len() > limits.snapshot_ids {
            return Err(ProductInputRetentionErrorV1::Capacity);
        }
        let original = retain_request(&request, retained.policy)?;
        let prepared = prepare_verified_qualification(
            self,
            source.result.receipt(),
            &original.context,
            &original.evidence,
            stored_timing(&original.timing),
            request.verifier,
            request.now,
        )?;
        let publication = publication_digest(
            retained.job,
            retained.contract,
            &original,
            &prepared.decision,
            limits,
        )?;
        let receipt = seal_prepared_qualification(prepared, publication)?;
        let capsule = StoredQualificationCapsuleV1 {
            request: original,
            receipt,
        };
        let bytes = qualification_codec::encode_capsule(&capsule, limits)?;
        retained.journal.publish(bytes)?;
        retained.acknowledge_append()?;
        Ok(RetainedProductQualificationReceiptV1 {
            capsule,
            source_digest: source.digest,
            delivery: ProductQualificationDeliveryV1::NewPublication,
            anchor: retained.anchor(),
        })
    }
}
