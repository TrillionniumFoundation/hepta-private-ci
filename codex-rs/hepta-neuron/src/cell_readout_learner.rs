//! Closed-form, parent-regularized diagonal Q24 fitting over admitted features.
//! No backpropagation, recurrent update, automatic adoption or payment authority.

use std::collections::BTreeSet;
use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellScopeV1;
use crate::CellUpdateBudgetV1;
use crate::CellUpdateCandidateV1;
use crate::CellUpdateOutcomeV1;
use crate::CellUpdatePortV1;
use crate::CellUpdateRequestV1;
use crate::canonical_shared_encoder_space_digest_v1;
use crate::cell_readout::CellReadoutArtifactV1;
use crate::cell_readout::CellReadoutDatasetV1;
use crate::cell_readout::CellReadoutLineageV1;
use crate::cell_readout::Q;
use crate::cell_readout::encode;
use crate::cell_readout::rounded;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellReadoutFitProfileV1 {
    pub ridge_q24: i64,
    pub maximum_weight_delta_q24: i64,
    pub maximum_retention_delta_q24: i64,
}

impl CellReadoutFitProfileV1 {
    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        if !(1..=8 * Q).contains(&self.ridge_q24)
            || !(0..=16 * Q).contains(&self.maximum_weight_delta_q24)
            || !(0..=128 * Q).contains(&self.maximum_retention_delta_q24)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(Digest32::of_bytes(&encode(&(
            "hepta.cell.diagonal-readout.ridge.v1",
            self,
        ))?))
    }
}

/// One admitted dataset permits one numerical attempt. Exact in-memory replay
/// returns its success or failure without fitting; other requests require a new
/// admission. Requests rejected before fitting may be corrected and retried.
/// The host persists bytes/receipts and owns durable replay and authorization.
/// Replay retains the original fit cost; the host meters replay and outer owner
/// checks separately. The elapsed cap rejects after computation, without interruption.
pub struct CellReadoutLearnerV1 {
    base: CellReadoutArtifactV1,
    data: CellReadoutDatasetV1,
    profile: CellReadoutFitProfileV1,
    cell_id: StableId,
    bundle: Digest32,
    dataset_bytes: u64,
    dataset_digest: Digest32,
    decision: Option<(Digest32, Result<CellUpdateOutcomeV1, CellExecutionError>)>,
    artifact: Option<CellReadoutArtifactV1>,
}

impl CellReadoutLearnerV1 {
    /// Admission validation and capacity normalization run before proposal timing.
    /// The host budgets this construction separately from `propose`.
    pub fn new(
        definition: &CellDefinitionV1,
        mut base: CellReadoutArtifactV1,
        mut data: CellReadoutDatasetV1,
        profile: CellReadoutFitProfileV1,
    ) -> Result<Self, CellExecutionError> {
        definition.semantic_digest()?;
        base.validate()?;
        data.validate(&base)?;
        if data.fit_profile_digest != profile.digest()?.into_array() {
            return Err(CellExecutionError::InvalidInput);
        }
        let runtime = &definition.runtime;
        if runtime.weights_digest != base.digest()?
            || runtime.head_digest != base.digest()?
            || canonical_shared_encoder_space_digest_v1(runtime)
                .map_err(|_| CellExecutionError::IncompatibleBundle)?
                .into_array()
                != base.feature_schema
            || runtime.generation.get() != base.generation
            || runtime.input_feature_dimension != base.weights_q24.len()
            || runtime.state_width != base.weights_q24.len()
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        // Public DTOs may carry arbitrary reserved capacity despite valid lengths.
        base.schema = base.schema.into_boxed_str().into_string();
        compact(&mut base.parameter_ids);
        compact(&mut base.weights_q24);
        for name in &mut base.parameter_ids {
            *name = std::mem::take(name).into_boxed_str().into_string();
        }
        compact(&mut data.samples);
        compact(&mut data.retention_probes);
        for row in &mut data.samples {
            row.sample_id = std::mem::take(&mut row.sample_id)
                .into_boxed_str()
                .into_string();
            compact(&mut row.features_q24);
            compact(&mut row.targets_q24);
        }
        for probe in &mut data.retention_probes {
            probe.sample_id = std::mem::take(&mut probe.sample_id)
                .into_boxed_str()
                .into_string();
            compact(&mut probe.features_q24);
        }
        Ok(Self {
            cell_id: StableId::new(definition.cell_id.as_str())
                .map_err(|_| CellExecutionError::InvalidInput)?,
            bundle: definition.bundle_digest,
            dataset_bytes: data.to_bytes()?.len() as u64,
            dataset_digest: data.digest()?,
            base,
            data,
            profile,
            decision: None,
            artifact: None,
        })
    }

