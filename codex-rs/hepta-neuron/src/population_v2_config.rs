use std::collections::BTreeSet;

use codex_hepta_types::Digest32;

use super::H;
use super::MAX_POPULATIONS;
use super::MAX_PROJECTION_EDGES;
use super::PopulationSparseConfigV2;
use super::PopulationSparseError;
use super::Q;

impl PopulationSparseConfigV2 {
    /// Length-framed V2 identity. Unframed V2 identities are not accepted on
    /// continuation; their adjacent edge tables could describe different laws
    /// with identical bytes. The durable V1 sparse profile is unchanged.
    pub fn digest(&self) -> Result<Digest32, PopulationSparseError> {
        self.validate()?;
        let mut bytes = b"hepta.neuron.population-sparse-config.q24.v2.length-framed.v1".to_vec();
        bytes.extend_from_slice(self.model_digest.as_array());
        bytes.extend_from_slice(self.normalization_digest.as_array());
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        for value in [
            self.temporal_width,
            self.activation_width,
            self.global_top_k,
        ] {
            bytes.extend_from_slice(
                &u64::try_from(value)
                    .map_err(|_| PopulationSparseError::Arithmetic)?
                    .to_be_bytes(),
            );
        }
        for value in [
            self.temporal_decay_q24,
            self.inhibition_gain_q24,
            self.activity_decay_q24,
            self.target_activity_q24,
            self.threshold_rate_q24,
            self.threshold_min_q24,
            self.threshold_max_q24,
            self.eligibility_decay_q24,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        // All three tables contain triples of 64-bit values. Bind their
        // lengths before any entries so a projection cannot become inhibition
        // (or a population boundary) while retaining its configuration digest.
        for count in [
            self.projection.len(),
            self.inhibition.len(),
            self.populations.len(),
        ] {
            bytes.extend_from_slice(
                &u64::try_from(count)
                    .map_err(|_| PopulationSparseError::Arithmetic)?
                    .to_be_bytes(),
            );
        }
        let mut projections = self.projection.clone();
        projections.sort();
        for edge in projections {
            bytes.extend_from_slice(
                &u64::try_from(edge.source_temporal)
                    .map_err(|_| PopulationSparseError::Arithmetic)?
                    .to_be_bytes(),
            );
            bytes.extend_from_slice(
                &u64::try_from(edge.target_activation)
                    .map_err(|_| PopulationSparseError::Arithmetic)?
                    .to_be_bytes(),
            );
            bytes.extend_from_slice(&edge.weight_q24.to_be_bytes());
        }
        let mut inhibition = self.inhibition.clone();
        inhibition.sort();
        for edge in inhibition {
            bytes.extend_from_slice(
                &u64::try_from(edge.source)
                    .map_err(|_| PopulationSparseError::Arithmetic)?
                    .to_be_bytes(),
            );
            bytes.extend_from_slice(
                &u64::try_from(edge.target)
                    .map_err(|_| PopulationSparseError::Arithmetic)?
                    .to_be_bytes(),
            );
            bytes.extend_from_slice(&edge.weight_q24.to_be_bytes());
        }
        for population in &self.populations {
            for value in [population.start, population.len, population.top_k] {
                bytes.extend_from_slice(
                    &u64::try_from(value)
                        .map_err(|_| PopulationSparseError::Arithmetic)?
                        .to_be_bytes(),
                );
            }
        }
        Ok(Digest32::of_bytes(&bytes))
    }

    fn validate(&self) -> Result<(), PopulationSparseError> {
        if self.model_digest.is_zero()
            || self.normalization_digest.is_zero()
            || !(1..=256).contains(&self.temporal_width)
            || !(5..=512).contains(&self.activation_width)
            || self.global_top_k == 0
            || self.global_top_k > self.activation_width / 5
            || self.global_top_k * 100 < self.activation_width
            || self.projection.is_empty()
            || self.projection.len() > MAX_PROJECTION_EDGES
            || self.inhibition.len() > 4_096
            || self.populations.is_empty()
            || self.populations.len() > MAX_POPULATIONS
            || self.threshold_min_q24 < -H
            || self.threshold_max_q24 > H
            || self.threshold_min_q24 > self.threshold_max_q24
        {
            return Err(PopulationSparseError::InvalidConfig);
        }
        for value in [
            self.temporal_decay_q24,
            self.inhibition_gain_q24,
            self.activity_decay_q24,
            self.target_activity_q24,
            self.threshold_rate_q24,
            self.eligibility_decay_q24,
        ] {
            if !(0..=Q).contains(&value) {
                return Err(PopulationSparseError::InvalidConfig);
            }
        }

        let mut projection_seen = BTreeSet::new();
        let mut target_has_projection = vec![false; self.activation_width];
        for edge in &self.projection {
            if edge.source_temporal >= self.temporal_width
                || edge.target_activation >= self.activation_width
                || !(-Q..=Q).contains(&edge.weight_q24)
                || !projection_seen.insert((edge.target_activation, edge.source_temporal))
            {
                return Err(PopulationSparseError::InvalidConfig);
            }
            target_has_projection[edge.target_activation] = true;
        }
        if target_has_projection.iter().any(|present| !present) {
            return Err(PopulationSparseError::InvalidConfig);
        }

        let mut inhibition_seen = BTreeSet::new();
        let mut row_sums = vec![0_i64; self.activation_width];
        for edge in &self.inhibition {
            if edge.source >= self.activation_width
                || edge.target >= self.activation_width
                || edge.source == edge.target
                || !(0..=Q).contains(&edge.weight_q24)
                || !inhibition_seen.insert((edge.target, edge.source))
            {
                return Err(PopulationSparseError::InvalidConfig);
            }
            row_sums[edge.target] = row_sums[edge.target]
                .checked_add(edge.weight_q24)
                .ok_or(PopulationSparseError::Arithmetic)?;
            if row_sums[edge.target] > Q {
                return Err(PopulationSparseError::InvalidConfig);
            }
        }

        let mut next_start = 0_usize;
        let mut population_budget = 0_usize;
        for population in &self.populations {
            if population.start != next_start
                || population.len == 0
                || population.top_k == 0
                || population.top_k > population.len
            {
                return Err(PopulationSparseError::InvalidConfig);
            }
            next_start = population
                .start
                .checked_add(population.len)
                .ok_or(PopulationSparseError::Arithmetic)?;
            if next_start > self.activation_width {
                return Err(PopulationSparseError::InvalidConfig);
            }
            population_budget = population_budget
                .checked_add(population.top_k)
                .ok_or(PopulationSparseError::Arithmetic)?;
        }
        if next_start != self.activation_width || self.global_top_k > population_budget {
            return Err(PopulationSparseError::InvalidConfig);
        }
        Ok(())
    }
}
