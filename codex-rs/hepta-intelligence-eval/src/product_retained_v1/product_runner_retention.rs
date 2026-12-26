//! Retain the actual provider inputs before the original deterministic evaluator.
//! No recovery path calls a provider. Recomputing retained inputs is explicit new
//! work and does not recover an old result, publication or current source consent.

use super::*;
use std::fs::File;
use std::time::Instant;

use crate::HoldoutAnchorAuthorityV1;
use crate::HoldoutAnchorV1;
use crate::fenced_holdout::ConfirmedHoldoutConsumptionV1;
use crate::product_input_codec;
use crate::product_input_codec::InputCodecErrorV1;
use crate::product_input_codec::InputCodecLimitsV1;
use crate::product_input_journal::FileProductInputJournalV1;
use crate::product_input_journal::ProductComputeOutcomeV1;
use crate::product_input_journal::ProductInputJournalAnchorV1;
use crate::product_input_journal::ProductInputJournalLimitsV1;

const JOB_DOMAIN: &[u8] = b"hepta.intelligence-eval.retained-input-job.v1\0";

#[path = "product_runner_retention_types.rs"]
mod types;
pub use types::ProductEvaluationInputOriginV1;
pub use types::ProductInputRetentionAnchorV1;
pub use types::ProductInputRetentionErrorV1;
pub use types::ProductInputRetentionLimitsV1;
pub use types::ProductInputRetentionPolicyV1;
pub use types::ProductInputRetentionStorageV1;
pub use types::RetainedProductEvaluationInputsV1;
pub use types::RetainedProductTemporalEvaluationV1;

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Create an empty journal before consumption. The caller must ensure the
    /// file's directory entry is durable and its authority is independently held.
    /// A storage policy is not permission to retain the provider's data.
    pub fn create_retained_inputs<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        policy: ProductInputRetentionPolicyV1,
    ) -> Result<RetainedProductEvaluationInputsV1<A>, ProductInputRetentionErrorV1> {
        let job = self.retained_job_digest(product_plan, candidate_plan, baseline_plan, policy)?;
        let ProductInputRetentionStorageV1 {
            file,
            mut authority,
        } = storage;
        let absent = HoldoutAnchorV1 {
            sequence: 0,
            head: Digest32::ZERO,
        };
        let current = authority
            .current_anchor(job)
            .map_err(ProductInputRetentionErrorV1::Authority)?;
        if current != absent {
            return Err(ProductInputRetentionErrorV1::AlreadyStarted);
        }
        let journal = FileProductInputJournalV1::create(file, job, policy.limits.journal()?)?;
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
        Ok(RetainedProductEvaluationInputsV1 {
            journal,
            job,
            policy,
            authority,
            acknowledged,
            poisoned: false,
        })
    }

    /// Recover exact stored inputs under the same namespace, plans and policy.
    /// This observes neither new source permission nor a provider release.
    pub fn recover_retained_inputs<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        policy: ProductInputRetentionPolicyV1,
    ) -> Result<RetainedProductEvaluationInputsV1<A>, ProductInputRetentionErrorV1> {
        self.recover_input_with_profile(
            storage,
            product_plan,
            candidate_plan,
            baseline_plan,
            policy,
            TemporalNumericProfile::StrictSupportV3,
        )
    }

    /// Recover the original SNIPS-v1 numeric job for historical access only.
    /// Start/recompute reject this handle before release or computation.
    pub fn recover_legacy_retained_inputs_readonly<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        policy: ProductInputRetentionPolicyV1,
    ) -> Result<RetainedProductEvaluationInputsV1<A>, ProductInputRetentionErrorV1> {
        self.recover_input_with_profile(
            storage,
            product_plan,
            candidate_plan,
            baseline_plan,
            policy,
            TemporalNumericProfile::LegacySnipsV1,
        )
    }

    /// Recover only the former SNIPS-Q64-v2 numeric job for historical access.
    /// No automatic profile probing, new computation or current qualification.
    pub fn recover_snips_q64_retained_inputs_readonly<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        policy: ProductInputRetentionPolicyV1,
    ) -> Result<RetainedProductEvaluationInputsV1<A>, ProductInputRetentionErrorV1> {
        self.recover_input_with_profile(
            storage,
            product_plan,
            candidate_plan,
            baseline_plan,
            policy,
            TemporalNumericProfile::SnipsQ64V2,
        )
    }

    fn recover_input_with_profile<A: HoldoutAnchorAuthorityV1>(
        &self,
        storage: ProductInputRetentionStorageV1<A>,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        policy: ProductInputRetentionPolicyV1,
        profile: TemporalNumericProfile,
    ) -> Result<RetainedProductEvaluationInputsV1<A>, ProductInputRetentionErrorV1> {
        let job = self.retained_job_digest_for_profile(
            product_plan,
            candidate_plan,
            baseline_plan,
            policy,
            profile,
        )?;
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
                    "missing input authority anchor",
                ))?;
        if acknowledged.head.is_zero() {
            return Err(ProductInputRetentionErrorV1::Binding(
                "input authority anchor",
            ));
        }
        let minimum = ProductInputJournalAnchorV1 {
            sequence,
            head: acknowledged.head,
        };
        let journal =
            FileProductInputJournalV1::recover(file, job, policy.limits.journal()?, minimum)?;
        if journal.anchor() != minimum {
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        Ok(RetainedProductEvaluationInputsV1 {
            journal,
            job,
            policy,
            authority,
            acknowledged,
            poisoned: false,
        })
    }

    /// Fresh consumption only. The successful ACK is followed by Current
    /// real-owner readback before and after the single provider release.
    /// Actual input limits can only be checked after V1 returns its allocated
    /// inputs. A too-large or uncertain release is never retried automatically.
    pub fn start_retained_temporal_comparison<
        P: FinalHoldoutProviderV1,
        A: HoldoutAnchorAuthorityV1,
    >(
        &mut self,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        retained: &mut RetainedProductEvaluationInputsV1<A>,
        provider: &mut P,
    ) -> Result<RetainedProductTemporalEvaluationV1, ProductInputRetentionErrorV1> {
        let job =
            self.retained_job_digest(product_plan, candidate_plan, baseline_plan, retained.policy)?;
        if job != retained.job {
            return Err(ProductInputRetentionErrorV1::Binding("retained input job"));
        }
        retained.ensure_current()?;
        if retained.journal.input_bytes().is_some() {
            return Err(ProductInputRetentionErrorV1::AlreadyStarted);
        }
        if retained.journal.consumption_digest().is_some() {
            return Err(ProductInputRetentionErrorV1::UnknownRelease);
        }
        let manifest = provider
            .manifest_digest()
            .map_err(ProductEvaluationError::from)?;
        if manifest.is_zero() || manifest != product_plan.frozen_plan.final_holdout_digest {
            return Err(ProductInputRetentionErrorV1::Binding(
                "final holdout manifest",
            ));
        }
        let consumed = self
            .holdout
            .consume_for_evaluation(&product_plan.frozen_plan)
            .map_err(ProductEvaluationError::from)?;
        // Prepared + historical consumption is ambiguous: another V1 caller
        // might already have released it. No new release is permitted.
        let Some(consumed) = consumed else {
            return Err(ProductInputRetentionErrorV1::UnknownRelease);
        };
        retained
            .journal
            .mark_release_started(consumed.receipt().record_digest)?;
        retained.acknowledge_append()?;
        let inputs = holdout_release::release_original_holdout(
            &mut self.holdout,
            &product_plan.frozen_plan,
            consumed.receipt(),
            provider,
        )?;
        let bytes = product_input_codec::encode(&inputs, retained.policy.limits.codec())?;
        drop(inputs);
        retained.journal.retain_inputs(bytes)?;
        retained.acknowledge_append()?;
        compute_retained(
            product_plan,
            candidate_plan,
            baseline_plan,
            retained,
            consumed,
            ProductEvaluationInputOriginV1::FreshProvider,
        )
    }

    /// Explicit new work from retained bytes. There is deliberately no provider
    /// parameter and no fallback to V1. The host must still enforce its current
    /// retained-use policy; historical consumption alone creates no such grant.
    pub fn recompute_retained_temporal_comparison<A: HoldoutAnchorAuthorityV1>(
        &mut self,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        retained: &mut RetainedProductEvaluationInputsV1<A>,
    ) -> Result<RetainedProductTemporalEvaluationV1, ProductInputRetentionErrorV1> {
        let job =
            self.retained_job_digest(product_plan, candidate_plan, baseline_plan, retained.policy)?;
        if job != retained.job {
            return Err(ProductInputRetentionErrorV1::Binding("retained input job"));
        }
        retained.ensure_current()?;
        if retained.journal.input_bytes().is_none() {
            return Err(ProductInputRetentionErrorV1::UnknownRelease);
        }
        let consumed = self
            .holdout
            .confirm_consumption(&product_plan.frozen_plan)
            .map_err(ProductEvaluationError::from)?
            .ok_or(ProductInputRetentionErrorV1::Binding(
                "missing original consumption",
            ))?;
        if retained.journal.consumption_digest() != Some(consumed.receipt().record_digest) {
            return Err(ProductInputRetentionErrorV1::Binding(
                "original consumption",
            ));
        }
        compute_retained(
            product_plan,
            candidate_plan,
            baseline_plan,
            retained,
            consumed,
            ProductEvaluationInputOriginV1::RetainedInputs,
        )
    }

    fn retained_job_digest(
        &self,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        policy: ProductInputRetentionPolicyV1,
    ) -> Result<Digest32, ProductInputRetentionErrorV1> {
        self.retained_job_digest_for_profile(
            product_plan,
            candidate_plan,
            baseline_plan,
            policy,
            TemporalNumericProfile::StrictSupportV3,
        )
    }

    fn retained_job_digest_for_profile(
        &self,
        product_plan: &ProductFrozenEvaluationPlanV1,
        candidate_plan: &TemporalEvaluationPlan,
        baseline_plan: &TemporalEvaluationPlan,
        policy: ProductInputRetentionPolicyV1,
        profile: TemporalNumericProfile,
    ) -> Result<Digest32, ProductInputRetentionErrorV1> {
        product_plan.validate_integrity()?;
        let candidate_digest = candidate_plan
            .canonical_digest()
            .map_err(ProductEvaluationError::from)?;
        let baseline_digest = baseline_plan
            .canonical_digest()
            .map_err(ProductEvaluationError::from)?;
        if candidate_digest != product_plan.candidate_temporal_plan_digest
            || baseline_digest != product_plan.baseline_temporal_plan_digest
            || candidate_plan.plan_digest != candidate_digest
            || baseline_plan.plan_digest != baseline_digest
            || candidate_plan.objective_digest != product_plan.frozen_plan.objective_digest
            || baseline_plan.objective_digest != product_plan.frozen_plan.objective_digest
            || policy.source_profile.is_zero()
        {
            return Err(ProductInputRetentionErrorV1::Binding(
                "retained execution plan",
            ));
        }
        policy.limits.journal()?;
        let frozen = crate::closure::encode_holdout_plan(&product_plan.frozen_plan)
            .map_err(ProductEvaluationError::from)?;
        let mut bytes = JOB_DOMAIN.to_vec();
        bytes.extend_from_slice(profile.input_compute_profile());
        for digest in [
            self.holdout.immutable_binding(),
            Digest32::of_bytes(&frozen),
            product_plan.receipt_seal,
            candidate_digest,
            baseline_digest,
            policy.source_profile,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for limit in [
            policy.limits.training_rows,
            policy.limits.evaluation_rows,
            policy.limits.actions_per_row,
            policy.limits.action_cells,
            policy.limits.snapshot_ids,
            policy.limits.future_window_ids,
            policy.limits.encoded_bytes,
        ] {
            let limit =
                u64::try_from(limit).map_err(|_| ProductInputRetentionErrorV1::InvalidPolicy)?;
            bytes.extend_from_slice(&limit.to_be_bytes());
        }
        bytes.extend_from_slice(&policy.limits.max_recorded_compute_attempts.to_be_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }
}

fn compute_retained<A: HoldoutAnchorAuthorityV1>(
    product_plan: &ProductFrozenEvaluationPlanV1,
    candidate_plan: &TemporalEvaluationPlan,
    baseline_plan: &TemporalEvaluationPlan,
    retained: &mut RetainedProductEvaluationInputsV1<A>,
    consumed: ConfirmedHoldoutConsumptionV1,
    origin: ProductEvaluationInputOriginV1,
) -> Result<RetainedProductTemporalEvaluationV1, ProductInputRetentionErrorV1> {
    let bytes = retained
        .journal
        .input_bytes()
        .ok_or(ProductInputRetentionErrorV1::Binding(
            "missing retained inputs",
        ))?;
    let raw_inputs_digest = Digest32::of_bytes(bytes);
    let inputs = product_input_codec::decode(bytes, retained.policy.limits.codec())?;
    let previous_execution = retained.journal.last_success_digest();
    let attempt_id = retained.journal.begin_compute()?;
    retained.acknowledge_append()?;
    let start = Instant::now();
    let result = execution::compute_from_owner_inputs(
        product_plan,
        candidate_plan,
        baseline_plan,
        consumed,
        inputs,
    );
    let compute_ns = u64::try_from(start.elapsed().as_nanos()).unwrap_or(u64::MAX);
    let result = result.and_then(|receipt| {
        if previous_execution.is_some_and(|digest| digest != receipt.execution_digest) {
            Err(ProductEvaluationError::Integrity(
                "retained execution changed",
            ))
        } else {
            Ok(receipt)
        }
    });
    let outcome = match &result {
        Ok(receipt) => ProductComputeOutcomeV1::Success(receipt.execution_digest),
        Err(error) => {
            let mut bytes = b"hepta.intelligence-eval.retained-compute-error.v1\0".to_vec();
            bytes.extend_from_slice(format!("{error:?}").as_bytes());
            ProductComputeOutcomeV1::Failure(Digest32::of_bytes(&bytes))
        }
    };
    // A lost finish ACK withholds even a successful in-memory receipt. Recovery
    // records a later recomputation as new work; it cannot invent this result.
    retained
        .journal
        .finish_compute(attempt_id, outcome, compute_ns)?;
    retained.acknowledge_append()?;
    Ok(RetainedProductTemporalEvaluationV1 {
        receipt: result?,
        raw_inputs_digest,
        attempt_id,
        origin,
        compute_ns,
        input_anchor: retained.anchor(),
    })
}