    pub fn candidate_artifact(&self) -> Option<&CellReadoutArtifactV1> {
        self.artifact.as_ref()
    }

    /// Conservative bound for this profile's owned numeric/encoding buffers;
    /// after capacity normalization, including retained decision and fit scratch.
    /// Excludes borrowed caller buffers, construction, allocator overhead and RSS.
    pub fn working_bytes_bound(&self) -> u64 {
        self.dataset_bytes * 8 + 262_144
    }

    fn request_fingerprint(
        &self,
        request: &CellUpdateRequestV1,
    ) -> Result<Digest32, CellExecutionError> {
        if request.trainable_parameters.len() > self.base.parameter_ids.len() {
            return Err(CellExecutionError::InvalidInput);
        }
        // Exhaustive destructuring makes future request fields a compile-time obligation.
        let CellUpdateRequestV1 {
            proposal_id,
            scope:
                CellScopeV1 {
                    agent_id,
                    cell_id,
                    run_id,
                    principal_digest,
                },
            base_bundle_digest,
            source_frontier,
            dataset_digest,
            dataset_bytes,
            credit_profile_digest,
            trainable_mask_digest,
            trainable_parameters,
            from_generation,
            candidate_generation,
            budget:
                CellUpdateBudgetV1 {
                    maximum_dataset_bytes,
                    maximum_steps,
                    maximum_elapsed_micros,
                    maximum_working_bytes,
                },
        } = request;
        Ok(Digest32::of_bytes(&encode(&(
            "hepta.cell.diagonal-readout.request.v1",
            [
                proposal_id.as_str(),
                agent_id.as_str(),
                cell_id.as_str(),
                run_id.as_str(),
            ],
            [
                principal_digest.as_array(),
                base_bundle_digest.as_array(),
                source_frontier.as_array(),
                dataset_digest.as_array(),
                credit_profile_digest.as_array(),
                trainable_mask_digest.as_array(),
            ],
            [
                *dataset_bytes,
                from_generation.get(),
                candidate_generation.get(),
                *maximum_dataset_bytes,
                *maximum_steps,
                *maximum_elapsed_micros,
                *maximum_working_bytes,
            ],
            trainable_parameters
                .iter()
                .map(StableId::as_str)
                .collect::<Vec<_>>(),
        ))?))
    }

    fn steps(&self, trained_width: usize) -> u64 {
        // One training coordinate accumulation, one fitted coordinate, or one
        // probe coordinate evaluation. Both parent and candidate are evaluated.
        ((self.data.samples.len() + 1) * trained_width
            + 2 * self.data.retention_probes.len() * self.base.weights_q24.len()) as u64
    }

