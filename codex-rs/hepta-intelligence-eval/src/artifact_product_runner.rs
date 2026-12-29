//! Exact policy-payload binding around the existing product evaluation owner.
//!
//! Hashes identify immutable borrowed bytes, not executed inference. The trusted
//! host adapter owns model decoding, execution, source-use authorization and
//! resource budgets. Outcome-model fitting, holdout consumption, signatures and
//! publication remain the original product runner's responsibilities.

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::CrossFoldPlanV1;
use crate::FinalHoldoutCasStoreV1;
use crate::FinalHoldoutJournalReceiptV1;
use crate::FinalHoldoutProviderV1;
use crate::MetricRoleContractV2;
use crate::ProductEvaluationError;
use crate::ProductEvaluationRunnerV1;
use crate::ProductFrozenEvaluationPlanV1;
use crate::ProductMetricSourceContractV1;
use crate::ProductProviderErrorV1;
use crate::ProductTemporalEvaluationReceiptV1;
use crate::TemporalComparisonInputsV1;
use crate::TemporalEvaluationPlan;
use crate::freeze_product_evaluation_plan_v1;

// Matches the downstream evaluated-shadow candidate byte envelope. Larger
// checkpoints require a separately qualified bounded loading protocol.
const MAX_ARTIFACT_BYTES: usize = 16 * 1024 * 1024;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductArtifactIdentityV1 {
    pub payload_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub generation: Generation,
    pub runtime_digest: Digest32,
    pub adapter_semantics_digest: Digest32,
}

/// An at-most-16-MiB immutable slice and its computed identity. Retaining this
/// borrow prevents safe Rust from replacing the hashed bytes before execution.
/// Runtime and adapter digests are host assertions, not execution attestations.
#[derive(Clone, Copy, Debug)]
pub struct ProductArtifactPayloadV1<'a> {
    bytes: &'a [u8],
    identity: ProductArtifactIdentityV1,
}

impl<'a> ProductArtifactPayloadV1<'a> {
    pub fn new(
        bytes: &'a [u8],
        generation: Generation,
        runtime_digest: Digest32,
        adapter_semantics_digest: Digest32,
    ) -> Result<Self, ProductEvaluationError> {
        if bytes.is_empty()
            || bytes.len() > MAX_ARTIFACT_BYTES
            || runtime_digest.is_zero()
            || adapter_semantics_digest.is_zero()
        {
            return Err(ProductEvaluationError::Binding(
                "artifact payload bounds or semantics",
            ));
        }
        Ok(Self {
            bytes,
            identity: ProductArtifactIdentityV1 {
                payload_digest: Digest32::of_bytes(bytes),
                encoded_size_bytes: bytes.len() as u64,
                generation,
                runtime_digest,
                adapter_semantics_digest,
            },
        })
    }

    #[must_use]
    pub const fn bytes(self) -> &'a [u8] {
        self.bytes
    }

    #[must_use]
    pub const fn identity(self) -> ProductArtifactIdentityV1 {
        self.identity
    }
}

#[derive(Clone, Copy, Debug)]
pub struct ProductArtifactPairV1<'a> {
    pub candidate: ProductArtifactPayloadV1<'a>,
    pub baseline: ProductArtifactPayloadV1<'a>,
}

/// Additional immutable bindings in the original plan's estimand. Candidate
/// names remain the original CrossFoldPlan IDs; this is not an artifact owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductArtifactEvaluationPlanV1 {
    product: ProductFrozenEvaluationPlanV1,
    candidate: ProductArtifactIdentityV1,
    baseline: ProductArtifactIdentityV1,
}

impl ProductArtifactEvaluationPlanV1 {
    #[must_use]
    pub const fn product_plan(&self) -> &ProductFrozenEvaluationPlanV1 {
        &self.product
    }

    #[must_use]
    pub const fn candidate_identity(&self) -> ProductArtifactIdentityV1 {
        self.candidate
    }

    #[must_use]
    pub const fn baseline_identity(&self) -> ProductArtifactIdentityV1 {
        self.baseline
    }
}

/// Freeze both ordered policy payloads before releasing evaluation observations.
/// The existing product plan additionally binds nuisance-model temporal plans.
/// This function does not authenticate native artifact IDs, current registry
/// eligibility, model semantics, source grants or independent data origin.
pub fn freeze_product_artifact_evaluation_plan_v1(
    mut plan: CrossFoldPlanV1,
    metric_roles: Vec<MetricRoleContractV2>,
    metric_sources: Vec<ProductMetricSourceContractV1>,
    candidate_temporal: &TemporalEvaluationPlan,
    baseline_temporal: &TemporalEvaluationPlan,
    artifacts: ProductArtifactPairV1<'_>,
) -> Result<ProductArtifactEvaluationPlanV1, ProductEvaluationError> {
    if plan.estimand_digest.is_zero() {
        return Err(ProductEvaluationError::Binding("artifact base estimand"));
    }
    let candidate = artifacts.candidate.identity();
    let baseline = artifacts.baseline.identity();
    let mut bytes = b"hepta.product-evaluation.policy-artifacts.v1\0".to_vec();
    bytes.extend_from_slice(plan.estimand_digest.as_array());
    // IDs have u32 length prefixes. All remaining fields have fixed widths;
    // explicit role tags and order distinguish candidate from baseline.
    crate::push_id(&mut bytes, &plan.candidate_id);
    crate::push_id(&mut bytes, &plan.baseline_id);
    for (role, artifact) in [(0_u8, candidate), (1_u8, baseline)] {
        bytes.push(role);
        bytes.extend_from_slice(artifact.payload_digest.as_array());
        bytes.extend_from_slice(&artifact.encoded_size_bytes.to_be_bytes());
        bytes.extend_from_slice(&artifact.generation.get().to_be_bytes());
        bytes.extend_from_slice(artifact.runtime_digest.as_array());
        bytes.extend_from_slice(artifact.adapter_semantics_digest.as_array());
    }
    plan.estimand_digest = Digest32::of_bytes(&bytes);
    Ok(ProductArtifactEvaluationPlanV1 {
        product: freeze_product_evaluation_plan_v1(
            plan,
            metric_roles,
            metric_sources,
            candidate_temporal,
            baseline_temporal,
        )?,
        candidate,
        baseline,
    })
}

