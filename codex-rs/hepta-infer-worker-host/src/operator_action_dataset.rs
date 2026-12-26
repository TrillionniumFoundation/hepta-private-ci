//! One operator's finite, privately paired action dataset; no independent users.

use std::collections::BTreeSet;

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

use super::CalibratedCellActivationProfileV1;
use super::Digest32;
use super::NativeCalibratedActionSampleV1;
use super::OperatorResult;
use super::OperatorSampleUseV1;

const TARGET_RECIPE: &[u8] = b"hepta.operator.live-final-action-to-ordered-onehot-q24.v1";

pub(crate) struct NativeCalibratedDatasetV1 {
    data: CellHeadUpdateDatasetV1,
    sources: CellHeadActionOnlySourceSetV1,
    retention_groups: Vec<CellHeadSourceRetentionGroupV1>,
    evidence: Vec<(Digest32, Vec<u8>)>,
}

impl NativeCalibratedDatasetV1 {
    /// Construction is separately authorized preprocessing, outside fit timing.
    /// The samples already carry their fixed Training/Retention assignment.
    pub(crate) fn new(
        parent: &CellHeadArtifactV1,
        binding: &CellActionHeadBindingV1,
        scope: CellScopeV1,
        samples: Vec<NativeCalibratedActionSampleV1>,
    ) -> OperatorResult<Self> {
        if !(2..=16).contains(&samples.len()) || scope.principal_digest.is_zero() {
            return Err("operator dataset must contain 2..16 bounded private samples".into());
        }
        let spec = samples[0].profile_spec.clone();
        let profile = CalibratedCellActivationProfileV1::new(spec.clone())?;
        if binding.spec.candidate_ids != spec.candidate_ids
            || binding.spec.source_profile_digest != profile.source_profile_digest()
            || binding.spec.source_input_width != 14
            || scope.cell_id != *parent.head().cell_id()
        {
            return Err("actual parent action binding differs from the sample profile".into());
        }
        let mut encoder = profile.encoder_owner(parent.head().generation())?;
        let mut next_encoder = profile.encoder_owner(parent.head().generation().next()?)?;
        let mut observed = BTreeSet::new();
        let mut inputs = BTreeSet::new();
        let mut training = Vec::new();
        let mut retention = Vec::new();
        let mut evidence = Vec::new();
        let mut ordered_sources = Vec::new();
        for sample in samples {
            let native = sample.choice.native_turn();
            if sample.profile_spec != spec
                || native.owner().as_str() != scope.agent_id.as_str()
                || sample.activation.source_profile_digest() != profile.source_profile_digest()
                || !observed.insert(native.digest().into_array())
                || !inputs.insert(sample.activation.input_digest().into_array())
            {
                return Err(
                    "changed profile/owner or repeated capture/Q24 input in dataset".into(),
                );
            }
            let row_id = Digest32::of_parts(&[
                b"hepta.operator.native-calibrated-row.v1",
                native.digest().as_array(),
            ]);
            let cells = std::slice::from_ref(&scope.cell_id);
            let parent_features = sample.activation.encode_for_cells(&mut encoder, cells)?;
            match sample.usage {
                OperatorSampleUseV1::Training => training.push(CellHeadFitSampleV1 {
                    row_id,
                    source_digest: sample.source_digest,
                    features: parent_features,
                    targets_q24: sample.label.to_vec(),
                }),
                OperatorSampleUseV1::Retention => retention.push(CellHeadRetentionSampleV1 {
                    row_id,
                    source_digest: sample.source_digest,
                    parent_features,
                    candidate_features: sample
                        .activation
                        .encode_for_cells(&mut next_encoder, cells)?,
                    targets_q24: sample.label.to_vec(),
                }),
            }
            ordered_sources.push((sample.usage.as_str(), sample.source_digest.into_array()));
            evidence.push((sample.source_digest, sample.source_bytes));
        }
        if training.is_empty() || retention.is_empty() {
            return Err("both preassigned training and retention observations are required".into());
        }
        // A finite captured-source commitment, not an authority or users count.
        let source_frontier = Digest32::of_bytes(&serde_json::to_vec(&(
            "hepta.operator.native-capture-set.v1",
            observed,
        ))?);
        let source_receipt_digest = Digest32::of_bytes(&serde_json::to_vec(&(
            "hepta.operator.native-paired-source-set.v1",
            ordered_sources,
        ))?);
        let data = CellHeadUpdateDatasetV1 {
            scope,
            source_frontier,
            source_receipt_digest,
            credit_profile_digest: Digest32::of_bytes(TARGET_RECIPE),
            training,
            retention,
        };
        let supervision = CellActionHeadTrainingSpecV1 {
            source_scope: data.scope.clone(),
            route_policy_digest: spec.policy_digest,
            action_semantics_digest: spec.action_semantics_digest,
            target_recipe_digest: Digest32::of_bytes(TARGET_RECIPE),
        };
        let contribution = CellHeadActionOnlyStatisticsV1::from_samples(
            binding,
            &supervision,
            &data.scope,
            parent,
            &data.training,
        )?;
        let group = CellHeadSourceRetentionGroupV1::from_rows(&contribution, &data.retention)?;
        let sources = CellHeadActionOnlySourceSetV1::from_contributions(&[contribution])?;
        Ok(Self {
            data,
            sources,
            retention_groups: vec![group],
            evidence,
        })
    }

    pub(crate) fn data(&self) -> &CellHeadUpdateDatasetV1 {
        &self.data
    }

    /// Exact private source bodies for the real Memory owner; never publish these
    /// user/provider traces as repository qualification or generic telemetry.
    pub(crate) fn evidence(&self) -> &[(Digest32, Vec<u8>)] {
        &self.evidence
    }

    pub(crate) fn learner<'a>(
        &'a self,
        parent: &'a CellHeadArtifactV1,
        binding: &CellActionHeadBindingV1,
        plan: &'a CellHeadUpdatePlanV1,
    ) -> OperatorResult<CellHeadUpdateLearnerV1<'a>> {
        Ok(
            CellHeadUpdateLearnerV1::new_for_action_only_source_retention(
                binding,
                parent,
                &self.data,
                plan,
                &self.sources,
                &self.retention_groups,
            )?,
        )
    }
}
