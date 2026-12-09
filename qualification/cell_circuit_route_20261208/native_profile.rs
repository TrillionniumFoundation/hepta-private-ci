use std::error::Error;
use std::path::Path;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence::CellCircuitBranchV1;
use codex_hepta_intelligence::CellCircuitRoutePolicyV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;

pub type Result<T> = std::result::Result<T, Box<dyn Error>>;

pub struct Case {
    pub request_id: StableId,
    pub features: Vec<i64>,
}

pub struct Profile {
    pub raw_digest: Sha256Digest,
    pub router: CellHeadV1,
    pub branches: Vec<CellCircuitBranchV1>,
    pub policy: CellCircuitRoutePolicyV1,
    pub abstain_edge: StableId,
    pub input_schema: Sha256Digest,
    pub output_schema: Sha256Digest,
    pub cases: Vec<Case>,
}

pub fn digest(value: Digest32) -> Sha256Digest {
    Sha256Digest::parse(value.to_string()).expect("native SHA-256 output")
}

fn text<'a>(value: &'a Value, key: &str) -> Result<&'a str> {
    value[key]
        .as_str()
        .ok_or_else(|| format!("missing text {key}").into())
}

fn integers(value: &Value) -> Result<Vec<i64>> {
    value
        .as_array()
        .ok_or("expected integer array")?
        .iter()
        .map(|x| x.as_i64().ok_or_else(|| "expected exact i64".into()))
        .collect()
}

fn parse_head(value: &Value, encoder: Digest32, generation: Generation) -> Result<CellHeadV1> {
    let cell = StableId::new(text(value, "cell_id")?)?;
    let width = usize::try_from(value["input_width"].as_u64().ok_or("input width")?)?;
    let actions = usize::try_from(value["action_width"].as_u64().ok_or("action width")?)?;
    let weights = integers(&value["weights_q24"])?;
    let bias = integers(&value["bias_q24"])?;
    let threshold = value["abstain_threshold_q24"].as_i64().ok_or("threshold")?;
    let head_digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, &weights, &bias, threshold,
    );
    if let Some(expected) = value.get("expected_head_digest") {
        if expected.as_str() != Some(head_digest.to_string().as_str()) {
            return Err("head digest mismatch".into());
        }
    }
    Ok(CellHeadV1::new(
        cell,
        generation,
        encoder,
        head_digest,
        width,
        actions,
        weights,
        bias,
        threshold,
    )?)
}

// This driver reads an already-produced, immutable feature artifact. Its cost
// is NOT a new Qwen forward. The experiment producer separately records encoding.
struct RecordedFeaturePort;

