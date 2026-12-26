//! Test-only Parameters adapter for the original fenced evaluation runner.
//! Independent observations are released once; only policy columns are filled
//! by executing the exact candidate and baseline calibration payloads.
use super::artifacts::EvaluationArtifact;
use crate::CognitiveRankArtifactHoldoutProviderV1;
use crate::CognitiveRankEvaluationContextV1;
use crate::CognitiveRankHoldoutInputsV1;
use crate::CognitiveRankHoldoutSourceV1;
use crate::MemoryContextValueCalibrationPinV1;
use crate::MemoryContextValueCalibrationV1;
use crate::cognitive_action_id;
use crate::cognitive_rank_context_digest_v1;
use crate::cognitive_sensor_id;
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_intelligence_eval::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use sha2::Digest;
use sha2::Sha256;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

pub(super) enum EvaluationProvider<P> {
    Raw(Box<CognitiveRankArtifactHoldoutProviderV1<P>>),
    Calibrated(Box<CalibrationProvider<P>>),
}

impl<P: CognitiveRankHoldoutSourceV1> EvaluationProvider<P> {
    pub(super) fn new(
        source: P,
        candidate: EvaluationArtifact,
        baseline: EvaluationArtifact,
        runtime_digest: Digest32,
        contexts_digest: Digest32,
    ) -> Result<Self, ProductProviderErrorV1> {
        match (candidate.calibration.clone(), baseline.calibration.clone()) {
            (None, None) => Ok(Self::Raw(Box::new(
                CognitiveRankArtifactHoldoutProviderV1::new(
                    source,
                    candidate.raw_pin,
                    baseline.raw_pin,
                    runtime_digest,
                    contexts_digest,
                )?,
            ))),
            (Some(candidate_pin), Some(baseline_pin))
                if !runtime_digest.is_zero()
                    && !contexts_digest.is_zero()
                    && candidate_pin.task_digest == baseline_pin.task_digest
                    && candidate_pin.objective_protocol_digest
                        == baseline_pin.objective_protocol_digest
                    && candidate_pin.model_pin == baseline_pin.model_pin
                    && candidate_pin.model_artifact_id == baseline_pin.model_artifact_id
                    && candidate_pin.value_profile_digest == baseline_pin.value_profile_digest =>
            {
                Ok(Self::Calibrated(Box::new(CalibrationProvider {
                    source,
                    candidate,
                    baseline,
                    runtime_digest,
                    contexts_digest,
                })))
            }
            _ => Err(ProductProviderErrorV1::Rejected),
        }
    }
}

impl<P: CognitiveRankHoldoutSourceV1> ProductArtifactHoldoutProviderV1 for EvaluationProvider<P> {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        match self {
            Self::Raw(provider) => provider.manifest_digest(),
            Self::Calibrated(provider) => provider.manifest_digest(),
        }
    }
    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        artifacts: ProductArtifactPairV1<'_>,
    ) -> Result<ProductArtifactComparisonInputsV1, ProductProviderErrorV1> {
        match self {
            Self::Raw(provider) => provider.release_after_consumption(receipt, artifacts),
            Self::Calibrated(provider) => provider.release_after_consumption(receipt, artifacts),
        }
    }
}

pub(super) struct CalibrationProvider<P> {
    source: P,
    candidate: EvaluationArtifact,
    baseline: EvaluationArtifact,
    runtime_digest: Digest32,
    contexts_digest: Digest32,
}

struct CalibrationPolicy {
    model: LoadedTabularOperatorV1,
    bytes: Vec<u8>,
    pin: MemoryContextValueCalibrationPinV1,
}

impl<P: CognitiveRankHoldoutSourceV1> CalibrationProvider<P> {
    fn policy(
        &self,
        supplied: ProductArtifactPayloadV1<'_>,
        expected: &EvaluationArtifact,
    ) -> Result<CalibrationPolicy, ProductProviderErrorV1> {
        let pin = expected
            .calibration
            .as_ref()
            .ok_or(ProductProviderErrorV1::Rejected)?;
        let identity = supplied.identity();
        if supplied.bytes() != expected.bytes.as_slice()
            || identity.payload_digest != pin.payload_digest
            || identity.generation != pin.generation
            || identity.runtime_digest != self.runtime_digest
            || identity.adapter_semantics_digest != expected.semantics()
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        Ok(CalibrationPolicy {
            model: LoadedTabularOperatorV1::from_pinned_payload(
                &expected.raw_bytes,
                &expected.raw_pin,
            )
            .map_err(|_| ProductProviderErrorV1::Rejected)?,
            bytes: supplied.bytes().to_vec(),
            pin: pin.clone(),
        })
    }
}

impl<P: CognitiveRankHoldoutSourceV1> ProductArtifactHoldoutProviderV1 for CalibrationProvider<P> {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        let source = self.source.manifest_digest()?;
        if source.is_zero() {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let mut hash = Sha256::new();
        hash.update(b"qualification.canonical-memory-calibration-holdout.v1\0");
        hash.update(source.as_array());
        hash.update(self.contexts_digest.as_array());
        Ok(Digest32::from_array(hash.finalize().into()))
    }
    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        artifacts: ProductArtifactPairV1<'_>,
    ) -> Result<ProductArtifactComparisonInputsV1, ProductProviderErrorV1> {
        let candidate = self.policy(artifacts.candidate, &self.candidate)?;
        let baseline = self.policy(artifacts.baseline, &self.baseline)?;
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
    model: &CalibrationPolicy,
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
        let predictions = context
            .rank_actions
            .iter()
            .map(|action| {
                model
                    .model
                    .predict(&context.sensor, action)
                    .map_err(|_| ProductProviderErrorV1::Rejected)
            })
            .collect::<Result<Vec<_>, _>>()?;
        let values = MemoryContextValueCalibrationV1::evaluate_candidate_bytes(
            &model.bytes,
            &model.pin,
            &predictions,
        )
        .map_err(|_| ProductProviderErrorV1::Rejected)?;
        if values.len() != context.context.items.len() {
            return Err(ProductProviderErrorV1::Rejected);
        }
        let scores = values
            .iter()
            .enumerate()
            .map(|(index, value)| (index, value.raw()))
            .collect::<Vec<_>>();
        // Rank only the actual supported Memory cells. The complete grammar
        // also includes abstain, whose evaluation probability is exactly zero
        // for this supported-context route. Missing Memory cells above reject;
        // no payload prediction or nuisance prediction is fabricated for abstain.
        #[cfg(feature = "hia-native")]
        let order = crate::cognitive_ranker::order_cognitive_scores(&scores)
            .map_err(|_| ProductProviderErrorV1::Rejected)?;
        #[cfg(not(feature = "hia-native"))]
        let order = {
            let mut scores = scores;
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
