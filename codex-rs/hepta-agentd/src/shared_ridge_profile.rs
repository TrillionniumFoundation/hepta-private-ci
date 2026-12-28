//! Fixed, untrained numeric-observation semantics for the first Replay ridge hop.
//! The labels are authenticated Decision choices, not rewards or a full teacher trace.

use std::collections::BTreeSet;

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningContractV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::ridge_objective_digest_v1;
use codex_hepta_neuron::ridge_prior_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::SharedRidgeCellErrorV1;

pub const SHARED_RIDGE_OBSERVATION_SCHEMA_V1: &str = "hepta.numeric-observation.ridge.v1";

/// A fixed identity encoder and zero initial readout. Every feature and action
/// position is named. No previously trained encoder or readout is admitted here.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NumericObservationRidgeProfileV1 {
    cell_id: StableId,
    feature_ids: Vec<StableId>,
    action_ids: Vec<StableId>,
    regularization_q24: u64,
}

impl NumericObservationRidgeProfileV1 {
    pub fn new(
        cell_id: StableId,
        feature_ids: Vec<StableId>,
        action_ids: Vec<StableId>,
        regularization_q24: u64,
    ) -> Result<Self, SharedRidgeCellErrorV1> {
        if !(1..=64).contains(&feature_ids.len())
            || !(1..=16).contains(&action_ids.len())
            || feature_ids.iter().collect::<BTreeSet<_>>().len() != feature_ids.len()
            || action_ids.iter().collect::<BTreeSet<_>>().len() != action_ids.len()
        {
            return Err(SharedRidgeCellErrorV1::Binding("profile schema"));
        }
        ridge_objective_digest_v1(regularization_q24)?;
        Ok(Self {
            cell_id,
            feature_ids,
            action_ids,
            regularization_q24,
        })
    }

    pub fn cell_id(&self) -> &StableId {
        &self.cell_id
    }

    pub fn feature_ids(&self) -> &[StableId] {
        &self.feature_ids
    }

    pub fn action_ids(&self) -> &[StableId] {
        &self.action_ids
    }

    pub fn regularization_q24(&self) -> u64 {
        self.regularization_q24
    }

    pub fn feature_schema_digest(&self) -> Digest32 {
        named_positions_digest(b"hepta.numeric-observation.features.v1", &self.feature_ids)
    }

    pub(crate) fn action_schema_digest(&self) -> Digest32 {
        named_positions_digest(b"hepta.numeric-observation.actions.v1", &self.action_ids)
    }

