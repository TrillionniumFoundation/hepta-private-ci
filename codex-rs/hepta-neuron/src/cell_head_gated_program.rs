//! Exact binary-gate margin updates, separately identified from ridge fitting.
//! Complete constraints and protected rows are owner-supplied data, not evidence
//! of independent usefulness. The original strict journal supplies authority.
use crate::CellExecutionError as E;
use crate::CellHeadArtifactV1;
use crate::CellHeadUpdateDatasetV1;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_cell_head_digest_v1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use std::time::Instant;

pub const CELL_HEAD_GATED_MARGIN_PROGRAM_PROFILE_V1: &str =
    "cell-head-binary-gated-minimum-margin-program-q24-v1";
const Q: i64 = 1 << 24;

/// A nonnegative increment to one action coefficient of a binary feature.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellHeadMarginGateV1 {
    pub feature_index: usize,
    pub action_index: usize,
}

/// Gates must be mutually exclusive on every supplied constraint/protected row.
/// The target action of each constraint must be its sole active gate's action.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellHeadGatedMarginProgramV1 {
    pub gates: Vec<CellHeadMarginGateV1>,
    pub required_margin_q24: i64,
}

/// Actual program calls, including partial work on a refused attempt. These
/// counters are not a ridge/solver receipt and grant no execution permission.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellHeadGatedProgramObservationV1 {
    pub program_digest: [u8; 32],
    pub parent_evaluations_attempted: u32,
    pub increments_q24: Vec<i64>,
    pub artifact_constructed: bool,
    pub elapsed_nanos: u128,
}

impl CellHeadGatedMarginProgramV1 {
    pub fn digest(&self) -> Result<Digest32, E> {
        let bytes = serde_json::to_vec(&(CELL_HEAD_GATED_MARGIN_PROGRAM_PROFILE_V1, self))
            .map_err(|_| E::InvalidInput)?;
        Ok(Digest32::of_bytes(&bytes))
    }

    pub(crate) fn validate_shape(&self, head: &CellHeadV1) -> Result<(), E> {
        if !(1..=16).contains(&self.gates.len())
            || !(1..=MAX_CELL_HEAD_Q24_V1).contains(&self.required_margin_q24)
            || self.gates.iter().any(|g| {
                g.feature_index >= head.input_width() || g.action_index >= head.action_width()
            })
            || self
                .gates
                .windows(2)
                .any(|g| g[0].feature_index >= g[1].feature_index)
        {
            return Err(E::InvalidInput);
        }
        Ok(())
    }

    pub(crate) fn active(&self, values: &[i64]) -> Result<Option<usize>, E> {
        // Integer one-hot/multi-hot coordinates make Q24 division exact. A
        // fractional feature cannot silently enter this program's proof domain.
        if values.iter().any(|v| ![0, Q].contains(v)) {
            return Err(E::InvalidInput);
        }
        let mut active = None;
        for (index, gate) in self.gates.iter().enumerate() {
            match values.get(gate.feature_index) {
                Some(&0) => {}
                Some(&Q) if active.is_none() => active = Some(index),
                _ => return Err(E::InvalidInput),
            }
        }
        Ok(active)
    }
}

pub(crate) fn execute(
    parent: &CellHeadV1,
    data: &CellHeadUpdateDatasetV1,
    program: &CellHeadGatedMarginProgramV1,
    maximum_delta: i64,
    observed: &mut CellHeadGatedProgramObservationV1,
) -> Result<CellHeadArtifactV1, E> {
    let started = Instant::now();
    let result = (|| {
        program.validate_shape(parent)?;
        let mut covered = vec![false; program.gates.len()];
        for row in &data.training {
            let gate_index = program
                .active(row.features.feature_vector_q24())?
                .ok_or(E::InvalidInput)?;
            let gate = &program.gates[gate_index];
            if row.targets_q24[gate.action_index] != Q {
                return Err(E::InvalidInput);
            }
            observed.parent_evaluations_attempted += 1;
            let output = parent
                .evaluate(&row.features)
                .map_err(|_| E::InvalidInput)?;
            let target = output.action_logits_q24[gate.action_index];
            for (action, score) in output.action_logits_q24.iter().enumerate() {
                if action != gate.action_index {
                    let needed = score
                        .checked_sub(target)
                        .and_then(|gap| gap.checked_add(program.required_margin_q24))
                        .ok_or(E::CapacityExceeded)?;
                    observed.increments_q24[gate_index] =
                        observed.increments_q24[gate_index].max(needed);
                }
            }
            covered[gate_index] = true;
        }
        if covered.iter().any(|c| !c)
            || observed
                .increments_q24
                .iter()
                .any(|d| *d < 0 || *d > maximum_delta)
        {
            return Err(E::InvalidInput);
        }
        let mut weights = parent.weights_q24().to_vec();
        for (gate, increment) in program.gates.iter().zip(&observed.increments_q24) {
            let index = gate.action_index * parent.input_width() + gate.feature_index;
            weights[index] = weights[index]
                .checked_add(*increment)
                .ok_or(E::CapacityExceeded)?;
        }
        let generation = parent.generation().next().map_err(|_| E::InvalidInput)?;
        let digest = canonical_cell_head_digest_v1(
            parent.cell_id(),
            generation,
            parent.encoder_digest(),
            parent.input_width(),
            parent.action_width(),
            &weights,
            parent.bias_q24(),
            parent.abstain_threshold_q24(),
        );
        let head = CellHeadV1::new(
            parent.cell_id().clone(),
            generation,
            parent.encoder_digest(),
            digest,
            parent.input_width(),
            parent.action_width(),
            weights,
            parent.bias_q24().to_vec(),
            parent.abstain_threshold_q24(),
        )
        .map_err(|_| E::InvalidInput)?;
        observed.artifact_constructed = true;
        Ok(CellHeadArtifactV1::from_head(head))
    })();
    observed.elapsed_nanos = started.elapsed().as_nanos();
    result
}

pub(crate) fn margin(logits: &[i64], action: usize) -> i64 {
    logits
        .iter()
        .enumerate()
        .filter(|(i, _)| *i != action)
        .map(|(_, value)| logits[action] - value)
        .min()
        .unwrap_or(i64::MAX)
}