impl SharedEncoderDriver for RecordedFeaturePort {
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

impl Profile {
    pub fn read(path: &Path) -> Result<Self> {
        if path.metadata()?.len() > 16 * 1024 * 1024 {
            return Err("profile exceeds 16 MiB".into());
        }
        let raw = std::fs::read(path)?;
        let value: Value = serde_json::from_slice(&raw)?;
        let encoder = match text(&value, "profile")? {
            "hepta.native.cell-circuit.v1" => {
                if value.get("encoder_digest").is_some() {
                    return Err("v1 requires the identity preimage only".into());
                }
                Digest32::of_bytes(text(&value, "encoder_identity")?.as_bytes())
            }
            "hepta.native.cell-circuit.v2" => {
                if value.get("encoder_identity").is_some() {
                    return Err("v2 requires the exact encoder digest only".into());
                }
                let heads = std::iter::once(&value["router"]).chain(
                    value["branches"]
                        .as_array()
                        .ok_or("branches")?
                        .iter()
                        .map(|branch| &branch["head"]),
                );
                if heads.into_iter().any(|head| {
                    head.get("expected_head_digest")
                        .and_then(Value::as_str)
                        .is_none()
                }) {
                    return Err("v2 requires every exact expected head digest".into());
                }
                text(&value, "encoder_digest")?.parse()?
            }
            _ => return Err("wrong profile".into()),
        };
        let generation = Generation::new(value["generation"].as_u64().ok_or("generation")?)?;
        let router = parse_head(&value["router"], encoder, generation)?;
        let branches = value["branches"]
            .as_array()
            .ok_or("branches")?
            .iter()
            .map(|x| {
                Ok(CellCircuitBranchV1 {
                    edge_id: StableId::new(text(x, "edge_id")?)?,
                    head: parse_head(&x["head"], encoder, generation)?,
                })
            })
            .collect::<Result<Vec<_>>>()?;
        let abstain_edge = StableId::new(text(&value, "abstain_edge")?)?;
        let input = Digest32::of_bytes(text(&value, "input_schema")?.as_bytes());
        let output_schema = text(&value, "output_schema")?;
        let margin = value["minimum_margin_q24"]
            .as_i64()
            .ok_or("minimum margin")?;
        // Legacy opaque names remain usable for historical numerical replay.
        // A structured action contract must agree with the actual native policy.
        if output_schema.trim_start().starts_with('{') {
            let contract: Value = serde_json::from_str(output_schema)?;
            if contract["schema"] != "hepta.native.cell-action-contract.v2" {
                return Err("unknown structured output schema".into());
            }
            let actions = contract["ordered_actions"]
                .as_array()
                .ok_or("ordered action labels must be an array")?;
            let labels = actions
                .iter()
                .map(|action| action.as_str().filter(|label| !label.is_empty()))
                .collect::<Option<std::collections::BTreeSet<_>>>()
                .ok_or("ordered action labels must be nonempty strings")?;
            if actions.is_empty() || labels.len() != actions.len() {
                return Err("ordered action labels must be unique and nonempty".into());
            }
            if branches
                .iter()
                .any(|branch| branch.head.action_width() != actions.len())
            {
                return Err("action contract and actual head width differ".into());
            }
            let native_rule =
                if value.get("selection_rule").and_then(Value::as_str) == Some("first_maximum") {
                    "first_maximum"
                } else {
                    "minimum_margin"
                };
            let expected = serde_json::json!({
                "schema": "hepta.native.cell-action-contract.v2",
                "ordered_actions": actions,
                "native_route_rule": {
                    "selection": native_rule,
                    "minimum_margin_q24": margin,
                    "uncertainty": "native_router_U"
                },
                "semantic_action_rule": {
                    "selection": "strict_unique_maximum",
                    "uncertainty": "native_child_U"
                }
            });
            if contract != expected {
                return Err("native action contract rules differ from profile".into());
            }
        }
        let output = Digest32::of_bytes(output_schema.as_bytes());
        let policy = if value.get("selection_rule").and_then(Value::as_str) == Some("first_maximum")
        {
            if margin != 0 {
                return Err("greedy rule requires zero margin".into());
            }
            CellCircuitRoutePolicyV1::greedy(
                router.clone(),
                branches.clone(),
                abstain_edge.clone(),
                input,
                output,
            )?
        } else {
            if value.get("selection_rule").is_some() {
                return Err("unknown selection rule".into());
            }
            CellCircuitRoutePolicyV1::new(
                router.clone(),
                branches.clone(),
                abstain_edge.clone(),
                input,
                output,
                margin,
            )?
        };
        let rows = value["cases"].as_array().ok_or("cases")?;
        if rows.is_empty() || rows.len() > 256 {
            return Err("case count outside 1..256".into());
        }
        let mut seen = std::collections::BTreeSet::new();
        let mut cases = Vec::new();
        for row in rows {
            let request_id = StableId::new(text(row, "request_id")?)?;
            if !seen.insert(request_id.clone()) {
                return Err("duplicate request identity".into());
            }
            cases.push(Case {
                request_id,
                features: integers(&row["features_q24"])?,
            });
        }
        Ok(Self {
            raw_digest: Sha256Digest::for_bytes(&raw),
            router,
            branches,
            policy,
            abstain_edge,
            input_schema: digest(input),
            output_schema: digest(output),
            cases,
        })
    }

    pub fn features(&self, case: &Case) -> Result<SharedFeatureBatchV1> {
        let mut owner = SharedEncoderOwnerV1::new(
            self.router.encoder_digest(),
            self.router.generation(),
            RecordedFeaturePort,
        )?;
        let mut cells = vec![self.router.cell_id().clone()];
        cells.extend(self.branches.iter().map(|x| x.head.cell_id().clone()));
        Ok(owner.encode_for_cells(
            &SharedEncoderRequestV1 {
                request_id: case.request_id.clone(),
                generation: self.router.generation(),
                encoder_digest: self.router.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&case.features),
                input_features_q24: case.features.clone(),
            },
            &cells,
        )?)
    }
}
