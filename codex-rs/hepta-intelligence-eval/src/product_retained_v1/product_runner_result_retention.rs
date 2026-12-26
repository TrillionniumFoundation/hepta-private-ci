//! Explicit V2 retention of actual inputs and complete original temporal results.
//! Historical reads never release inputs, estimate metrics or create new attempts.

use super::*;
use crate::HoldoutAnchorAuthorityV1;
use crate::HoldoutAnchorV1;
use crate::fenced_holdout::ConfirmedHoldoutConsumptionV1;
use crate::product_evaluation_journal_v2::FileProductEvaluationJournalV2;
use crate::product_evaluation_journal_v2::ProductEvaluationJournalLimitsV2;
use crate::product_evaluation_journal_v2::StoredInputOriginV2;
use crate::product_input_codec;
use crate::product_input_codec::InputCodecLimitsV1;
use crate::product_input_journal::ProductComputeOutcomeV1;
use crate::product_input_journal::ProductInputJournalAnchorV1;
use crate::product_result_codec_io::ResultCodecErrorV1;
use crate::product_result_codec_io::ResultCodecLimitsV1;

#[path = "product_runner_result_execution.rs"]
mod retained_execution;
#[path = "product_runner_result_retention_types.rs"]
mod types;
pub use types::ProductEvaluationResultDeliveryV2;
pub use types::ProductEvaluationRetentionPolicyV2;
pub use types::RetainedProductEvaluationV2;
pub use types::RetainedProductTemporalEvaluationV2;

