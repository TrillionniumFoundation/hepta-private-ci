//! Owned calls to the actual frozen Memory public API; no numerical substitute.

use std::path::Path;

use codex_hepta_neuron::MemoryCellArtifactV1;
use codex_hepta_neuron::MemoryCellHeadEditBoundV1;
use codex_hepta_neuron::MemoryCellModelPortV1;
use codex_hepta_neuron::MAX_MEMORY_CELL_ARTIFACT_BYTES;
use codex_hepta_neuron::MEMORY_CELL_DRIVE_PROFILE_V1;
use codex_hepta_neuron::MEMORY_CELL_Q12_PROFILE_V1;
use codex_hepta_types::Digest32;
use serde_json::json;
use serde_json::Value;

use crate::files::read_bounded;
use crate::files::MAX_MANIFEST_BYTES;
use crate::journal::Api;
use crate::journal::Journal;
use crate::wire::Endpoint;
use crate::wire::PROJECTION_PROFILE;
use crate::wire::Q24;
use crate::wire::QUERY_PROFILE;

pub const API_SOURCE_COMMIT: &str = "08e013ee3bb077a906c60fa9c4798ada5dadbebc";

#[derive(Clone, Copy)]
pub enum Role {
    Initial,
    Active,
    Candidate,
}

impl Role {
    fn label(self) -> &'static str {
        match self {
            Self::Initial => "initial",
            Self::Active => "active",
            Self::Candidate => "candidate",
        }
    }
}

pub struct Loaded {
    artifact: MemoryCellArtifactV1,
    port: MemoryCellModelPortV1,
    query: Vec<i16>,
    pub binding: Value,
}

pub struct Readout {
    pub origin: Value,
    pub drive_q24: [i64; 4],
    pub call_id: u64,
}

pub struct HeadBound {
    pub evidence: Value,
    pub selected_limit_q24: i64,
    pub selected_raw_bounds: [i64; 4],
}

fn artifact_value(value: &MemoryCellArtifactV1) -> Value {
    json!({
        "weights_digest": value.digest().to_string(),
        "head_digest": value.head_digest().to_string(),
        "input_dimension": value.input_dimension(),
        "hidden_width": value.hidden_width(),
        "output_bits": value.output_bits(),
        "port_output_width": value.output_width(),
    })
}

fn bound_value(value: &MemoryCellHeadEditBoundV1) -> Value {
    json!({
        "source_weights_digest": value.source_weights_digest.to_string(),
        "candidate_weights_digest": value.candidate_weights_digest.to_string(),
        "quantization_digest": value.quantization_digest.to_string(),
        "drive_profile_digest": value.drive_profile_digest.to_string(),
        "raw_logit_delta_bound_q24": value.raw_logit_delta_bound_q24,
        "drive_delta_bound_q24": value.drive_delta_bound_q24,
    })
}

impl Loaded {
    pub fn artifact(&self) -> &MemoryCellArtifactV1 {
        &self.artifact
    }

