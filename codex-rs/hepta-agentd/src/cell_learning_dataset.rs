//! Convert private live daemon observations into the existing strict learner.
//! The host separately authorizes this bounded encoding and source persistence.
//! No receipt, dataset, label or predefined split grants training authority.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::time::Instant;

use codex_hepta_intuition::CalibratedDispositionV1;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellActionHeadTrainingSpecV1;
use codex_hepta_neuron::CellHeadActionOnlySourceSetV1;
use codex_hepta_neuron::CellHeadActionOnlyStatisticsV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadFitSampleV1;
use codex_hepta_neuron::CellHeadRetentionSampleV1;
use codex_hepta_neuron::CellHeadSourceRetentionGroupV1;
use codex_hepta_neuron::CellHeadUpdateDatasetV1;
use codex_hepta_neuron::CellHeadUpdateLearnerV1;
use codex_hepta_neuron::CellHeadUpdatePlanV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;

use crate::AgentdCellLearningObservationV1;
use crate::CalibratedCellActivationErrorV1;
use crate::CalibratedCellActivationProfileV1;
use crate::CalibratedCellProfileSpecV1;
use crate::CellLearningSampleUseV1;
use crate::PredecisionInputErrorV1;
use crate::descriptive_calibrated_request_from_bytes_v1;

