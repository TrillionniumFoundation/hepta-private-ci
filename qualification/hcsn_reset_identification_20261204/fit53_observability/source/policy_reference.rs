// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Fixed historical benchmark physics and a TRAIN-calibrated decoder reference.
//!
//! This private environment never accepts a policy checkpoint. Its only outputs
//! are native completion weights and endpoint probability enclosures. Policy
//! features continue through their own unchanged raw-table encoders.

use super::policy_normalized::NormalizedLaw;
use super::*;
use serde_json::{json, Value};

pub const PROFILE: &str = "hepta.joint-renewal.fit53-fixed-reference-policy-delta-guard.v1";
pub const PACKET_SHA256: &str = "776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7";
const PACKET_BYTES: usize = 435_016;
const CONFUSION_SHA256: &str = "57f0b6f94ecc52fb7c0f2a4284323b11d53a94610f49bc738bc7af4620692013";
const TABLE_ARCHIVE_SHA256: &str =
    "3a62c48272d90b459622ed8818fddf36de983831fbc0c1306fc39b27345228f0";

/// The exact packet hash binds all provenance fields, including fields not used
/// as numerical inputs. They are not caller assertions that can change this law.
#[derive(Deserialize)]
struct Packet {
    schema: String,
    coordinates: Vec<f64>,
    confusion: Vec<Vec<f64>>,
    confusion_f64le_sha256: String,
    tables: Vec<Table>,
    table_word_audit: Vec<WordAudit>,
}

#[derive(Deserialize)]
struct WordAudit {
    key: String,
    raw_f64le_sha256: String,
    shape: [usize; 2],
}

pub struct ReferenceLaw {
    kernel_template: Checkpoint,
}

pub(super) struct Environment {
    inner: Engine,
    normalized: NormalizedLaw,
}

fn word_sha(matrix: &[Vec<f64>]) -> String {
    sha(&matrix
        .iter()
        .flatten()
        .flat_map(|word| word.to_le_bytes())
        .collect::<Vec<_>>())
}

impl ReferenceLaw {
    pub fn admit(packet_json: &str, expected_sha256: &str) -> Result<Self> {
        ensure!(
            expected_sha256 == PACKET_SHA256
                && packet_json.len() == PACKET_BYTES
                && sha(packet_json.as_bytes()) == PACKET_SHA256,
            "fixed reference packet differs from the source-pinned historical asset"
        );
        let packet: Packet =
            serde_json::from_str(packet_json).context("reference packet schema")?;
        ensure!(
            packet.schema == "hepta-fit53-fixed-hybrid-environment-reference-v1"
                && packet.tables.len() == 12
                && packet.table_word_audit.len() == packet.tables.len()
                && packet.confusion_f64le_sha256 == CONFUSION_SHA256
                && word_sha(&packet.confusion) == CONFUSION_SHA256,
            "reference packet or decoder word identity differs"
        );
        for (table, audit) in packet.tables.iter().zip(&packet.table_word_audit) {
            ensure!(
                audit.shape == [N, N]
                    && audit.key == format!("dt{}_drive{}", table.dt, table.drive)
                    && word_sha(&table.matrix) == audit.raw_f64le_sha256,
                "reference transition F64 words differ after JSON decoding"
            );
        }
        // Engine currently owns both distribution and network storage. These
        // fixed zero arrays satisfy its shape validation only; Environment never
        // exposes or calls its neural forward. No policy bytes enter this adapter.
        let kernel_template = Checkpoint {
            schema: "joint-policy-v1".into(),
            family: "renewal".into(),
            fit: 53,
            public_dimensions: 43,
            head_dimensions: [85, H, 4],
            n_grid: 31,
            coordinates: packet.coordinates,
            confusion: packet.confusion,
            network: Network {
                w1: vec![vec![0.; 85]; H],
                b1: vec![0.; H],
                w2: vec![vec![0.; H]; 4],
                b2: vec![0.; 4],
            },
            core: Core {
                kind: "full_distribution_ctmc".into(),
                tables: packet.tables,
                _generators: Value::Null,
                _raw: Value::Null,
                _physical: Value::Null,
                _optimizer_constraint: Value::Null,
            },
            target: TARGET.into(),
            bank_semantics: BANK.into(),
            _nominal_raw: Value::Null,
            _parameter_count: Value::Null,
        };
        Ok(Self { kernel_template })
    }

    pub(super) fn environment(&self, public: Public, deadline: Instant) -> Result<Environment> {
        let inner = Engine::new(self.kernel_template.clone(), public, deadline)?;
        b49::numerical_admission(&inner.model)?;
        let normalized = NormalizedLaw::new(&inner.model)?;
        Ok(Environment { inner, normalized })
    }

    pub(super) fn label(result: &mut Value) {
        result["profile"] = json!(PROFILE);
        result["environment_reference_sha256"] = json!(PACKET_SHA256);
        result["branch_law"] = json!("exact row-normalized historical benchmark T and fixed TRAIN-calibrated C; exact reliability/failure complements; native reference positive support");
        result["terminal_law"] = json!("reference-law endpoint at deadline6 conditional on complete successful history; independent of both policy checkpoints");
        result["policy_feature_law"] = json!("each actual policy uses its own unchanged raw-table checkpoint encoder; no reference posterior is supplied to either network");
        result["environment_changed_by_candidate"] = json!(false);
        result["population_decoder_authenticated"] = json!(false);
        result["continuous_ctmc_exactness_claimed"] = json!(false);
        result["all_state_net_noninferiority_claimed"] = json!(false);
        result["external_environment_authenticated"] = json!(false);
        result["market_noninferiority"] = json!(false);
    }
}

impl Environment {
    pub(super) fn normalized(&self) -> NormalizedLaw {
        self.normalized
    }

    pub(super) fn outcomes(
        &mut self,
        state: &State,
        action: usize,
    ) -> Result<Vec<(f64, Option<Completion>)>> {
        b49::outcomes(&mut self.inner, state, action)
    }

    pub(super) fn endpoint(&mut self, state: &State) -> Result<f64> {
        let mass = self.inner.mass(state)?;
        let future = self.inner.future(&mass, state.tick, 6);
        Ok(self.inner.probability(&future, 0.))
    }

    pub(super) fn report(&self) -> Value {
        let mut result = self.normalized.report();
        ReferenceLaw::label(&mut result);
        result["law"] = json!("fixed benchmark physics plus fixed TRAIN-calibrated decoder reference; separately exact row-normalized stored T/C");
        result["historical_table_archive_sha256"] = json!(TABLE_ARCHIVE_SHA256);
        result["decoder_f64le_sha256"] = json!(CONFUSION_SHA256);
        result["probability_source"] =
            json!("separate native environment distribution kernel; no policy network forward");
        result["policy_features"] =
            json!("baseline and candidate raw-table encoders remain separate from the environment");
        result
    }
}

#[cfg(test)]
#[path = "policy_reference_tests.rs"]
mod tests;