    pub fn load(endpoint: &Endpoint, role: Role, journal: &mut Journal) -> Result<Self, String> {
        let query = endpoint.query_q12()?;
        let selected = endpoint.selected.native()?;
        let artifact_bytes = read_bounded(
            Path::new(&endpoint.artifact_path),
            MAX_MEMORY_CELL_ARTIFACT_BYTES,
        )?;
        let manifest_bytes = read_bounded(Path::new(&endpoint.manifest_path), MAX_MANIFEST_BYTES)?;
        let label = role.label();
        let artifact_attachment = journal.attach(
            &format!("{label}.artifact.bin"),
            &artifact_bytes,
            MAX_MEMORY_CELL_ARTIFACT_BYTES,
        )?;
        let manifest_attachment = journal.attach(
            &format!("{label}.manifest.json"),
            &manifest_bytes,
            MAX_MANIFEST_BYTES,
        )?;
        let (artifact_call, artifact) = journal.call(
            Api::ArtifactFromBytes,
            json!({"role": label, "attachment": artifact_attachment}),
            || MemoryCellArtifactV1::from_bytes(&artifact_bytes),
            artifact_value,
        )?;
        if artifact.output_bits() < 4 {
            return Err("fewer_than_four_real_heads".to_owned());
        }
        if query.len() != artifact.input_dimension() {
            return Err("query_dimension_mismatch".to_owned());
        }
        let (port_call, port) = journal.call(
            Api::PortFromBytes,
            json!({
                "role": label, "artifact_attachment": artifact_attachment,
                "manifest_attachment": manifest_attachment, "selected": endpoint.selected,
            }),
            || MemoryCellModelPortV1::from_bytes(&artifact_bytes, &manifest_bytes, &selected),
            |value| json!({"source_set_digest": value.source_set_digest().to_string()}),
        )?;
        let binding = json!({
            "role": label,
            "selected": endpoint.selected,
            "artifact": artifact_value(&artifact),
            "artifact_attachment": artifact_attachment,
            "manifest_attachment": manifest_attachment,
            "source_set_digest": port.source_set_digest().to_string(),
            "query": {
                "raw_bytes": endpoint.query_bytes,
                "raw_digest": Digest32::of_bytes(&endpoint.query_bytes).to_string(),
                "encoded_q12": query,
                "encoded_i16le_digest": Digest32::of_bytes(&endpoint.query_bytes).to_string(),
                "profile_digest": Digest32::of_bytes(QUERY_PROFILE).to_string(),
            },
            "arithmetic_profile_digest": Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1).to_string(),
            "port_drive_profile_digest": Digest32::of_bytes(MEMORY_CELL_DRIVE_PROFILE_V1).to_string(),
            "projection_profile_digest": Digest32::of_bytes(PROJECTION_PROFILE).to_string(),
            "artifact_constructor_call_id": artifact_call,
            "port_constructor_call_id": port_call,
        });
        journal.record("endpoint_bound", binding.clone())?;
        Ok(Self {
            artifact,
            port,
            query,
            binding,
        })
    }

    pub fn head_bound(&self, candidate: &Self, journal: &mut Journal) -> Result<HeadBound, String> {
        let (call_id, bound) = journal.call(
            Api::HeadEditBound,
            json!({
                "source_weights_digest": self.artifact.digest().to_string(),
                "candidate_weights_digest": candidate.artifact.digest().to_string(),
            }),
            || self.artifact.head_edit_bound(&candidate.artifact),
            bound_value,
        )?;
        if bound.source_weights_digest != self.artifact.digest()
            || bound.candidate_weights_digest != candidate.artifact.digest()
            || bound.quantization_digest != Digest32::of_bytes(MEMORY_CELL_Q12_PROFILE_V1)
            || bound.drive_profile_digest != Digest32::of_bytes(MEMORY_CELL_DRIVE_PROFILE_V1)
            || bound.raw_logit_delta_bound_q24.len() != self.artifact.output_bits()
            || bound.drive_delta_bound_q24.len() != self.artifact.output_width()
        {
            return Err("owned_head_bound_binding_mismatch".to_owned());
        }
        for (index, raw) in bound.raw_logit_delta_bound_q24.iter().enumerate() {
            if !(0..=275_142_144_000).contains(raw)
                || bound.drive_delta_bound_q24[index] != (*raw).min(16 * Q24)
            {
                return Err("owned_head_bound_range_mismatch".to_owned());
            }
        }
        if bound.drive_delta_bound_q24[self.artifact.output_bits()..]
            .iter()
            .any(|word| *word != 0)
        {
            return Err("owned_head_bound_padding_mismatch".to_owned());
        }
        let selected_raw_max = bound.raw_logit_delta_bound_q24[..4]
            .iter()
            .copied()
            .max()
            .ok_or("empty_selected_bound")?;
        let selected_limit_q24 = selected_raw_max.min(2 * Q24);
        Ok(HeadBound {
            evidence: json!({
                "call_id": call_id, "returned": bound_value(&bound),
                "selected_real_indices": [0, 1, 2, 3],
                "selected_raw_max_q24": selected_raw_max,
                "selected_projection_limit_q24": selected_limit_q24,
            }),
            selected_limit_q24,
            selected_raw_bounds: std::array::from_fn(|index| {
                bound.raw_logit_delta_bound_q24[index]
            }),
        })
    }

    pub fn readout(&self, execution_id: &str, journal: &mut Journal) -> Result<Readout, String> {
        let (call_id, returned) = journal.call(
            Api::RawPredictQ12,
            json!({
                "role": self.binding["role"],
                "weights_digest": self.artifact.digest().to_string(),
                "source_set_digest": self.port.source_set_digest().to_string(),
                "query_q12": self.query,
            }),
            || self.port.predict_q12(&self.query),
            |value| json!({"value": value.value, "logits_q24": value.logits_q24}),
        )?;
        let raw_limit = 4096_i64 * 32768 * (self.artifact.hidden_width() as i64 + 1);
        if returned.logits_q24.len() != self.artifact.output_bits()
            || returned
                .logits_q24
                .iter()
                .any(|word| !(-raw_limit..=raw_limit).contains(word))
        {
            return Err("raw_readout_width_or_range".to_owned());
        }
        let expected_bits =
            returned
                .logits_q24
                .iter()
                .enumerate()
                .fold(0_u32, |value, (bit, word)| {
                    if *word >= 0 {
                        value | (1_u32 << bit)
                    } else {
                        value
                    }
                });
        if expected_bits != returned.value {
            return Err("raw_readout_bit_projection".to_owned());
        }
        let drive_q24 = std::array::from_fn(|index| returned.logits_q24[index].clamp(-Q24, Q24));
        let body = json!({
            "schema": "hepta.memory-router.readout-origin.v1",
            "execution_id": execution_id,
            "declared_api_source_commit": API_SOURCE_COMMIT,
            "endpoint": self.binding,
            "raw_predict_call_id": call_id,
            "readout": {"value": returned.value, "logits_q24": returned.logits_q24},
            "projection": {
                "profile_digest": Digest32::of_bytes(PROJECTION_PROFILE).to_string(),
                "indices": [0, 1, 2, 3], "clipped_q24": drive_q24,
                "u_denominator": Q24, "bias_pair_numerators": [1, -1],
                "bias_denominator_relative_to_u": 8, "temperature": 1,
            },
            "ordinary_execute_runtime_receipt": null,
        });
        let body_json =
            serde_json::to_string(&body).map_err(|error| format!("origin_encode:{error}"))?;
        let origin = json!({
            "identity": Digest32::of_bytes(body_json.as_bytes()).to_string(),
            "body_json": body_json,
        });
        Ok(Readout {
            origin,
            drive_q24,
            call_id,
        })
    }
}
