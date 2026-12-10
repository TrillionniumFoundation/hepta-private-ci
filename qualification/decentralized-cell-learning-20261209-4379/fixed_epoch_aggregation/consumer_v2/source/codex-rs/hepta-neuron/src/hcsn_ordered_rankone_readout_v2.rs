//! A separate, pinned research profile for the ordered rank-one producer.
//! Only retained rows are evaluated. This API grants no source or adoption authority.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::Value;

use super::Artifact;
use super::Flow;
use super::ReadoutError;
use super::json_digest;
use super::matches;

const RULE: &[u8] = b"hepta.hcsn.learning-rule.closed-form-readout.v2.ordered-rank-one";
const SOURCES: [(&str, &str); 8] = [
    (
        "qualification/hcsn_streaming/backend.py",
        "7bbaf5d43efaf7e73bb559e79915f481246295abd23c7950b0b091af187e9122",
    ),
    (
        "qualification/hcsn_streaming/request.py",
        "641dda5e01dd4bbbf8cb0e3a8e7be710a34819ab26c60f0078712801980d88b8",
    ),
    (
        "qualification/hcsn_adaptive/batched_flow.py",
        "6910d146a9138ae5a109285a5c68102c870a248b1f69fe93f0b55c7789348495",
    ),
    (
        "qualification/hcsn_adaptive/budget.py",
        "5906df0d47ef07c415b7b8b3646c4964c85e7e27c0d5db8d58f311be8306e9c2",
    ),
    (
        "qualification/hcsn_adaptive/finite_control.py",
        "5410243f27c886c332f53b7d36b50724044a15307dcd34f7fcca6c2dbce4dc4e",
    ),
    (
        "qualification/hcsn_adaptive/flow_semantics.py",
        "7426362010c6eb808a5072ceda4531f6238c3ff3db8ca0cfe541c9ded5fc0a0b",
    ),
    (
        "qualification/hcsn_adaptive/impulse_execution.py",
        "9762d40383607989b3f1af4e6468ab9b56703ee7e9a688d1208060c885fc6d88",
    ),
    (
        "qualification/hcsn_training/population_generator.py",
        "a41e840088282586545b4f84cccbbf0fe22471dd158b45283cda8002fc25d876",
    ),
];

/// Distinct retained feature domains; the original flow is not batch invariant.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RecordedFeatureProfileV2 {
    BaselineBatchTwo,
    ResetEpisodesBatchOne,
}

/// Independently retained pins, including the exact recorded feature bytes.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct RankOneOriginV2 {
    pub epoch: Digest32,
    pub source_manifest: Digest32,
    pub base_checkpoint: Digest32,
    pub support: Digest32,
    pub feature_source: Digest32,
    pub feature_profile: RecordedFeatureProfileV2,
}

/// The host supplies these pins independently of the contract being loaded.
#[derive(Clone, Copy, Debug)]
pub struct RankOneReadoutScopeV2 {
    pub artifact: Digest32,
    pub contract: Digest32,
    pub candidate_source: Digest32,
    pub origin: RankOneOriginV2,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Contract {
    schema: String,
    source_sha256: BTreeMap<String, String>,
    learning_rule_digest: String,
    epoch: Value,
    candidate_name: String,
    candidate_source_utf8: String,
    feature_source_utf8: String,
    feature_execution_profile: String,
}

#[derive(Deserialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
struct Candidate {
    weights_bits_hex: [[String; 7]; 1],
    bias_bits_hex: [String; 1],
}

#[derive(Debug)]
struct RecordedRow {
    id: String,
    features: [f64; 7],
}

/// A score over one immutable recorded row, with no effect authorization.
#[derive(Debug, PartialEq)]
pub struct RecordedPredictionV2 {
    pub row_id: String,
    pub value: f64,
}

#[derive(Debug)]
pub struct HcsnOrderedRankOneReadoutV2 {
    origin: RankOneOriginV2,
    weight: [f64; 7],
    bias: f64,
    rows: Vec<RecordedRow>,
}

fn bits(text: &str) -> Result<u64, ReadoutError> {
    if text.len() != 16
        || !text
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(ReadoutError::Schema);
    }
    u64::from_str_radix(text, 16).map_err(|_| ReadoutError::Schema)
}