const JOB_DOMAIN: &[u8] = b"hepta.intelligence-eval.retained-evaluation-job.v2\0";

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Preflight both retained envelopes before consumption. The host owns
    /// durable directory creation and source permission, independently of limits.
    pub fn create_retained_evaluation_v2<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        policy: ProductEvaluationRetentionPolicyV2,
    ) -> Result<RetainedProductEvaluationV2<A>, ProductInputRetentionErrorV1> {
        let job = self.retained_result_job(product, candidate, baseline, policy)?;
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
        let journal = FileProductEvaluationJournalV2::create(file, job, policy.journal(product)?)?;
        let acknowledged = HoldoutAnchorV1 {
            sequence: 1,
            head: journal.anchor().head,
        };
        if !authority
            .compare_and_swap_anchor(job, absent, acknowledged)
            .map_err(ProductInputRetentionErrorV1::Authority)?
        {
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        Ok(RetainedProductEvaluationV2 {
            journal,
            job,
            policy,
            authority,
            acknowledged,
            poisoned: false,
        })
    }

    /// Recover only a V2 journal whose full tail equals the actual independent
    /// authority. V1 input journals and unknown tails are never migrated here.
    pub fn recover_retained_evaluation_v2<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        policy: ProductEvaluationRetentionPolicyV2,
    ) -> Result<RetainedProductEvaluationV2<A>, ProductInputRetentionErrorV1> {
        self.recover_result_with_profile(
            storage,
            product,
            candidate,
            baseline,
            policy,
            TemporalNumericProfile::StrictSupportV3,
        )
    }

    /// Recover the original SNIPS-v1 numeric job for historical access only.
    /// Start/recompute reject this handle before release or computation.
    pub fn recover_legacy_retained_evaluation_v2_readonly<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        policy: ProductEvaluationRetentionPolicyV2,
    ) -> Result<RetainedProductEvaluationV2<A>, ProductInputRetentionErrorV1> {
        self.recover_result_with_profile(
            storage,
            product,
            candidate,
            baseline,
            policy,
            TemporalNumericProfile::LegacySnipsV1,
        )
    }

    /// Recover only the former SNIPS-Q64-v2 numeric job for historical access.
    /// No automatic profile probing, new computation or current qualification.
    pub fn recover_snips_q64_retained_evaluation_v2_readonly<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        policy: ProductEvaluationRetentionPolicyV2,
    ) -> Result<RetainedProductEvaluationV2<A>, ProductInputRetentionErrorV1> {
        self.recover_result_with_profile(
            storage,
            product,
            candidate,
            baseline,
            policy,
            TemporalNumericProfile::SnipsQ64V2,
        )
    }

    fn recover_result_with_profile<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        policy: ProductEvaluationRetentionPolicyV2,
        profile: TemporalNumericProfile,
    ) -> Result<RetainedProductEvaluationV2<A>, ProductInputRetentionErrorV1> {
        let job =
            self.retained_result_job_for_profile(product, candidate, baseline, policy, profile)?;
        let ProductInputRetentionStorageV1 {
            file,
            mut authority,
        } = storage;
        let acknowledged = authority
            .current_anchor(job)
            .map_err(ProductInputRetentionErrorV1::Authority)?;
        let sequence =
            acknowledged
                .sequence
                .checked_sub(1)
                .ok_or(ProductInputRetentionErrorV1::Binding(
                    "missing result authority anchor",
                ))?;
        if acknowledged.head.is_zero() {
            return Err(ProductInputRetentionErrorV1::Binding(
                "result authority anchor",
            ));
        }
        let minimum = ProductInputJournalAnchorV1 {
            sequence,
            head: acknowledged.head,
        };
        let journal =
            FileProductEvaluationJournalV2::recover(file, job, policy.journal(product)?, minimum)?;
        if journal.anchor() != minimum {
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        Ok(RetainedProductEvaluationV2 {
            journal,
            job,
            policy,
            authority,
            acknowledged,
            poisoned: false,
        })
    }

    /// One fresh original consumption and release. The complete successful
    /// result is in the same fsynced frame as its Finish before authority ACK.
    pub fn start_retained_temporal_comparison_v2<
        P: FinalHoldoutProviderV1,
        A: HoldoutAnchorAuthorityV1,
    >(
        &mut self,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        retained: &mut RetainedProductEvaluationV2<A>,
        provider: &mut P,
    ) -> Result<RetainedProductTemporalEvaluationV2, ProductInputRetentionErrorV1> {
        self.check_retained_result_job(product, candidate, baseline, retained)?;
        if retained.journal.input_bytes().is_some() {
            return Err(ProductInputRetentionErrorV1::AlreadyStarted);
        }
        if retained.journal.consumption_digest().is_some() {
            return Err(ProductInputRetentionErrorV1::UnknownRelease);
        }
        let manifest = provider
            .manifest_digest()
            .map_err(ProductEvaluationError::from)?;
        if manifest.is_zero() || manifest != product.frozen_plan.final_holdout_digest {
            return Err(ProductInputRetentionErrorV1::Binding(
                "final holdout manifest",
            ));
        }
        let consumed = self
            .holdout
            .consume_for_evaluation(&product.frozen_plan)
            .map_err(ProductEvaluationError::from)?
            .ok_or(ProductInputRetentionErrorV1::UnknownRelease)?;
        retained
            .journal
            .mark_release_started(consumed.receipt().record_digest)?;
        retained.acknowledge_append()?;
        let inputs = holdout_release::release_original_holdout(
            &mut self.holdout,
            &product.frozen_plan,
            consumed.receipt(),
            provider,
        )?;
        let bytes = product_input_codec::encode(&inputs, retained.policy.input_codec())?;
        drop(inputs);
        retained.journal.retain_inputs(bytes)?;
        retained.acknowledge_append()?;
        retained_execution::compute(
            product,
            candidate,
            baseline,
            retained,
            consumed,
            StoredInputOriginV2::FreshProvider,
        )
    }

    /// Explicit new work from actual retained inputs, with no provider fallback.
    /// The host must enforce current source-use permission before invoking it.
    pub fn recompute_retained_temporal_comparison_v2<A: HoldoutAnchorAuthorityV1>(
        &mut self,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        retained: &mut RetainedProductEvaluationV2<A>,
    ) -> Result<RetainedProductTemporalEvaluationV2, ProductInputRetentionErrorV1> {
        self.check_retained_result_job(product, candidate, baseline, retained)?;
        if retained.journal.input_bytes().is_none() {
            return Err(ProductInputRetentionErrorV1::UnknownRelease);
        }
        let consumed = self.confirm_retained_result_consumption(product, retained)?;
        retained_execution::compute(
            product,
            candidate,
            baseline,
            retained,
            consumed,
            StoredInputOriginV2::RetainedInputs,
        )
    }

    /// Read the original complete receipt and original attempt metadata. None
    /// means the confirmed V2 chain contains no complete result, not success.
    /// This method does not call a provider, evaluator, journal append or sink.
    /// Historical receipt recovery grants no current qualification or source use.
    pub fn read_retained_temporal_comparison_v2<A: HoldoutAnchorAuthorityV1>(
        &mut self,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        retained: &mut RetainedProductEvaluationV2<A>,
    ) -> Result<Option<RetainedProductTemporalEvaluationV2>, ProductInputRetentionErrorV1> {
        let profile = self.check_readable_result_job(product, candidate, baseline, retained)?;
        if retained.journal.result().is_none() {
            return Ok(None);
        }
        let consumed = self.confirm_retained_result_consumption(product, retained)?;
        let receipt = retained_execution::verified_stored_result(
            product,
            candidate,
            baseline,
            retained,
            consumed.receipt(),
        )?
        .ok_or(ProductInputRetentionErrorV1::Binding(
            "missing complete result",
        ))?;
        if receipt.numeric_profile()? != profile {
            return Err(ProductInputRetentionErrorV1::Binding(
                "retained result numeric profile",
            ));
        }
        let stored = retained
            .journal
            .result()
            .ok_or(ProductInputRetentionErrorV1::Binding(
                "missing complete result",
            ))?;
        Ok(Some(RetainedProductTemporalEvaluationV2 {
            receipt,
            raw_inputs_digest: stored.raw_inputs_digest,
            attempt_id: stored.attempt_id,
            input_origin: retained_execution::input_origin(stored.origin),
            compute_ns: stored.measured_ns,
            delivery: ProductEvaluationResultDeliveryV2::HistoricalReadback,
            anchor: retained.anchor(),
        }))
    }

    fn confirm_retained_result_consumption<A: HoldoutAnchorAuthorityV1>(
        &mut self,
        product: &ProductFrozenEvaluationPlanV1,
        retained: &RetainedProductEvaluationV2<A>,
    ) -> Result<ConfirmedHoldoutConsumptionV1, ProductInputRetentionErrorV1> {
        let consumed = self
            .holdout
            .confirm_consumption(&product.frozen_plan)
            .map_err(ProductEvaluationError::from)?
            .ok_or(ProductInputRetentionErrorV1::Binding(
                "missing original consumption",
            ))?;
        if retained.journal.consumption_digest() != Some(consumed.receipt().record_digest) {
            return Err(ProductInputRetentionErrorV1::Binding(
                "original consumption",
            ));
        }
        Ok(consumed)
    }

    fn check_readable_result_job<A: HoldoutAnchorAuthorityV1>(
        &self,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        retained: &mut RetainedProductEvaluationV2<A>,
    ) -> Result<TemporalNumericProfile, ProductInputRetentionErrorV1> {
        for profile in [
            TemporalNumericProfile::StrictSupportV3,
            TemporalNumericProfile::SnipsQ64V2,
            TemporalNumericProfile::LegacySnipsV1,
        ] {
            let job = self.retained_result_job_for_profile(
                product,
                candidate,
                baseline,
                retained.policy,
                profile,
            )?;
            if job == retained.job {
                retained.ensure_current()?;
                return Ok(profile);
            }
        }
        Err(ProductInputRetentionErrorV1::Binding("retained result job"))
    }

    fn check_retained_result_job<A: HoldoutAnchorAuthorityV1>(
        &self,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        retained: &mut RetainedProductEvaluationV2<A>,
    ) -> Result<(), ProductInputRetentionErrorV1> {
        let job = self.retained_result_job(product, candidate, baseline, retained.policy)?;
        if job != retained.job {
            return Err(ProductInputRetentionErrorV1::Binding("retained result job"));
        }
        retained.ensure_current()
    }

    fn retained_result_job(
        &self,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        policy: ProductEvaluationRetentionPolicyV2,
    ) -> Result<Digest32, ProductInputRetentionErrorV1> {
        self.retained_result_job_for_profile(
            product,
            candidate,
            baseline,
            policy,
            TemporalNumericProfile::StrictSupportV3,
        )
    }

    fn retained_result_job_for_profile(
        &self,
        product: &ProductFrozenEvaluationPlanV1,
        candidate: &TemporalEvaluationPlan,
        baseline: &TemporalEvaluationPlan,
        policy: ProductEvaluationRetentionPolicyV2,
        profile: TemporalNumericProfile,
    ) -> Result<Digest32, ProductInputRetentionErrorV1> {
        product.validate_integrity()?;
        let candidate_digest = candidate
            .canonical_digest()
            .map_err(ProductEvaluationError::from)?;
        let baseline_digest = baseline
            .canonical_digest()
            .map_err(ProductEvaluationError::from)?;
        if candidate_digest != product.candidate_temporal_plan_digest
            || baseline_digest != product.baseline_temporal_plan_digest
            || candidate.plan_digest != candidate_digest
            || baseline.plan_digest != baseline_digest
            || candidate.objective_digest != product.frozen_plan.objective_digest
            || baseline.objective_digest != product.frozen_plan.objective_digest
            || policy.input.source_profile.is_zero()
        {
            return Err(ProductInputRetentionErrorV1::Binding(
                "retained execution plan",
            ));
        }
        policy.journal(product)?;
        let result_limits = policy.result_codec(product)?;
        let frozen = crate::closure::encode_holdout_plan(&product.frozen_plan)
            .map_err(ProductEvaluationError::from)?;
        let mut bytes = JOB_DOMAIN.to_vec();
        bytes.extend_from_slice(profile.result_compute_profile());
        for digest in [
            self.holdout.immutable_binding(),
            Digest32::of_bytes(&frozen),
            product.receipt_seal,
            candidate_digest,
            baseline_digest,
            policy.input.source_profile,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        let input = policy.input.limits;
        for limit in [
            input.training_rows,
            input.evaluation_rows,
            input.actions_per_row,
            input.action_cells,
            input.snapshot_ids,
            input.future_window_ids,
            input.encoded_bytes,
            result_limits.max_bytes,
            result_limits.metrics,
            result_limits.evaluation_rows,
            result_limits.snapshot_ids,
            result_limits.future_window_ids,
        ] {
            let limit =
                u64::try_from(limit).map_err(|_| ProductInputRetentionErrorV1::InvalidPolicy)?;
            bytes.extend_from_slice(&limit.to_be_bytes());
        }
        bytes.extend_from_slice(&input.max_recorded_compute_attempts.to_be_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }
}
