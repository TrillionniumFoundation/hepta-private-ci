//! The only numerical message producer is an actual native head forward.
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseTick;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::sparse_tick;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Serialize;

use super::contract::Meter;
use super::contract::Q;
use super::contract::Result;
use super::contract::identity;
use super::fixture::InputPair;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Encoding {
    Scalar,
    Pair,
    SparsePair,
}
impl Encoding {
    pub fn digest(self) -> Digest32 {
        identity(match self {
            Self::Scalar => "scalar",
            Self::Pair => "pair",
            Self::SparsePair => "sparse-pair",
        })
    }
}

struct Driver {
    encoding: Encoding,
    meter: Meter,
}
impl SharedEncoderDriver for Driver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.meter.hit("encoder_driver_calls");
        let values = &request.input_features_q24;
        let features = match self.encoding {
            Encoding::Scalar => {
                if values.len() != 1 || !(-Q..=Q).contains(&values[0]) {
                    return Err(SharedEncoderDriverError::Rejected);
                }
                values.clone()
            }
            Encoding::Pair | Encoding::SparsePair => {
                if values.len() != 2
                    || !(-2 * Q..=2 * Q).contains(&values[0])
                    || !(-Q..=Q).contains(&values[1])
                {
                    return Err(SharedEncoderDriverError::Rejected);
                }
                if self.encoding == Encoding::Pair {
                    values.clone()
                } else {
                    let config = SparseConfig {
                        model_digest: identity("fixed-sparse-model"),
                        normalization_digest: identity("Q24"),
                        generation: request.generation,
                        width: 5,
                        top_k: 1,
                        temporal_decay_q24: 0,
                        inhibition_gain_q24: 0,
                        inhibition: vec![],
                        activity_decay_q24: 0,
                        target_activity_q24: 0,
                        threshold_rate_q24: 0,
                        threshold_min_q24: 0,
                        threshold_max_q24: 0,
                        eligibility_decay_q24: 0,
                    };
                    let difference = values[0] - values[1];
                    let tick = SparseTick {
                        scope_digest: identity("mathematical-scope"),
                        objective_digest: identity("numerical-features"),
                        ndu_digest: identity("fixed-two-cell-example"),
                        body_digest: identity("stateless-body"),
                        input_digest: request.input_digest,
                        sequence: 1,
                        monotonic_micros: 1,
                        drive_q24: vec![difference, -difference, 0, 0, 0],
                        prediction_q24: vec![0; 5],
                    };
                    self.meter.hit("native_sparse_tick_calls");
                    let (_, signal) = sparse_tick(&config, &tick, /*previous*/ None)
                        .map_err(|_| SharedEncoderDriverError::Rejected)?;
                    if signal.projection_count > 0 {
                        self.meter.hit("sparse_calls_with_projection");
                    }
                    signal.activation_q24[..2].to_vec()
                }
            }
        };
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
            feature_vector_q24: features,
        })
    }
}

pub struct Encoder {
    owner: SharedEncoderOwnerV1<Driver>,
    meter: Meter,
}
impl Encoder {
    pub fn new(encoding: Encoding, generation: Generation, meter: &Meter) -> Result<Self> {
        Ok(Self {
            owner: SharedEncoderOwnerV1::new(
                encoding.digest(),
                generation,
                Driver {
                    encoding,
                    meter: meter.clone(),
                },
            )?,
            meter: meter.clone(),
        })
    }
    pub fn encode(
        &mut self,
        id: usize,
        values: Vec<i64>,
        cell: &StableId,
    ) -> Result<SharedFeatureBatchV1> {
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("row-{id}"))?,
            generation: self.owner.generation(),
            encoder_digest: self.owner.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        };
        self.meter.hit("encoder_owner_requests");
        Ok(self
            .owner
            .encode_for_cells(&request, std::slice::from_ref(cell))?)
    }
}

pub fn evaluate(
    head: &CellHeadV1,
    features: &SharedFeatureBatchV1,
    meter: &Meter,
    counter: &str,
) -> Result<CellHeadOutputV1> {
    meter.hit(counter);
    Ok(head.evaluate(features)?)
}

/// Source identity is retained even when a declared negative control changes
/// the recipient or used value. None of these fields represents authority.
#[derive(Clone, Debug, Serialize)]
pub struct NumericalMessage {
    source_row_digest: String,
    source_index: usize,
    source_cell: String,
    source_generation: u64,
    source_head_digest: String,
    source_encoder_digest: String,
    source_input_digest: String,
    source_feature_digest: String,
    source_action_digest: String,
    value_q24: i64,
}
impl NumericalMessage {
    pub fn value(&self) -> i64 {
        self.value_q24
    }
    pub fn matches(&self, input: &InputPair) -> bool {
        self.source_index == input.index && self.source_row_digest == input.digest().to_string()
    }
}

pub fn emit(
    head: &CellHeadV1,
    inputs: &[InputPair],
    meter: &Meter,
) -> Result<Vec<NumericalMessage>> {
    let mut encoder = Encoder::new(Encoding::Scalar, head.generation(), meter)?;
    inputs
        .iter()
        .map(|input| {
            let batch = encoder.encode(input.index, vec![input.a_q24], head.cell_id())?;
            let output = evaluate(head, &batch, meter, "sender_native_head_calls")?;
            if output.action_logits_q24.len() != 1
                || !(-2 * Q..=2 * Q).contains(&output.action_logits_q24[0])
            {
                return Err("native sender output shape/range".into());
            }
            Ok(NumericalMessage {
                source_row_digest: input.digest().to_string(),
                source_index: input.index,
                source_cell: head.cell_id().to_string(),
                source_generation: head.generation().get(),
                source_head_digest: head.head_digest().to_string(),
                source_encoder_digest: batch.encoder_digest().to_string(),
                source_input_digest: batch.input_digest().to_string(),
                source_feature_digest: batch.feature_digest().to_string(),
                source_action_digest: output.action_digest.to_string(),
                value_q24: output.action_logits_q24[0],
            })
        })
        .collect()
}
