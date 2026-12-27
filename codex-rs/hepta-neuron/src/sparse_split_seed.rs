//! Checked CJ05 genesis: a seed is not a numerical tick or policy receipt.

use super::ELIGIBILITY_L1;
use super::H;
use super::InhibitoryEdge;
use super::Q;
use super::SparseCheckpoint;
use super::SparseConfig;
use super::SparseError;
use crate::CellStateSplitChildV1;
use codex_hepta_types::Digest32;

impl SparseConfig {
    pub(crate) fn validate_partition_child(
        &self,
        child: &Self,
        indices: &[usize],
    ) -> Result<(), SparseError> {
        self.digest()?;
        child.digest()?;
        if child.width != indices.len()
            || self.generation.next().ok() != Some(child.generation)
            || self.normalization_digest != child.normalization_digest
            || self.temporal_decay_q24 != child.temporal_decay_q24
            || self.inhibition_gain_q24 != child.inhibition_gain_q24
            || self.activity_decay_q24 != child.activity_decay_q24
            || self.target_activity_q24 != child.target_activity_q24
            || self.threshold_rate_q24 != child.threshold_rate_q24
            || self.threshold_min_q24 != child.threshold_min_q24
            || self.threshold_max_q24 != child.threshold_max_q24
            || self.eligibility_decay_q24 != child.eligibility_decay_q24
        {
            return Err(SparseError::InvalidConfig);
        }
        let mut mapping = vec![None; self.width];
        for (local, &original) in indices.iter().enumerate() {
            let slot = mapping
                .get_mut(original)
                .ok_or(SparseError::InvalidConfig)?;
            if slot.replace(local).is_some() {
                return Err(SparseError::InvalidConfig);
            }
        }
        let mut edges = Vec::new();
        for edge in &self.inhibition {
            match (mapping[edge.source], mapping[edge.target]) {
                (Some(source), Some(target)) => edges.push(InhibitoryEdge {
                    source,
                    target,
                    weight_q24: edge.weight_q24,
                }),
                (None, None) => {}
                (Some(_), None) | (None, Some(_)) => return Err(SparseError::InvalidConfig),
            }
        }
        if child.inhibition != edges {
            return Err(SparseError::InvalidConfig);
        }
        Ok(())
    }
}

impl SparseCheckpoint {
    /// V1 numerical identity intentionally stays unchanged. Lifecycle records
    /// additionally bind the complete private replay context, including fields
    /// absent from that legacy digest.
    pub(crate) fn split_context_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.cell.split.full-checkpoint.v1".to_vec();
        bytes.extend_from_slice(self.digest.as_array());
        bytes.extend_from_slice(self.body.as_array());
        bytes.extend_from_slice(&self.projection_count.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }

    pub(crate) fn checked_split_seed(
        &self,
        projected: CellStateSplitChildV1,
        config: &SparseConfig,
        body: Digest32,
        input: Digest32,
    ) -> Result<Self, SparseError> {
        let config_digest = config.digest()?;
        if self.calculate_digest() != self.digest
            || !projected.verify_digest()
            || projected.parent_checkpoint_digest != self.digest
            || projected.parent_config_digest != self.config
            || projected.parent_scope != self.scope
            || projected.objective_digest != self.objective
            || projected.body_digest != self.body
            || projected.sequence != self.sequence
            || projected.candidate_generation != config.generation
            || body.is_zero()
            || input.is_zero()
            || [
                &projected.temporal_q24,
                &projected.activation_q24,
                &projected.activity_q24,
                &projected.threshold_q24,
                &projected.eligibility_q24,
            ]
            .iter()
            .any(|values| values.len() != config.width)
            || projected.temporal_q24.iter().any(|v| !(-H..=H).contains(v))
            || projected
                .activation_q24
                .iter()
                .any(|v| !(0..=H).contains(v))
            || projected.activation_q24.iter().filter(|&&v| v != 0).count() > config.top_k
            || projected.activity_q24.iter().any(|v| !(0..=Q).contains(v))
            || projected
                .threshold_q24
                .iter()
                .any(|v| !(config.threshold_min_q24..=config.threshold_max_q24).contains(v))
            || projected
                .eligibility_q24
                .iter()
                .map(|v| i128::from(*v).abs())
                .sum::<i128>()
                > i128::from(ELIGIBILITY_L1)
        {
            return Err(SparseError::InvalidCheckpoint);
        }
        let mut seed = Self {
            config: config_digest,
            scope: projected.child_scope,
            objective: self.objective,
            body,
            projection_count: 0,
            sequence: 0,
            monotonic_micros: self.monotonic_micros,
            predecessor: self.digest,
            input,
            temporal: projected.temporal_q24,
            activation: projected.activation_q24,
            activity: projected.activity_q24,
            threshold: projected.threshold_q24,
            eligibility: projected.eligibility_q24,
            digest: Digest32::ZERO,
        };
        seed.digest = seed.calculate_digest();
        Ok(seed)
    }
}