impl HcsnOrderedRankOneReadoutV2 {
    /// Load exact retained producer and feature records under a distinct V2 profile.
    pub fn load(
        artifact: &[u8],
        contract: &[u8],
        scope: RankOneReadoutScopeV2,
    ) -> Result<Self, ReadoutError> {
        if artifact.is_empty()
            || artifact.len() > 4096
            || contract.is_empty()
            || contract.len() > 65536
        {
            return Err(ReadoutError::Size);
        }
        let origin = scope.origin;
        if [
            scope.artifact,
            scope.contract,
            scope.candidate_source,
            origin.epoch,
            origin.source_manifest,
            origin.base_checkpoint,
            origin.support,
            origin.feature_source,
        ]
        .iter()
        .copied()
        .any(Digest32::is_zero)
            || Digest32::of_bytes(artifact) != scope.artifact
            || Digest32::of_bytes(contract) != scope.contract
        {
            return Err(ReadoutError::Identity);
        }
        let c: Contract = serde_json::from_slice(contract).map_err(|_| ReadoutError::Schema)?;
        if c.schema != "hepta.hcsn.ordered-rank-one-shadow-contract.v2"
            || c.source_sha256.len() != SOURCES.len()
            || SOURCES
                .iter()
                .any(|(path, pin)| c.source_sha256.get(*path).map(String::as_str) != Some(*pin))
            || c.learning_rule_digest.parse::<Digest32>().ok() != Some(Digest32::of_bytes(RULE))
            || !matches(&c.epoch["learning_rule_digest"], Digest32::of_bytes(RULE))
        {
            return Err(ReadoutError::Identity);
        }
        let profile = match c.feature_execution_profile.as_str() {
            "baseline-batch-2" => RecordedFeatureProfileV2::BaselineBatchTwo,
            "reset-episodes-batch-1" => RecordedFeatureProfileV2::ResetEpisodesBatchOne,
            _ => return Err(ReadoutError::Schema),
        };
        let mut epoch_body = c.epoch.clone();
        epoch_body
            .as_object_mut()
            .ok_or(ReadoutError::Schema)?
            .remove("digest");
        if profile != origin.feature_profile
            || json_digest(epoch_body)? != origin.epoch
            || !matches(&c.epoch["digest"], origin.epoch)
            || !matches(&c.epoch["source_manifest_sha256"], origin.source_manifest)
            || !matches(&c.epoch["dataset_sha256"], origin.support)
            || json_digest(c.epoch["frozen_parameters"].clone())? != origin.base_checkpoint
            || Digest32::of_bytes(c.candidate_source_utf8.as_bytes()) != scope.candidate_source
            || Digest32::of_bytes(c.feature_source_utf8.as_bytes()) != origin.feature_source
        {
            return Err(ReadoutError::Identity);
        }
        let names = serde_json::json!([
            "event",
            "content_0",
            "content_1",
            "risk",
            "margin",
            "occupation",
            "call"
        ]);
        let features: Value =
            serde_json::from_str(&c.feature_source_utf8).map_err(|_| ReadoutError::Schema)?;
        if c.epoch["feature_names"] != names
            || features["feature_names"] != names
            || c.epoch["implementation_profile"] != "ordered-rank-one-repair-v2"
            || c.epoch["observation_law"] != "LegacyStepInitialActiveRisk"
            || c.epoch["loss"] != "sum_squared_error"
            || c.epoch["penalty"] != "diag(I_features,0_bias)"
            || c.epoch["mask"] != serde_json::json!(["readout.bias", "readout.weight"])
            || c.epoch["runtime"]["device"] != "cpu"
            || c.epoch["runtime"]["dtype"] != "float64"
            || c.epoch["flow_config"]["input_size"] != 2
            || c.epoch["flow_config"]["content_size"] != 2
            || c.epoch["flow_config"]["transport_precision"] != "float64"
            || c.epoch["source_authentication_claimed"] != false
            || features["schema"] != "hepta-streaming-ridge-fp64-cases-v1"
            || features["ridge_bits_hex"] != c.epoch["ridge_bits_hex"]
            || features["unit_fixture_only"] != true
            || features["source_authentication_claimed"] != false
            || features["new_task_episodes"] != 0
        {
            return Err(ReadoutError::Geometry);
        }
        let ridge = f64::from_bits(bits(
            c.epoch["ridge_bits_hex"]
                .as_str()
                .ok_or(ReadoutError::Schema)?,
        )?);
        if !ridge.is_finite() || ridge <= 0.0 {
            return Err(ReadoutError::NonFinite);
        }
        let source: Value =
            serde_json::from_str(&c.candidate_source_utf8).map_err(|_| ReadoutError::Schema)?;
        match c.candidate_name.as_str() {
            "baseline_propose" | "episode-0_local_propose" | "episode-1_local_propose" => {
                let expected_name = match c.candidate_name.as_str() {
                    "baseline_propose" => "baseline",
                    "episode-0_local_propose" => "episode-0",
                    "episode-1_local_propose" => "episode-1",
                    _ => return Err(ReadoutError::Schema),
                };
                if source["name"] != expected_name
                    || !matches(&source["epoch_digest"], origin.epoch)
                    || !matches(&source["binding"]["code_digest"], origin.source_manifest)
                    || !matches(
                        &source["binding"]["learning_rule_digest"],
                        Digest32::of_bytes(RULE),
                    )
                    || !matches(
                        &source["binding"]["base_checkpoint_digest"],
                        origin.base_checkpoint,
                    )
                    || !matches(&source["binding"]["dataset_digest"], origin.support)
                    || source["active_readout_unchanged"] != true
                    || source["source_authentication_claimed"] != false
                {
                    return Err(ReadoutError::Identity);
                }
            }
            "merged_normal_solve" => {
                if source["ridge_bits_hex"] != c.epoch["ridge_bits_hex"]
                    || source["normalization"] != "sum"
                    || source["ridge_added_once"] != true
                    || source["bias_regularized"] != false
                    || source["candidate_owner_admission_claimed"] != false
                {
                    return Err(ReadoutError::Identity);
                }
            }
            _ => return Err(ReadoutError::Schema),
        }
        let candidate: Candidate = serde_json::from_value(source["candidate"].clone())
            .map_err(|_| ReadoutError::Schema)?;
        let recorded: Candidate =
            serde_json::from_value(features["proposals"][&c.candidate_name].clone())
                .map_err(|_| ReadoutError::Schema)?;
        if candidate != recorded {
            return Err(ReadoutError::Identity);
        }
        let payload: Artifact =
            serde_json::from_slice(artifact).map_err(|_| ReadoutError::Schema)?;
        let frozen: Flow = serde_json::from_value(c.epoch["frozen_parameters"]["flow"].clone())
            .map_err(|_| ReadoutError::Schema)?;
        if payload.flow != frozen {
            return Err(ReadoutError::FrozenFlow);
        }
        payload.flow.validate()?;
        let weight = payload.readout.weight.values::<7>(&[1, 7])?;
        let bias = payload.readout.bias.values::<1>(&[1])?[0];
        for (hex, value) in candidate.weights_bits_hex[0].iter().zip(weight) {
            if bits(hex)? != value.to_bits() {
                return Err(ReadoutError::Identity);
            }
        }
        if bits(&candidate.bias_bits_hex[0])? != bias.to_bits() {
            return Err(ReadoutError::Identity);
        }
        let raw_rows = features["rows"].as_array().ok_or(ReadoutError::Schema)?;
        if raw_rows.is_empty() || raw_rows.len() > 32 {
            return Err(ReadoutError::Size);
        }
        let mut seen = BTreeSet::new();
        let mut rows = Vec::with_capacity(raw_rows.len());
        for row in raw_rows {
            let id = row["row_id"].as_str().ok_or(ReadoutError::Schema)?;
            if id.is_empty() || id.len() > 256 || !seen.insert(id) {
                return Err(ReadoutError::Identity);
            }
            let hex: [String; 7] = serde_json::from_value(row["features_bits_hex"].clone())
                .map_err(|_| ReadoutError::Geometry)?;
            let mut values = [0.0; 7];
            for (target, value) in values.iter_mut().zip(hex) {
                *target = f64::from_bits(bits(&value)?);
                if !target.is_finite() {
                    return Err(ReadoutError::NonFinite);
                }
            }
            rows.push(RecordedRow {
                id: id.to_owned(),
                features: values,
            });
        }
        let groups = c.epoch["source_rows"]
            .as_array()
            .ok_or(ReadoutError::Schema)?;
        let mut expected_rows = BTreeSet::new();
        for group in groups {
            for id in group.as_array().ok_or(ReadoutError::Schema)? {
                if !expected_rows.insert(id.as_str().ok_or(ReadoutError::Schema)?) {
                    return Err(ReadoutError::Identity);
                }
            }
        }
        if seen != expected_rows {
            return Err(ReadoutError::Identity);
        }
        Ok(Self {
            origin,
            weight,
            bias,
            rows,
        })
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    /// Score only the exact recorded rows sealed by the independent feature pin.
    pub fn predict_recorded(
        &self,
        origin: RankOneOriginV2,
    ) -> Result<Vec<RecordedPredictionV2>, ReadoutError> {
        if origin != self.origin {
            return Err(ReadoutError::Identity);
        }
        self.rows
            .iter()
            .map(|row| {
                let value = self
                    .weight
                    .iter()
                    .zip(row.features)
                    .fold(self.bias, |acc, (w, x)| acc + w * x);
                if value.is_finite() {
                    Ok(RecordedPredictionV2 {
                        row_id: row.id.clone(),
                        value,
                    })
                } else {
                    Err(ReadoutError::NonFinite)
                }
            })
            .collect()
    }
}
