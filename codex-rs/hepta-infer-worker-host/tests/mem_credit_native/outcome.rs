//! Fixed artificial outcomes are pinned independently of all native returns.
use super::Result;
use super::checked;
use super::files::Clock;
use super::files::Config;
use super::files::{self};
use super::id;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellMemCreditOutcomeSourceV1;
use codex_hepta_neuron::CellMemCreditOutcomeV1;
use codex_hepta_neuron::CellMemReadUseV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use std::path::PathBuf;

pub struct Outcome {
    path: PathBuf,
    raw: Vec<u8>,
    held: CellMemCreditOutcomeV1,
}
impl Outcome {
    pub fn bind(config: &Config, used: &CellMemReadUseV1, clock: &Clock) -> Result<Self> {
        let pin = &config.value["outcomes"];
        let raw = files::pinned(pin, 4096)?;
        let value: Value = serde_json::from_slice(&raw)?;
        if value["schema"] != "hepta.mem-credit.literal-outcomes.v1" {
            return Err("fixed artificial outcome source".into());
        }
        let rows = value["rows"].as_array().ok_or("outcome rows")?;
        if rows.len() != 2 {
            return Err("exact two predeclared outcomes".into());
        }
        let matches: Vec<_> = rows
            .iter()
            .filter(|r| r["use_id"].as_str() == Some(used.use_id().as_str()))
            .collect();
        if matches.len() != 1 {
            return Err("unique original outcome row".into());
        }
        let row = matches[0];
        let loss = id(files::field(row, "loss_id")?);
        let source = Digest32::of_bytes(&raw);
        if source != used.request().outcome_source() || &loss != used.request().loss_id() {
            return Err("original READ outcome binding".into());
        }
        let held = checked(CellMemCreditOutcomeV1::new(
            used.use_id().clone(),
            loss,
            source,
            clock.now_micros()?,
            i32::try_from(
                row["target_q24"]
                    .as_i64()
                    .ok_or("integer original target")?,
            )?,
        ))?;
        Ok(Self {
            path: PathBuf::from(files::field(pin, "path")?),
            raw,
            held,
        })
    }
}
impl CellMemCreditOutcomeSourceV1 for Outcome {
    fn outcome(&self) -> &CellMemCreditOutcomeV1 {
        &self.held
    }
    fn require_current(&mut self) -> std::result::Result<(), CellExecutionError> {
        let actual = files::read_bounded(&self.path, 4096)
            .map_err(|_| CellExecutionError::ModelBindingMismatch)?;
        if actual != self.raw || Digest32::of_bytes(&actual) != self.held.source_digest() {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        Ok(())
    }
}