    fn check_request(
        &self,
        r: &CellUpdateRequestV1,
    ) -> Result<BTreeSet<String>, CellExecutionError> {
        if r.scope.cell_id != self.cell_id
            || r.scope.principal_digest.is_zero()
            || r.scope.digest().into_array() != self.data.scope_digest
            || r.source_frontier.into_array() != self.data.source_frontier
            || r.base_bundle_digest != self.bundle
            || r.dataset_digest != self.dataset_digest
            || r.dataset_bytes != self.dataset_bytes
            || r.credit_profile_digest.into_array() != self.data.credit_profile_digest
            || r.from_generation.get() != self.base.generation
            || r.from_generation.get().checked_add(/*rhs*/ 1) != Some(r.candidate_generation.get())
            || r.dataset_bytes > r.budget.maximum_dataset_bytes
            || r.budget.maximum_working_bytes < self.working_bytes_bound()
            || r.budget.maximum_elapsed_micros == 0
            || r.trainable_parameters.is_empty()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut allowed = BTreeSet::new();
        let mut bytes = b"hepta.cell.trainable-mask.v1".to_vec();
        for parameter in &r.trainable_parameters {
            if !self
                .base
                .parameter_ids
                .iter()
                .any(|id| id == parameter.as_str())
                || !allowed.insert(parameter.to_string())
            {
                return Err(CellExecutionError::InvalidInput);
            }
            bytes.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
            bytes.extend_from_slice(parameter.as_str().as_bytes());
        }
        let steps = self.steps(allowed.len());
        if Digest32::of_bytes(&bytes) != r.trainable_mask_digest || steps > r.budget.maximum_steps {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(allowed)
    }
}

impl CellReadoutLearnerV1 {
    fn propose_started(
        &mut self,
        request: &CellUpdateRequestV1,
        started: Instant,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        let fingerprint = self.request_fingerprint(request)?;
        if let Some((original, outcome)) = &self.decision {
            return if *original == fingerprint {
                outcome.clone()
            } else {
                Err(CellExecutionError::CommitConflict)
            };
        }
        let allowed = self.check_request(request)?;
        let attempt = (|| {
            let mut candidate = self.base.clone();
            let mut changed = Vec::new();
            let ridge = i128::from(self.profile.ridge_q24) * i128::from(Q);
            for (index, parameter) in self.base.parameter_ids.iter().enumerate() {
                if !allowed.contains(parameter) {
                    continue;
                }
                let mut numerator = ridge * i128::from(self.base.weights_q24[index]);
                let mut denominator = ridge;
                for sample in &self.data.samples {
                    let x = i128::from(sample.features_q24[index]);
                    numerator += x * i128::from(sample.targets_q24[index]) * i128::from(Q);
                    denominator += x * x;
                }
                let weight = rounded(numerator, denominator)?;
                if !(-8 * Q..=8 * Q).contains(&weight)
                    || (weight - self.base.weights_q24[index]).abs()
                        > self.profile.maximum_weight_delta_q24
                {
                    return Err(CellExecutionError::InvalidInput);
                }
                candidate.weights_q24[index] = weight;
                if weight != self.base.weights_q24[index] {
                    changed.push(
                        StableId::new(parameter).map_err(|_| CellExecutionError::InvalidInput)?,
                    );
                }
            }
            // The declared probes constrain only their own outputs, never unknown tasks.
            for probe in &self.data.retention_probes {
                for (before, after) in self
                    .base
                    .evaluate(&probe.features_q24)?
                    .iter()
                    .zip(candidate.evaluate(&probe.features_q24)?)
                {
                    if (*before - after).abs() > self.profile.maximum_retention_delta_q24 {
                        return Err(CellExecutionError::InvalidInput);
                    }
                }
            }
            let artifact = if changed.is_empty() {
                None
            } else {
                candidate.generation = request.candidate_generation.get();
                candidate.lineage = Some(CellReadoutLineageV1 {
                    parent: self.base.digest()?.into_array(),
                    dataset: self.dataset_digest.into_array(),
                    profile: self.profile.digest()?.into_array(),
                    parameter_mask: request.trainable_mask_digest.into_array(),
                });
                Some(candidate)
            };
            let digest = artifact
                .as_ref()
                .map(CellReadoutArtifactV1::digest)
                .transpose()?;
            let mut outcome = match digest {
                None => CellUpdateOutcomeV1::NoUpdate,
                Some(candidate_artifact_digest) => {
                    CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
                        proposal_id: StableId::new(request.proposal_id.as_str())
                            .map_err(|_| CellExecutionError::InvalidInput)?,
                        base_bundle_digest: self.bundle,
                        dataset_digest: self.dataset_digest,
                        credit_profile_digest: request.credit_profile_digest,
                        trainable_mask_digest: request.trainable_mask_digest,
                        candidate_generation: request.candidate_generation,
                        candidate_artifact_digest,
                        changed_parameters: changed,
                        executed_steps: self.steps(allowed.len()),
                        elapsed_micros: 0,
                        peak_working_bytes: self.working_bytes_bound(),
                        authority: AuthorityPosture::DENY_ALL,
                    }))
                }
            };
            let mut cached_outcome = outcome.clone();
            let elapsed_micros = u64::try_from(started.elapsed().as_micros())
                .map_err(|_| CellExecutionError::CapacityExceeded)?;
            if elapsed_micros > request.budget.maximum_elapsed_micros {
                return Err(CellExecutionError::DeadlineExceeded);
            }
            for result in [&mut outcome, &mut cached_outcome] {
                if let CellUpdateOutcomeV1::Candidate(candidate) = result {
                    candidate.elapsed_micros = elapsed_micros;
                }
            }
            self.artifact = artifact;
            Ok((outcome, cached_outcome))
        })();
        match attempt {
            Ok((outcome, cached_outcome)) => {
                self.decision = Some((fingerprint, Ok(cached_outcome)));
                Ok(outcome)
            }
            Err(error) => {
                self.decision = Some((fingerprint, Err(error.clone())));
                Err(error)
            }
        }
    }
}

impl CellUpdatePortV1 for CellReadoutLearnerV1 {
    fn propose(
        &mut self,
        request: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.propose_started(request, Instant::now())
    }
}

fn compact<T>(values: &mut Vec<T>) {
    *values = std::mem::take(values).into_boxed_slice().into_vec();
}

#[cfg(test)]
#[path = "cell_readout_tests.rs"]
mod tests;
