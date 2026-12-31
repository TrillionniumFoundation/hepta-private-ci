//! Read-only execution of exact ranker payloads after the original holdout owner.
//!
//! The estimand is the first item in the existing stable learned order. It is
//! not credit for every item in a context, nor a claim of causal usefulness.
//! The complete action grammar adds reserved abstain to the rankable Memory
//! items. If every item is supported, abstain has zero evaluation probability;
//! a missing Memory cell rejects evaluation instead of inventing a prediction.
//! The source owns independent observations, authorization and retry semantics.
//! This adapter owns neither a writer nor a signer and changes only the two
//! evaluation-policy probability columns passed to the original evaluator.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_intelligence_eval::FinalHoldoutJournalReceiptV1;
use codex_hepta_intelligence_eval::OpeRow;
use codex_hepta_intelligence_eval::ProductArtifactComparisonInputsV1;
use codex_hepta_intelligence_eval::ProductArtifactHoldoutProviderV1;
use codex_hepta_intelligence_eval::ProductArtifactPairV1;
use codex_hepta_intelligence_eval::ProductArtifactPayloadV1;
use codex_hepta_intelligence_eval::ProductProviderErrorV1;
use codex_hepta_intelligence_eval::TemporalComparisonInputsV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use sha2::Digest;
use sha2::Sha256;

use super::cognitive_action_id;
use super::cognitive_sensor_id;
use crate::CognitiveContextItem;

/// The original ordered, admitted context for one independently observed choice.
/// The host must authenticate this association at its existing source boundary.
/// A caller-created value is not an owner receipt or a new permission.
#[derive(Clone, Debug)]
pub struct CognitiveRankEvaluationContextV1 {
    pub decision_id: StableId,
    pub query: String,
    pub items: Vec<CognitiveContextItem>,
}

pub struct CognitiveRankHoldoutInputsV1 {
    pub observations: TemporalComparisonInputsV1,
    pub contexts: Vec<CognitiveRankEvaluationContextV1>,
}

/// Existing independent observation owner. The original fenced holdout runner
/// invokes release only after consumption. Implementations must preserve the
/// real behavior probabilities, outcome evidence, complete candidate set and
/// temporal/cluster identities. They must not substitute training observations.
pub trait CognitiveRankHoldoutSourceV1 {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1>;

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<CognitiveRankHoldoutInputsV1, ProductProviderErrorV1>;
}

/// This implementation cannot be installed as an Agentd product ranker. It only
/// supplies model-derived columns to ProductEvaluationRunnerV1; normal product
/// loading still requires the original independently verified selection token.
pub struct CognitiveRankArtifactHoldoutProviderV1<P> {
    source: P,
    candidate_pin: TabularPayloadPinV1,
    baseline_pin: TabularPayloadPinV1,
    runtime_digest: Digest32,
    contexts_digest: Digest32,
}

/// A named, exact codec/order contract. Runtime identity is pinned separately.
#[must_use]
pub fn cognitive_rank_evaluation_semantics_v1() -> Digest32 {
    Digest32::of_bytes(
        b"hepta.cognitive-rank-evaluation.v1\0query-utf8-sha256\0memory-length-u64be-id-revision-u64be-content-sha256\0descending-q32-stable-input-order\0top-context-choice\0complete-memory-support-required\0complete-grammar-memory-actions-plus-unique-reserved-abstain\0supported-rank-abstain-evaluation-zero",
    )
}

impl<P: CognitiveRankHoldoutSourceV1> CognitiveRankArtifactHoldoutProviderV1<P> {
    pub fn new(
        source: P,
        candidate_pin: TabularPayloadPinV1,
        baseline_pin: TabularPayloadPinV1,
        runtime_digest: Digest32,
        contexts_digest: Digest32,
    ) -> Result<Self, ProductProviderErrorV1> {
        if runtime_digest.is_zero()
            || contexts_digest.is_zero()
            || candidate_pin.objective_digest != baseline_pin.objective_digest
            || candidate_pin.payload_digest.is_zero()
            || baseline_pin.payload_digest.is_zero()
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        Ok(Self {
            source,
            candidate_pin,
            baseline_pin,
            runtime_digest,
            contexts_digest,
        })
    }

    fn model(
        &self,
        artifact: ProductArtifactPayloadV1<'_>,
        pin: &TabularPayloadPinV1,
    ) -> Result<LoadedTabularOperatorV1, ProductProviderErrorV1> {
        let identity = artifact.identity();
        if identity.payload_digest != pin.payload_digest
            || identity.generation != pin.generation
            || identity.runtime_digest != self.runtime_digest
            || identity.adapter_semantics_digest != cognitive_rank_evaluation_semantics_v1()
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        LoadedTabularOperatorV1::from_pinned_payload(artifact.bytes(), pin)
            .map_err(|_| ProductProviderErrorV1::Rejected)
    }
}