    /// Cells with the same ordered input semantics share this identity encoder,
    /// even when their output action spaces differ. Actions bind the readout
    /// contract and Replay target below, not the shared feature computation.
    pub fn encoder_digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.numeric-observation.identity-encoder.v1",
            self.feature_schema_digest().as_array(),
            self.normalization_digest().as_array(),
        ])
    }

    pub fn normalization_digest(&self) -> Digest32 {
        Digest32::of_bytes(b"hepta.numeric-observation.identity-q24.v1")
    }

    /// Exact Memory Replay target for this Cell's action weights and bias. The
    /// fixed prior binds the Cell ID and identity encoder. Ordered feature and
    /// action schemas, normalization and regularization are explicit; two action
    /// spaces can have identical zero prior bytes without sharing a grant target.
    /// The ASCII scope is shorter than Memory's existing 128-byte limit.
    pub fn parameter_scope(&self) -> Result<String, SharedRidgeCellErrorV1> {
        let prior = self.prior_head()?;
        let target = Digest32::of_parts(&[
            b"hepta.shared-ridge.action-weights-and-bias-target.v1",
            prior.head_digest().as_array(),
            self.feature_schema_digest().as_array(),
            self.action_schema_digest().as_array(),
            self.normalization_digest().as_array(),
            &self.regularization_q24.to_be_bytes(),
        ]);
        Ok(format!("hepta.ridge.action-head.v1:{target}"))
    }

    /// Construct the actual first-generation bytes. Manifest flags alone never
    /// establish this boundary. Auxiliary outputs are fixed zeros, not calibrated.
    pub fn prior_head(&self) -> Result<CellHeadV1, SharedRidgeCellErrorV1> {
        let generation = Generation::new(/*value*/ 1)
            .map_err(|_| SharedRidgeCellErrorV1::Binding("initial generation"))?;
        let width = self.feature_ids.len();
        let actions = self.action_ids.len();
        let weights = vec![0; width * (actions + 2)];
        let bias = vec![0; actions + 2];
        let digest = canonical_cell_head_digest_v1(
            &self.cell_id,
            generation,
            self.encoder_digest(),
            width,
            actions,
            &weights,
            &bias,
            /*abstain_threshold_q24*/ 0,
        );
        Ok(CellHeadV1::new(
            self.cell_id.clone(),
            generation,
            self.encoder_digest(),
            digest,
            width,
            actions,
            weights,
            bias,
            /*abstain_threshold_q24*/ 0,
        )?)
    }

    pub(crate) fn contract(&self) -> Result<HeadLearningContractV1, SharedRidgeCellErrorV1> {
        let prior = self.prior_head()?;
        let contract = HeadLearningContractV1 {
            encoder_digest: self.encoder_digest(),
            feature_schema_digest: self.feature_schema_digest(),
            normalization_digest: self.normalization_digest(),
            target_units_digest: Digest32::of_bytes(
                b"hepta.authenticated-decision.selected-action.one-hot-q24.v1",
            ),
            objective_digest: ridge_objective_digest_v1(self.regularization_q24)?,
            prior_digest: ridge_prior_digest_v1(&prior, &self.action_ids)?,
            generation: prior.generation(),
            feature_width: self.feature_ids.len(),
            action_ids: self.action_ids.clone(),
        };
        contract.digest()?;
        Ok(contract)
    }

    pub(crate) fn features_for_head(
        &self,
        head: &CellHeadV1,
        request_id: StableId,
        values: &[i64],
    ) -> Result<SharedFeatureBatchV1, SharedRidgeCellErrorV1> {
        if head.cell_id() != &self.cell_id
            || head.encoder_digest() != self.encoder_digest()
            || head.input_width() != self.feature_ids.len()
            || head.action_width() != self.action_ids.len()
            || values.len() != self.feature_ids.len()
        {
            return Err(SharedRidgeCellErrorV1::Binding("prediction schema"));
        }
        self.features_for_roster(
            head.generation(),
            request_id,
            values,
            std::slice::from_ref(&self.cell_id),
        )
    }

    pub(crate) fn features_for_roster(
        &self,
        generation: Generation,
        request_id: StableId,
        values: &[i64],
        cell_ids: &[StableId],
    ) -> Result<SharedFeatureBatchV1, SharedRidgeCellErrorV1> {
        if values.len() != self.feature_ids.len() || !cell_ids.contains(&self.cell_id) {
            return Err(SharedRidgeCellErrorV1::Binding("prediction roster/schema"));
        }
        let mut encoder =
            SharedEncoderOwnerV1::new(self.encoder_digest(), generation, IdentityNumericEncoderV1)?;
        Ok(encoder.encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id,
                generation,
                encoder_digest: self.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(values),
                input_features_q24: values.to_vec(),
            },
            cell_ids,
        )?)
    }
}

fn named_positions_digest(domain: &[u8], ids: &[StableId]) -> Digest32 {
    let mut bytes = domain.to_vec();
    bytes.extend_from_slice(&(ids.len() as u64).to_be_bytes());
    for id in ids {
        let raw = id.as_str().as_bytes();
        bytes.extend_from_slice(&(raw.len() as u64).to_be_bytes());
        bytes.extend_from_slice(raw);
    }
    Digest32::of_bytes(&bytes)
}

struct IdentityNumericEncoderV1;

impl SharedEncoderDriver for IdentityNumericEncoderV1 {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}
