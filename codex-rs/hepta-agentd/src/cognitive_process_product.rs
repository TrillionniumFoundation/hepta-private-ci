//! Restore an already completed, authenticated product execution.
//! The current runner never releases a consumed holdout again. A host-pinned
//! execution journal and exact anchor are mandatory; a descriptor cannot mint
//! completion, consume another holdout or decode an opaque qualification.

use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_intelligence_eval as eval;
use codex_hepta_intelligence_eval::FinalHoldoutCasStoreV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::cognitive_process_bootstrap::FileAccess;
use super::cognitive_process_bootstrap::invalid;
use super::cognitive_process_bootstrap::open_bounded_regular;
use super::cognitive_process_product_wire::*;
use super::cognitive_process_wire::Digest;
use crate::AgentdError;

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct PinnedProductFileV1 {
    pub path: PathBuf,
    pub digest: Digest,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ProductReplayDescriptorV1 {
    pub candidate_plan: TemporalEvaluationPlanRaw,
    pub baseline_plan: TemporalEvaluationPlanRaw,
    pub metric_sources: Vec<ProductMetricSourceContractV1Raw>,
    pub context: ProductQualificationContextV1Raw,
    pub released_inputs: PinnedProductFileV1,
    pub holdout_material: PinnedProductFileV1,
    pub qualification_evidence: PinnedProductFileV1,
    /// Older descriptors can be decoded for a precise refusal, but installation
    /// requires an independently retained original completion journal.
    pub execution: Option<ProductExecutionDescriptorV1>,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct ProductExecutionDescriptorV1 {
    pub path: PathBuf,
    pub binding: Digest,
    pub anchor_sequence: u64,
    pub anchor_history_digest: Digest,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct FencedHoldoutDescriptorV1 {
    pub path: PathBuf,
    pub binding: Digest,
    pub fence: HoldoutWriterFenceV1Raw,
    pub anchor: FinalHoldoutCasAnchorV1Raw,
}

#[allow(clippy::too_many_arguments)]
pub(super) fn replay_product_qualification_v1(
    descriptor: ProductReplayDescriptorV1,
    holdout_descriptor: FencedHoldoutDescriptorV1,
    holdout_file: File,
    execution_file: File,
    plan: eval::CrossFoldPlanV1,
    metric_roles: Vec<eval::MetricRoleContractV2>,
    evidence: &eval::SignedEvaluationEvidenceV1,
    timing: &eval::LongitudinalTimeEvidenceV1,
    minimum_window_micros: u64,
    verifier: &LearningEvidenceVerifierV1,
    now: u64,
) -> Result<
    (
        eval::IndependentEvaluationBundleV1,
        eval::ProductQualificationReceiptV1,
    ),
    AgentdError,
> {
    let candidate_plan = descriptor.candidate_plan.into();
    let baseline_plan = descriptor.baseline_plan.into();
    let product_plan = eval::freeze_product_evaluation_plan_v1(
        plan,
        metric_roles,
        descriptor
            .metric_sources
            .into_iter()
            .map(Into::into)
            .collect(),
        &candidate_plan,
        &baseline_plan,
    )
    .map_err(|error| invalid(&format!("cognitive product plan: {error}")))?;
    let anchor: eval::FinalHoldoutCasAnchorV1 = holdout_descriptor.anchor.into();
    let fence: eval::HoldoutWriterFenceV1 = holdout_descriptor.fence.into();
    let binding = holdout_descriptor.binding.into();
    if anchor.record_count == 0 || anchor.state_digest.is_zero() {
        return Err(invalid(
            "cognitive product requires a nonempty acknowledged holdout",
        ));
    }
    let mut store =
        eval::LockedFileFinalHoldoutCasStoreV1::recover(holdout_file, binding, Some(anchor))
            .map_err(|error| invalid(&format!("cognitive product holdout recovery: {error}")))?;
    if store.anchor() != Some(anchor) {
        return Err(invalid(
            "cognitive product holdout has an unwitnessed later tail",
        ));
    }
    let record = store
        .load(binding)
        .map_err(|error| invalid(&format!("cognitive product holdout state: {error}")))?
        .ok_or_else(|| invalid("missing cognitive product holdout state"))?;
    if record.fence != fence
        || !record.journal.records.iter().any(|record| {
            matches!(
                &record.plan,
                eval::HoldoutPlanEnvelopeV2::CrossFold(plan)
                    if plan.as_ref() == &product_plan.frozen_plan
            )
        })
    {
        return Err(invalid(
            "cognitive bootstrap may only replay an exact recorded plan and fence",
        ));
    }
    let parent = holdout_descriptor
        .path
        .parent()
        .ok_or_else(|| invalid("cognitive product holdout has no parent"))?;
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(target_os = "linux")]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(0x20000 | 0x800);
    }
    #[cfg(target_os = "macos")]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(0x100 | 0x4);
    }
    let parent_file = options.open(parent)?;
    let opened_parent = parent_file.metadata()?;
    if !opened_parent.is_dir() || parent.canonicalize()? != parent {
        return Err(invalid("cognitive product holdout parent changed"));
    }
    parent_file.sync_all()?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let named_parent = std::fs::symlink_metadata(parent)?;
        if !named_parent.is_dir()
            || (opened_parent.dev(), opened_parent.ino())
                != (named_parent.dev(), named_parent.ino())
        {
            return Err(invalid("cognitive product holdout parent identity changed"));
        }
    }
    let owner = eval::FencedFinalHoldoutOwnerV1::recover(store, binding, fence)
        .map_err(|error| invalid(&format!("cognitive product owner: {error}")))?;
    let pinned = eval::read_product_qualification_evidence_v1(
        &descriptor.qualification_evidence.path,
        descriptor.qualification_evidence.digest.0,
    )
    .map_err(|error| invalid(&format!("cognitive qualification evidence: {error}")))?;
    let execution = descriptor
        .execution
        .ok_or_else(|| invalid("cognitive product requires an original execution journal"))?;
    if execution.anchor_sequence == 0 || execution.anchor_history_digest.0.is_zero() {
        return Err(invalid(
            "cognitive product requires a nonempty independent execution anchor",
        ));
    }
    let reader = eval::ReadOnlyProductEvaluationExecutionStoreV1::open(
        execution_file,
        execution.binding.0,
        eval::ProductEvaluationExecutionAnchorV1 {
            sequence: execution.anchor_sequence,
            history_digest: execution.anchor_history_digest.0,
        },
    )
    .map_err(|error| invalid(&format!("cognitive product execution readback: {error}")))?;
    let mut executions = PinnedExecutionReadbackV1 { reader };
    // Retain the original host-pinned input custody checks. These bytes are not
    // used to reconstruct an estimator or substitute for a signed completion.
    read_pinned(&descriptor.holdout_material, 4 * 1024 * 1024)
        .map_err(|error| invalid(&format!("cognitive holdout material: {error}")))?;
    if descriptor.holdout_material.digest.0 != product_plan.frozen_plan.final_holdout_digest {
        return Err(invalid(
            "cognitive product holdout manifest differs from its plan",
        ));
    }
    let bytes = read_pinned(&descriptor.released_inputs, 32 * 1024 * 1024)
        .map_err(|error| invalid(&format!("cognitive original inputs: {error}")))?;
    let raw: TemporalComparisonInputsV1Raw = serde_json::from_slice(&bytes)?;
    let mut inputs: eval::TemporalComparisonInputsV1 = raw.into();
    inputs.snapshot_ids.sort_unstable();
    inputs.future_window_ids.sort_unstable();
    let context: eval::ProductQualificationContextV1 = descriptor.context.into();
    let last_observed_micros = std::cell::Cell::new(now);
    let clock = || {
        let sampled = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| eval::ProductProviderErrorV1::Unavailable)?;
        let current = u64::try_from(sampled.as_micros())
            .map_err(|_| eval::ProductProviderErrorV1::Unavailable)?;
        if current < last_observed_micros.get() {
            return Err(eval::ProductProviderErrorV1::Rejected);
        }
        last_observed_micros.set(current);
        Ok(current)
    };
    let request = eval::ProductEvaluationExecutionRequestV1 {
        plan: &product_plan,
        candidate_plan: &candidate_plan,
        baseline_plan: &baseline_plan,
        evaluator: &context.evaluator,
        verifier,
        clock: &clock,
    };
    let mut runner = eval::ProductEvaluationRunnerV1::new(owner);
    let (temporal, original) = runner
        .readback_temporal_comparison_evidence(&request, &mut executions)
        .map_err(|error| invalid(&format!("cognitive product execution replay: {error}")))?;
    if temporal.snapshot_ids != inputs.snapshot_ids
        || temporal.future_window_ids != inputs.future_window_ids
    {
        return Err(invalid(
            "cognitive original input identity differs from completed execution",
        ));
    }
    if runner.holdout_anchor() != anchor || temporal.execution_digest != pinned.execution_digest() {
        return Err(invalid(
            "cognitive product replay changed recorded evaluation",
        ));
    }
    let bundle = runner
        .qualification_bundle(&temporal, &context)
        .map_err(|error| invalid(&format!("cognitive product bundle: {error}")))?;
    let mut sink =
        eval::FileProductQualificationEvidenceSinkV1::new(&descriptor.qualification_evidence.path)
            .map_err(|error| invalid(&format!("cognitive qualification sink: {error}")))?;
    let receipt = runner
        .qualify_and_persist(
            &temporal,
            &context,
            evidence,
            eval::ProductTimingEvidenceV1::SystemLongitudinal {
                timing,
                minimum_window_micros,
            },
            verifier,
            clock().map_err(|error| invalid(&format!("cognitive product clock: {error}")))?,
            &mut sink,
        )
        .map_err(|error| invalid(&format!("cognitive product qualification replay: {error}")))?;
    if receipt.publication_digest != pinned.publication_digest()
        || &receipt.decision != pinned.decision()
    {
        return Err(invalid(
            "cognitive product replay differs from pinned durable qualification",
        ));
    }
    // Re-read the exact physical completion after publication I/O, then apply
    // current host trust/time to both retained evidence and qualification.
    match executions.reader.readback(original.key()) {
        Ok(eval::ProductEvaluationExecutionStateV1::Completed(bytes))
            if bytes == original.original_record() => {}
        _ => {
            return Err(invalid(
                "cognitive original completion changed during qualification",
            ));
        }
    }
    let final_now =
        clock().map_err(|error| invalid(&format!("cognitive product final clock: {error}")))?;
    original
        .revalidate(verifier, final_now)
        .map_err(|error| invalid(&format!("cognitive original execution validity: {error}")))?;
    eval::revalidate_product_qualification_v1(
        &receipt,
        bundle.clone(),
        temporal.product_plan.metric_roles.clone(),
        evidence,
        eval::ProductTimingEvidenceV1::SystemLongitudinal {
            timing,
            minimum_window_micros,
        },
        verifier,
        final_now,
    )
    .map_err(|error| {
        invalid(&format!(
            "cognitive qualification current validity: {error}"
        ))
    })?;
    Ok((bundle, receipt))
}