pub struct ProductArtifactComparisonInputsV1 {
    pub candidate: ProductArtifactIdentityV1,
    pub baseline: ProductArtifactIdentityV1,
    pub inputs: TemporalComparisonInputsV1,
}

/// Trusted host boundary for policy execution after authoritative consumption.
/// Implementations must derive each policy's evaluation propensities using the
/// supplied bytes and declared runtime/adapter semantics, preserve independently
/// observed behavior/outcomes, and report the identities actually used. Hash
/// agreement cannot prove this behavior. Existing inference owners must enforce
/// their budgets and source grants; this synchronous adapter cannot interrupt IO.
/// Exact-plan retries may call this provider again under the original
/// IdempotentReplay contract. The adapter's execution owner must define random
/// seeds, tool/environment state and retry behavior; this interface promises
/// neither exactly-once inference nor independent observations on replay.
pub trait ProductArtifactHoldoutProviderV1 {
    /// Identify the held-out cohort without exposing its observations.
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1>;

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        artifacts: ProductArtifactPairV1<'_>,
    ) -> Result<ProductArtifactComparisonInputsV1, ProductProviderErrorV1>;
}

struct BoundProvider<'a, 'b, P> {
    host: &'a mut P,
    artifacts: ProductArtifactPairV1<'b>,
}

impl<P: ProductArtifactHoldoutProviderV1> FinalHoldoutProviderV1 for BoundProvider<'_, '_, P> {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        self.host.manifest_digest()
    }

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        let response = self
            .host
            .release_after_consumption(receipt, self.artifacts)?;
        if response.candidate != self.artifacts.candidate.identity()
            || response.baseline != self.artifacts.baseline.identity()
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        Ok(response.inputs)
    }
}

impl<S: FinalHoldoutCasStoreV1> ProductEvaluationRunnerV1<S> {
    /// Compare exact policy artifacts through the existing fenced owner and
    /// estimator. Preflight failures consume nothing. Adapter failures after
    /// consumption retain the CAS anchor and return no evaluation receipt.
    /// The original exact-plan IdempotentReplay path may invoke the adapter again.
    /// Successful receipts follow the original qualification/signature/sink path;
    /// TemporalEvaluationReceipt.model_digest retains its nuisance-model meaning.
    pub fn evaluate_artifact_temporal_comparison<P: ProductArtifactHoldoutProviderV1>(
        &mut self,
        plan: &ProductArtifactEvaluationPlanV1,
        candidate_temporal: &TemporalEvaluationPlan,
        baseline_temporal: &TemporalEvaluationPlan,
        artifacts: ProductArtifactPairV1<'_>,
        provider: &mut P,
    ) -> Result<ProductTemporalEvaluationReceiptV1, ProductEvaluationError> {
        if artifacts.candidate.identity() != plan.candidate
            || artifacts.baseline.identity() != plan.baseline
        {
            return Err(ProductEvaluationError::Binding(
                "artifact execution identity",
            ));
        }
        self.evaluate_temporal_comparison(
            &plan.product,
            candidate_temporal,
            baseline_temporal,
            &mut BoundProvider {
                host: provider,
                artifacts,
            },
        )
    }
}

impl<S: crate::FinalHoldoutCurrentStoreV1> ProductEvaluationRunnerV1<S> {
    /// Opt-in original-result recovery with the same actual immutable artifact
    /// checks. Recovery invokes no host method and grants no source permission.
    #[allow(clippy::too_many_arguments)]
    pub fn evaluate_artifact_temporal_comparison_recoverable_v1<
        P: ProductArtifactHoldoutProviderV1,
    >(
        &mut self,
        plan: &ProductArtifactEvaluationPlanV1,
        candidate_temporal: &TemporalEvaluationPlan,
        baseline_temporal: &TemporalEvaluationPlan,
        artifacts: ProductArtifactPairV1<'_>,
        policy: &crate::ProductOriginalResultPolicyV1,
        original: &mut crate::LockedFileProductOriginalResultV1,
        provider: &mut P,
    ) -> Result<
        crate::ProductRecoverableTemporalReceiptV1,
        crate::ProductRecoverableEvaluationErrorV1,
    > {
        if artifacts.candidate.identity() != plan.candidate
            || artifacts.baseline.identity() != plan.baseline
        {
            return Err(ProductEvaluationError::Binding("artifact execution identity").into());
        }
        self.evaluate_temporal_comparison_recoverable_v1(
            &plan.product,
            candidate_temporal,
            baseline_temporal,
            policy,
            original,
            &mut BoundProvider {
                host: provider,
                artifacts,
            },
        )
    }
}