impl<P: CognitiveRankHoldoutSourceV1> ProductArtifactHoldoutProviderV1
    for CognitiveRankArtifactHoldoutProviderV1<P>
{
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        let source = self.source.manifest_digest()?;
        if source.is_zero() {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let mut hash = Sha256::new();
        hash.update(b"hepta.cognitive-rank-holdout-manifest.v1\0");
        hash.update(source.as_array());
        hash.update(self.contexts_digest.as_array());
        Ok(Digest32::from_array(hash.finalize().into()))
    }

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        artifacts: ProductArtifactPairV1<'_>,
    ) -> Result<ProductArtifactComparisonInputsV1, ProductProviderErrorV1> {
        // Validate exact immutable bytes before releasing independent data. No
        // fallback model, synthetic scores, receipt minting or side effect runs.
        let candidate = self.model(artifacts.candidate, &self.candidate_pin)?;
        let baseline = self.model(artifacts.baseline, &self.baseline_pin)?;
        let CognitiveRankHoldoutInputsV1 {
            mut observations,
            contexts,
        } = self.source.release_after_consumption(receipt)?;
        if cognitive_rank_context_digest_v1(&contexts)? != self.contexts_digest {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let contexts = checked_contexts(&contexts, &observations)?;
        fill_policy(
            &mut observations.candidate_observations,
            &contexts,
            &candidate,
        )?;
        fill_policy(
            &mut observations.baseline_observations,
            &contexts,
            &baseline,
        )?;
        Ok(ProductArtifactComparisonInputsV1 {
            candidate: artifacts.candidate.identity(),
            baseline: artifacts.baseline.identity(),
            inputs: observations,
        })
    }
}

/// Precommit the exact query, Decision association and ordered complete Memory
/// revision/content action set before the existing holdout owner consumes it.
/// This digest is incorporated into the original frozen holdout manifest. A
/// source cannot substitute a new context after consumption while retaining
/// the original manifest. It remains a claim until the original owner releases
/// its independently authenticated observations.
pub fn cognitive_rank_context_digest_v1(
    contexts: &[CognitiveRankEvaluationContextV1],
) -> Result<Digest32, ProductProviderErrorV1> {
    let mut hash = Sha256::new();
    hash.update(
        b"hepta.cognitive-rank-holdout-contexts.v2\0memory-actions-plus-reserved-abstain\0",
    );
    hash.update(
        u64::try_from(contexts.len())
            .map_err(|_| ProductProviderErrorV1::Rejected)?
            .to_be_bytes(),
    );
    let mut seen = BTreeSet::new();
    for context in contexts {
        if !seen.insert(&context.decision_id)
            || context.items.is_empty()
            || context.items.len() >= 128
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        cognitive_sensor_id(&context.query).map_err(|_| ProductProviderErrorV1::Rejected)?;
        for bytes in [
            context.decision_id.as_str().as_bytes(),
            context.query.as_bytes(),
        ] {
            hash.update(
                u64::try_from(bytes.len())
                    .map_err(|_| ProductProviderErrorV1::Rejected)?
                    .to_be_bytes(),
            );
            hash.update(bytes);
        }
        hash.update(
            u64::try_from(context.items.len() + 1)
                .map_err(|_| ProductProviderErrorV1::Rejected)?
                .to_be_bytes(),
        );
        let mut actions = BTreeSet::new();
        for item in &context.items {
            if Digest32::of_bytes(item.content.as_bytes()).to_string() != item.content_sha256 {
                return Err(ProductProviderErrorV1::Rejected);
            }
            let action = cognitive_action_id(item).map_err(|_| ProductProviderErrorV1::Rejected)?;
            if !actions.insert(action.clone()) {
                return Err(ProductProviderErrorV1::Rejected);
            }
            let bytes = action.as_str().as_bytes();
            hash.update(
                u64::try_from(bytes.len())
                    .map_err(|_| ProductProviderErrorV1::Rejected)?
                    .to_be_bytes(),
            );
            hash.update(bytes);
        }
        // The reserved candidate is part of the frozen complete grammar,
        // although it is not a Memory item and never gets a learned cell here.
        hash.update(7_u64.to_be_bytes());
        hash.update(b"abstain");
    }
    Ok(Digest32::from_array(hash.finalize().into()))
}

struct CheckedContext<'a> {
    context: &'a CognitiveRankEvaluationContextV1,
    sensor: StableId,
    actions: Vec<StableId>,
    rank_actions: Vec<StableId>,
}