// Adapt the existing read-only owner to the runner's storage interface. The
// recovery path invokes only readback; writer operations stay rejected.
struct PinnedExecutionReadbackV1 {
    reader: eval::ReadOnlyProductEvaluationExecutionStoreV1,
}

impl eval::ProductEvaluationExecutionStoreV1 for PinnedExecutionReadbackV1 {
    fn claim(
        &mut self,
        _key: &eval::ProductEvaluationExecutionKeyV1,
    ) -> Result<eval::ProductEvaluationExecutionClaimV1, eval::ProductEvaluationExecutionStoreErrorV1>
    {
        Err(eval::ProductEvaluationExecutionStoreErrorV1::Rejected)
    }

    fn complete(
        &mut self,
        _key: &eval::ProductEvaluationExecutionKeyV1,
        _payload: &[u8],
    ) -> Result<(), eval::ProductEvaluationExecutionStoreErrorV1> {
        Err(eval::ProductEvaluationExecutionStoreErrorV1::Rejected)
    }

    fn readback(
        &mut self,
        key: &eval::ProductEvaluationExecutionKeyV1,
    ) -> Result<eval::ProductEvaluationExecutionStateV1, eval::ProductEvaluationExecutionStoreErrorV1>
    {
        self.reader.readback(key)
    }
}

fn read_pinned(
    input: &PinnedProductFileV1,
    maximum: u64,
) -> Result<Vec<u8>, eval::ProductProviderErrorV1> {
    let file = open_bounded_regular(&input.path, maximum, FileAccess::Read)
        .map_err(|_| eval::ProductProviderErrorV1::Unavailable)?;
    let mut bytes = Vec::new();
    file.take(maximum + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| eval::ProductProviderErrorV1::Unavailable)?;
    if bytes.len() as u64 > maximum
        || input.digest.0.is_zero()
        || Digest32::of_bytes(&bytes) != input.digest.0
    {
        return Err(eval::ProductProviderErrorV1::Rejected);
    }
    Ok(bytes)
}

#[cfg(test)]
#[path = "cognitive_process_product_tests.rs"]
mod tests;
