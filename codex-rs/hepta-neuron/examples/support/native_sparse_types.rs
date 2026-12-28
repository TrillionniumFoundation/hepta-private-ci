//! Strict bounded wire records for the native research runner.
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use std::collections::BTreeSet;
pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
pub const Q: i64 = 1 << 24;
pub const SOURCE_SCHEMA: &str = "hepta.native-sparse.source.v1";
pub const MODEL_SCHEMA: &str = "hepta.native-sparse.model.v1";

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Episode {
    pub episode_id: String,
    pub query: i8,
    pub ticks: Vec<[[i32; 2]; 7]>,
}
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Source {
    pub schema: String,
    pub task: String,
    pub law: u8,
    pub episodes: Vec<Episode>,
}
impl Source {
    pub fn validate(&self, task: &str, seen: &mut BTreeSet<String>) -> Result<()> {
        if self.schema != SOURCE_SCHEMA
            || self.task != task
            || self.task.is_empty()
            || self.task.len() > 40
            || self.law > 1
            || !(1..=1024).contains(&self.episodes.len())
        {
            return Err("source schema or bound".into());
        }
        for row in &self.episodes {
            let domain: Digest32 = row.episode_id.parse()?;
            if domain.is_zero()
                || !seen.insert(row.episode_id.clone())
                || ![-1, 1].contains(&row.query)
                || row.ticks.len() != 40
            {
                return Err("episode identity, query or time bound".into());
            }
            for value in row.ticks.iter().flatten() {
                if i64::from(value[0]).abs() > 3 * Q / 2
                    || ![0, Q as i32].contains(&value[1])
                    || (value[1] == 0 && value[0] != 0)
                {
                    return Err("source numeric range".into());
                }
            }
        }
        Ok(())
    }
}
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Labeled {
    pub source: Source,
    pub targets_q24: Vec<i64>,
}
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FitRequest {
    pub schema: String,
    pub task: String,
    pub training: [Labeled; 2],
    pub validation: [Labeled; 2],
}
impl FitRequest {
    pub fn validate(&self) -> Result<()> {
        if self.schema != "hepta.native-sparse.fit.v1" {
            return Err("fit schema".into());
        }
        let mut seen = BTreeSet::new();
        for groups in [&self.training, &self.validation] {
            for (law, group) in groups.iter().enumerate() {
                group.source.validate(&self.task, &mut seen)?;
                if usize::from(group.source.law) != law
                    || group.targets_q24.len() != group.source.episodes.len()
                    || group
                        .targets_q24
                        .iter()
                        .any(|x| x.unsigned_abs() > (3 * Q / 2) as u64)
                {
                    return Err("label shape, law or range".into());
                }
            }
        }
        for query in [-1, 1] {
            let count = self
                .training
                .iter()
                .flat_map(|d| &d.source.episodes)
                .filter(|row| row.query == query)
                .count();
            if !(1..=256).contains(&count) {
                return Err("native per-head training row limit".into());
            }
        }
        Ok(())
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FitCost {
    pub training_rows: usize,
    pub training_digest: String,
    pub plan_digest: String,
    pub head_digest: String,
    pub payload_bytes_bound: u64,
    pub multiply_adds: u64,
    pub condition_estimate: f64,
    pub maximum_relative_residual: f64,
    pub fit_elapsed_nanos: u128,
    pub solver_elapsed_nanos: u128,
    pub authority_deny_all: bool,
}
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WireCost {
    pub sent: u64,
    pub delivered: u64,
    pub lost: u64,
    pub late: u64,
    pub bytes: u64,
    pub elapsed_nanos: u128,
}
impl WireCost {
    pub fn accumulate(&mut self, other: &Self) {
        self.sent += other.sent;
        self.delivered += other.delivered;
        self.lost += other.lost;
        self.late += other.late;
        self.bytes += other.bytes;
        self.elapsed_nanos += other.elapsed_nanos;
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Candidate {
    pub id: String,
    pub policy: u8,
    pub pair: [u8; 2],
    pub heads: [Vec<u8>; 2],
    pub fit_costs: [FitCost; 2],
    pub validation_mse: [f64; 4],
    pub validation_mean_bytes: f64,
}
impl Candidate {
    pub fn eligible(&self) -> bool {
        self.validation_mse
            .iter()
            .all(|x| x.is_finite() && *x <= 0.02)
    }
    pub fn worst(&self) -> f64 {
        self.validation_mse.iter().copied().fold(0.0, f64::max)
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Model {
    pub schema: String,
    pub task: String,
    pub fit_request_sha256: String,
    pub candidates: Vec<Candidate>,
    pub selected: usize,
    pub per_policy: [usize; 4],
    pub native_fit_calls: usize,
    pub training_wire: WireCost,
    pub validation_wire: WireCost,
    pub complete_fit_elapsed_nanos: u128,
    pub uncertainty_and_abstention_frozen: bool,
    pub authority_deny_all: bool,
}
#[derive(Debug, Serialize)]
pub struct PredictionView {
    pub candidate_index: usize,
    pub candidate_id: String,
    pub roles: Vec<String>,
    pub policy: u8,
    pub pair: [u8; 2],
    pub fault: u8,
    pub prediction_q24: Vec<i64>,
    pub receiver_q24: Vec<[i64; 4]>,
    pub wire: WireCost,
    pub first_episode_packets: Vec<Vec<u8>>,
}
