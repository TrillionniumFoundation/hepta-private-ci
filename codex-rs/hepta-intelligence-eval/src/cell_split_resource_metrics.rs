//! Complete finite-window resource measurements. These are observed totals and
//! rates, not confidence intervals extrapolated to an unobserved population.

use codex_hepta_types::CellResourceDeltaV1;
use codex_hepta_types::FixedQ32;

use crate::EvaluationIntervalV1;
use crate::LongitudinalTimeEvidenceV1;
use crate::cell_split_resources::CellSplitResourceReceiptV1;

/// Both arms cover every observation in the same signed future-window set.
/// Latency, communication and training are totals over that set; resident bytes
/// are its peak. The other resource fields retain the receipt's original units.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitResourceMetricArmV1 {
    pub resources: CellResourceDeltaV1,
    pub observations: u64,
    pub failures: u64,
    pub rollbacks: u64,
}

/// Raw measurements, never caller-supplied final metric intervals. The resource
/// observer signs these values as part of the enclosing resource receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitResourceMetricMeasurementsV1 {
    pub candidate: CellSplitResourceMetricArmV1,
    pub baseline: CellSplitResourceMetricArmV1,
}

impl CellSplitResourceMetricMeasurementsV1 {
    pub(crate) fn validate(
        &self,
        receipt: &CellSplitResourceReceiptV1,
        timing: &LongitudinalTimeEvidenceV1,
    ) -> Result<(), &'static str> {
        if !(2..=32).contains(&timing.windows.len()) {
            return Err("resource window bounds");
        }
        let observed = timing
            .windows
            .iter()
            .try_fold(/*init*/ 0_u64, |total, window| {
                total.checked_add(window.observation_count)
            })
            .ok_or("resource observation count overflow")?;
        if observed == 0 || self.candidate.resources != receipt.resources {
            return Err("resource measurement binding");
        }
        for arm in [&self.candidate, &self.baseline] {
            if arm.observations != observed || arm.failures > observed || arm.rollbacks > observed {
                return Err("resource observation counts");
            }
            for (value, units) in [
                (arm.resources.inference_latency_micros, 1_000_000),
                (arm.resources.resident_bytes, 1_048_576),
                (arm.resources.communication_bytes, 1_048_576),
                (arm.resources.training_steps, 1),
            ] {
                observed_interval(value, units)?;
            }
        }
        Ok(())
    }

    pub(crate) fn append_signing_payload(&self, bytes: &mut Vec<u8>) {
        bytes.extend_from_slice(b"\0hepta.learning.cell-split.resource-metrics.v1\0");
        for arm in [&self.candidate, &self.baseline] {
            for value in [
                arm.resources.inference_latency_micros,
                arm.resources.training_steps,
                arm.resources.communication_bytes,
                arm.resources.migration_bytes,
                arm.resources.evaluation_steps,
                arm.resources.resident_bytes,
                arm.resources.checkpoint_bytes,
                arm.observations,
                arm.failures,
                arm.rollbacks,
            ] {
                bytes.extend_from_slice(&value.to_be_bytes());
            }
        }
    }
}

/// Outward rounding encloses the exact observed finite-window ratio.
pub(crate) fn observed_interval(
    value: u64,
    units: u64,
) -> Result<EvaluationIntervalV1, &'static str> {
    if units == 0 {
        return Err("resource denominator");
    }
    let numerator = u128::from(value) << 32;
    let denominator = u128::from(units);
    let lower = numerator / denominator;
    let upper = lower + u128::from(numerator % denominator != 0);
    Ok(EvaluationIntervalV1 {
        lower: FixedQ32::from_raw(i64::try_from(lower).map_err(|_| "resource range")?),
        upper: FixedQ32::from_raw(i64::try_from(upper).map_err(|_| "resource range")?),
    })
}
