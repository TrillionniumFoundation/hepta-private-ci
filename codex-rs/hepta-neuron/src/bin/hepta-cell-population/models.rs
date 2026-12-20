//! Native bounded affine heads with an explicit identity encoder.
//! Logical cell names do not add memory, temporal, tool or learning semantics.

use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;
use serde_json::json;

pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
pub const Q24_LIMIT: i64 = 8 * (1_i64 << 24);

#[derive(Clone, Debug, Deserialize, Serialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Context {
    pub principal_id: String,
    pub scope_id: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Head {
    pub cell_id: String,
    pub action_width: usize,
    pub weights_q24: Vec<i64>,
    pub bias_q24: Vec<i64>,
    pub abstain_threshold_q24: i64,
}

#[derive(Clone, Debug, Deserialize, Serialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Population {
    pub context: Context,
    pub encoder_generation: u64,
    pub input_width: usize,
    pub heads: Vec<Head>,
}

pub fn digest(value: &impl Serialize) -> Result<String> {
    Ok(Digest32::of_bytes(&serde_json::to_vec(value)?).to_string())
}

fn encoder_digest() -> Digest32 {
    Digest32::of_bytes(b"hepta.native-population.identity-q24-encoder.v1")
}

impl Population {
    pub fn validate(&self) -> Result<()> {
        StableId::new(self.context.principal_id.clone())?;
        StableId::new(self.context.scope_id.clone())?;
        Generation::new(self.encoder_generation)?;
        if !(1..=64).contains(&self.input_width)
            || !(1..=64).contains(&self.heads.len())
            || self
                .heads
                .windows(2)
                .any(|pair| pair[0].cell_id >= pair[1].cell_id)
        {
            return Err("population bounds, ordering or duplicate cell".into());
        }
        for head in &self.heads {
            self.load(head)?;
        }
        Ok(())
    }

    pub fn validate_input(&self, input: &[i64]) -> Result<()> {
        if input.len() != self.input_width
            || input.iter().any(|v| !(-Q24_LIMIT..=Q24_LIMIT).contains(v))
        {
            return Err("input width or Q24 range".into());
        }
        Ok(())
    }

    pub fn compatible(&self, other: &Self) -> bool {
        self.context == other.context
            && self.input_width == other.input_width
            && self.encoder_generation == other.encoder_generation
            && self
                .heads
                .iter()
                .map(|h| &h.cell_id)
                .eq(other.heads.iter().map(|h| &h.cell_id))
    }

    fn load(&self, head: &Head) -> Result<CellHeadV1> {
        let id = StableId::new(head.cell_id.clone())?;
        let generation = Generation::new(self.encoder_generation)?;
        let encoder = encoder_digest();
        let digest = canonical_cell_head_digest_v1(
            &id,
            generation,
            encoder,
            self.input_width,
            head.action_width,
            &head.weights_q24,
            &head.bias_q24,
            head.abstain_threshold_q24,
        );
        Ok(CellHeadV1::new(
            id,
            generation,
            encoder,
            digest,
            self.input_width,
            head.action_width,
            head.weights_q24.clone(),
            head.bias_q24.clone(),
            head.abstain_threshold_q24,
        )?)
    }

    pub fn versions(&self) -> Result<Value> {
        let mut versions = serde_json::Map::new();
        for head in &self.heads {
            versions.insert(
                head.cell_id.clone(),
                json!(self.load(head)?.head_digest().to_string()),
            );
        }
        Ok(Value::Object(versions))
    }

    pub fn evaluate(&self, request_id: &str, cell_id: &str, input: &[i64]) -> Result<Value> {
        self.validate_input(input)?;
        let head = self
            .heads
            .iter()
            .find(|head| head.cell_id == cell_id)
            .ok_or("unknown cell")?;
        let ids = self
            .heads
            .iter()
            .map(|head| StableId::new(head.cell_id.clone()))
            .collect::<std::result::Result<Vec<_>, _>>()?;
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(request_id)?,
            generation: Generation::new(self.encoder_generation)?,
            encoder_digest: encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(input),
            input_features_q24: input.to_vec(),
        };
        let mut encoder =
            SharedEncoderOwnerV1::new(request.encoder_digest, request.generation, IdentityEncoder)?;
        let batch = encoder.encode_for_cells(&request, &ids)?;
        let output = self.load(head)?.evaluate(&batch)?;
        Ok(
            json!({"cell_id":cell_id, "head_digest":output.head_digest.to_string(),
            "action_digest":output.action_digest.to_string(), "action_logits_q24":output.action_logits_q24.as_ref(),
            "value_q24":output.value_q24, "uncertainty_q24":output.uncertainty_q24, "abstain":output.abstain}),
        )
    }
}

struct IdentityEncoder;

impl SharedEncoderDriver for IdentityEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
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