#[derive(Debug, thiserror::Error)]
pub enum CellLearningDatasetErrorV1 {
    #[error("cell learning dataset: {0}")]
    Binding(&'static str),
    #[error("original input: {0}")]
    Input(#[from] PredecisionInputErrorV1),
    #[error("actual activation: {0}")]
    Profile(#[from] CalibratedCellActivationErrorV1),
    #[error("strict numerical learner: {0}")]
    Numerical(String),
    #[error("source encoding: {0}")]
    Encoding(#[from] serde_json::Error),
}

type E = CellLearningDatasetErrorV1;
const RECIPE: &[u8] = b"hepta.agentd.observed-local-policy-action-to-onehot-q24.v1";

/// One finite preassigned batch. Features and labels cannot be supplied as two
/// unrelated public arrays. Original complete input and acknowledgement identity
/// remain in the private source bodies for the actual Memory owner.
pub struct AgentdCellLearningDatasetV1 {
    data: CellHeadUpdateDatasetV1,
    sources: CellHeadActionOnlySourceSetV1,
    retention: Vec<CellHeadSourceRetentionGroupV1>,
    evidence: Vec<(Digest32, Vec<u8>)>,
    preprocessing_elapsed_nanos: u128,
}

impl AgentdCellLearningDatasetV1 {
    pub fn from_observations(
        parent: &CellHeadArtifactV1,
        binding: &CellActionHeadBindingV1,
        scope: CellScopeV1,
        spec: CalibratedCellProfileSpecV1,
        observations: Vec<AgentdCellLearningObservationV1>,
    ) -> Result<Self, E> {
        Self::from_original_sources(parent, binding, scope, spec, observations, BTreeMap::new())
    }

    /// Source-bound PRED distillation. Raw full FP32 tensors, eight-key encoder
    /// identity, original operation prefixes and costs enter CurrentCut Memory
    /// with the same numeric rows. This does not change the target recipe to an
    /// environmental reward or make later learned-head outputs raw PRED inputs.
    pub fn from_semantic_observations(
        parent: &CellHeadArtifactV1,
        binding: &CellActionHeadBindingV1,
        scope: CellScopeV1,
        spec: CalibratedCellProfileSpecV1,
        examples: Vec<crate::AgentdSemanticCellLearningExampleV1>,
    ) -> Result<Self, E> {
        let mut observations = Vec::new();
        let mut semantics = BTreeMap::new();
        for example in examples {
            let (observation, source_digest, source_bytes) = example.into_parts();
            if semantics
                .insert(observation.digest(), (source_digest, source_bytes))
                .is_some()
            {
                return Err(E::Binding("duplicate semantic observation"));
            }
            observations.push(observation);
        }
        Self::from_original_sources(parent, binding, scope, spec, observations, semantics)
    }

    fn from_original_sources(
        parent: &CellHeadArtifactV1,
        binding: &CellActionHeadBindingV1,
        scope: CellScopeV1,
        spec: CalibratedCellProfileSpecV1,
        observations: Vec<AgentdCellLearningObservationV1>,
        mut semantics: BTreeMap<Digest32, (Digest32, Vec<u8>)>,
    ) -> Result<Self, E> {
        let started = Instant::now();
        if !(2..=16).contains(&observations.len()) || scope.principal_digest.is_zero() {
            return Err(E::Binding(
                "2..16 original observations and nonempty scope required",
            ));
        }
        let profile = CalibratedCellActivationProfileV1::new(spec.clone())?;
        if binding.spec.candidate_ids != spec.candidate_ids
            || binding.spec.source_profile_digest != profile.source_profile_digest()
            || binding.spec.source_input_width != 14
            || scope.cell_id != *parent.head().cell_id()
        {
            return Err(E::Binding("actual parent and activation profile"));
        }
        let plan = observations[0].plan_digest();
        if plan.is_zero() {
            return Err(E::Binding("partition must precede observed policy labels"));
        }
        let generation = parent.head().generation();
        let mut encoder = profile.encoder_owner(generation)?;
        let mut next =
            profile.encoder_owner(generation.next().map_err(|e| E::Numerical(e.to_string()))?)?;
        let mut observed = BTreeSet::new();
        let mut inputs = BTreeSet::new();
        let mut training = Vec::new();
        let mut retention = Vec::new();
        let mut evidence = Vec::new();
        for observation in observations {
            if observation.owner().as_str() != scope.agent_id.as_str()
                || observation.plan_digest() != plan
                || !observed.insert(observation.digest())
            {
                return Err(E::Binding(
                    "original owner, common partition or duplicate observation",
                ));
            }
            let usage = observation
                .sample_use()
                .ok_or(E::Binding("unassigned observation"))?;
            let request =
                descriptive_calibrated_request_from_bytes_v1(observation.input().request_bytes())?;
            let activation = profile.encode(&request)?;
            if !inputs.insert(activation.input_digest()) {
                return Err(E::Binding("repeated Q24 input across training/retention"));
            }
            let policy = observation.policy();
            let ProductionDispositionV1::Selected(action) = &policy.decision.decision.disposition
            else {
                return Err(E::Binding(
                    "abstention and slow path have no action imitation target",
                ));
            };
            let label =
                profile.teacher_label(&CalibratedDispositionV1::Selected(action.clone()))?;
            let append = policy
                .learning
                .as_ref()
                .ok_or(E::Binding("original policy acknowledgement"))?;
            let mut source_bytes = serde_json::to_vec(&(
                "hepta.agentd.original-local-policy-example.v1",
                observation.owner().as_str(),
                observation.run_id().as_str(),
                observation.digest().into_array(),
                plan.into_array(),
                format!("{usage:?}"),
                observation.input().request_bytes(),
                observation.input().run_context_bytes(),
                observation.input().anchor().checkpoint_digest.into_array(),
                policy.service_receipt_digest.into_array(),
                policy.decision.authentication_digest.into_array(),
                append.sequence.get(),
                append.event_digest.into_array(),
                append.chain_digest.into_array(),
                action.as_str(),
            ))?;
            if source_bytes.len() > 128 * 1024 {
                return Err(E::Binding("bounded complete source body"));
            }
            let attached = semantics.remove(&observation.digest());
            if attached.is_some() && observation.semantic_source().is_some() {
                return Err(E::Binding("semantic source attached twice"));
            }
            if observation.raw_pred_utilities() == Some(false) {
                return Err(E::Binding(
                    "adopted utility is not raw PRED; explicit source-profile learning required",
                ));
            }
            let original_semantic = observation
                .semantic_source()
                .map(|(digest, bytes)| (digest, bytes.to_vec()));
            if let Some((semantic_digest, semantic_bytes)) = attached.or(original_semantic) {
                if Digest32::of_bytes(&semantic_bytes) != semantic_digest {
                    return Err(E::Binding("original complete semantic source changed"));
                }
                let mut complete = b"hepta.agentd.semantic-policy-distillation-source.v1".to_vec();
                for bytes in [&source_bytes[..], &semantic_bytes[..]] {
                    complete.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
                    complete.extend_from_slice(bytes);
                }
                if complete.len() > 1024 * 1024 {
                    return Err(E::Binding(
                        "complete semantic source exceeds Memory owner limit",
                    ));
                }
                source_bytes = complete;
            }
            let source_digest = Digest32::of_bytes(&source_bytes);
            let row_id = observation.digest();
            let cells = std::slice::from_ref(&scope.cell_id);
            let parent_features = activation.encode_for_cells(&mut encoder, cells)?;
            match usage {
                CellLearningSampleUseV1::Training => training.push(CellHeadFitSampleV1 {
                    row_id,
                    source_digest,
                    features: parent_features,
                    targets_q24: label.to_vec(),
                }),
                CellLearningSampleUseV1::Retention => retention.push(CellHeadRetentionSampleV1 {
                    row_id,
                    source_digest,
                    parent_features,
                    candidate_features: activation.encode_for_cells(&mut next, cells)?,
                    targets_q24: label.to_vec(),
                }),
            }
            evidence.push((source_digest, source_bytes));
        }
        if training.is_empty() || retention.is_empty() {
            return Err(E::Binding(
                "preassigned training and retention must both be observed",
            ));
        }
        let data = CellHeadUpdateDatasetV1 {
            scope,
            source_frontier: Digest32::of_bytes(&serde_json::to_vec(
                &observed.iter().map(|d| d.into_array()).collect::<Vec<_>>(),
            )?),
            source_receipt_digest: Digest32::of_bytes(&serde_json::to_vec(
                &evidence
                    .iter()
                    .map(|(d, _)| d.into_array())
                    .collect::<Vec<_>>(),
            )?),
            credit_profile_digest: Digest32::of_bytes(RECIPE),
            training,
            retention,
        };
        let supervision = CellActionHeadTrainingSpecV1 {
            source_scope: data.scope.clone(),
            route_policy_digest: spec.policy_digest,
            action_semantics_digest: spec.action_semantics_digest,
            target_recipe_digest: Digest32::of_bytes(RECIPE),
        };
        let contribution = CellHeadActionOnlyStatisticsV1::from_samples(
            binding,
            &supervision,
            &data.scope,
            parent,
            &data.training,
        )
        .map_err(|e| E::Numerical(e.to_string()))?;
        let retention = vec![
            CellHeadSourceRetentionGroupV1::from_rows(&contribution, &data.retention)
                .map_err(|e| E::Numerical(e.to_string()))?,
        ];
        let sources = CellHeadActionOnlySourceSetV1::from_contributions(&[contribution])
            .map_err(|e| E::Numerical(e.to_string()))?;
        Ok(Self {
            data,
            sources,
            retention,
            evidence,
            preprocessing_elapsed_nanos: started.elapsed().as_nanos(),
        })
    }

    pub fn data(&self) -> &CellHeadUpdateDatasetV1 {
        &self.data
    }
    pub fn evidence(&self) -> &[(Digest32, Vec<u8>)] {
        &self.evidence
    }
    pub fn preprocessing_elapsed_nanos(&self) -> u128 {
        self.preprocessing_elapsed_nanos
    }

    pub fn learner<'a>(
        &'a self,
        parent: &'a CellHeadArtifactV1,
        binding: &CellActionHeadBindingV1,
        plan: &'a CellHeadUpdatePlanV1,
    ) -> Result<CellHeadUpdateLearnerV1<'a>, E> {
        CellHeadUpdateLearnerV1::new_for_action_only_source_retention(
            binding,
            parent,
            &self.data,
            plan,
            &self.sources,
            &self.retention,
        )
        .map_err(|e| E::Numerical(e.to_string()))
    }
}