fn complete_actions(rank_actions: &[StableId]) -> Result<Vec<StableId>, ProductProviderErrorV1> {
    if rank_actions.is_empty()
        || rank_actions.len() >= 128
        || rank_actions
            .iter()
            .any(|action| action.as_str() == "abstain")
        || rank_actions.iter().collect::<BTreeSet<_>>().len() != rank_actions.len()
    {
        return Err(ProductProviderErrorV1::Rejected);
    }
    let mut actions = rank_actions.to_vec();
    actions.push(StableId::new("abstain").map_err(|_| ProductProviderErrorV1::Rejected)?);
    Ok(actions)
}

fn checked_contexts<'a>(
    contexts: &'a [CognitiveRankEvaluationContextV1],
    observations: &TemporalComparisonInputsV1,
) -> Result<BTreeMap<StableId, CheckedContext<'a>>, ProductProviderErrorV1> {
    if contexts.is_empty()
        || contexts.len() != observations.targets.len()
        || contexts.len() != observations.candidate_observations.len()
        || contexts.len() != observations.baseline_observations.len()
    {
        return Err(ProductProviderErrorV1::Rejected);
    }
    let mut by_decision = BTreeMap::new();
    for context in contexts {
        if context.items.is_empty() || context.items.len() >= 128 {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let sensor =
            cognitive_sensor_id(&context.query).map_err(|_| ProductProviderErrorV1::Rejected)?;
        let rank_actions = context
            .items
            .iter()
            .map(cognitive_action_id)
            .collect::<Result<Vec<_>, _>>()
            .map_err(|_| ProductProviderErrorV1::Rejected)?;
        let actions = complete_actions(&rank_actions)?;
        if actions.iter().collect::<BTreeSet<_>>().len() != actions.len()
            || by_decision
                .insert(
                    context.decision_id.clone(),
                    CheckedContext {
                        context,
                        sensor,
                        actions,
                        rank_actions,
                    },
                )
                .is_some()
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
    }
    let mut seen = BTreeSet::new();
    for target in &observations.targets {
        let context = by_decision
            .get(&target.decision_id)
            .ok_or(ProductProviderErrorV1::Rejected)?;
        if !seen.insert(target.decision_id.clone())
            || !same_actions(&target.actions, &context.actions)
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
    }
    Ok(by_decision)
}

fn same_actions(left: &[StableId], right: &[StableId]) -> bool {
    left.len() == right.len()
        && left.iter().collect::<BTreeSet<_>>().len() == left.len()
        && left.iter().collect::<BTreeSet<_>>() == right.iter().collect::<BTreeSet<_>>()
}

fn fill_policy(
    rows: &mut [OpeRow],
    contexts: &BTreeMap<StableId, CheckedContext<'_>>,
    model: &LoadedTabularOperatorV1,
) -> Result<(), ProductProviderErrorV1> {
    let mut seen = BTreeSet::new();
    for row in rows {
        let context = contexts
            .get(&row.decision_id)
            .ok_or(ProductProviderErrorV1::Rejected)?;
        let observed_actions = row
            .actions
            .iter()
            .map(|action| action.action_id.clone())
            .collect::<Vec<_>>();
        if !seen.insert(row.decision_id.clone())
            || !row.complete_candidates
            || !same_actions(&observed_actions, &context.actions)
            || !context.actions.contains(&row.chosen_action)
            || !row.actions.iter().any(|action| {
                action.action_id == row.chosen_action && action.behavior_probability.raw() > 0
            })
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let mut scores = Vec::with_capacity(context.context.items.len());
        for (index, action) in context.rank_actions.iter().enumerate() {
            let prediction = model
                .predict(&context.sensor, action)
                .map_err(|_| ProductProviderErrorV1::Rejected)?;
            scores.push((index, prediction.value.raw()));
        }
        // Rank only the actual supported Memory cells. The complete grammar
        // also includes abstain, whose evaluation probability is exactly zero
        // for this supported-context route. Missing Memory cells above reject;
        // no payload prediction or nuisance prediction is fabricated for abstain.
        #[cfg(feature = "hia-native")]
        let order = super::learned_order_native::order(&scores)
            .map_err(|_| ProductProviderErrorV1::Rejected)?;
        #[cfg(not(feature = "hia-native"))]
        let order = {
            scores.sort_by(|left, right| right.1.cmp(&left.1).then(left.0.cmp(&right.0)));
            scores
                .into_iter()
                .map(|(index, _)| index)
                .collect::<Vec<_>>()
        };
        let selected = context
            .rank_actions
            .get(*order.first().ok_or(ProductProviderErrorV1::Rejected)?)
            .ok_or(ProductProviderErrorV1::Rejected)?;
        for action in &mut row.actions {
            action.evaluation_probability = if &action.action_id == selected {
                ProbabilityQ32::ONE
            } else {
                ProbabilityQ32::from_raw(0).map_err(|_| ProductProviderErrorV1::Rejected)?
            };
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "cognitive_rank_evaluation_tests.rs"]
mod tests;
