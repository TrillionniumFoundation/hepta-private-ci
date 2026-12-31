//! The leased event flow and normalized physical-time memory, using F64 state.

use codex_hepta_types::Digest32;

use crate::CellExecutionError;

use super::HcsnLeasedModelV1;
use super::HcsnLeasedReceiptModeV1;
use super::model::MEMORY_VALUES;

/// Complete numerical state. Bit storage preserves F64 values across codecs.
/// This value alone carries no owner authority or admissible lineage.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnLeasedStateV1 {
    pub(super) core: Digest32,
    pub(super) cursor: u64,
    pub(super) physical_time: u64,
    pub(super) boundary: Vec<u64>,
    pub(super) ready: Vec<u64>,
    pub(super) memory: [u64; MEMORY_VALUES],
    pub(super) receipt: i8,
    pub(super) receipt_cursor: Option<u64>,
}

impl HcsnLeasedStateV1 {
    pub fn cursor(&self) -> u64 {
        self.cursor
    }
    pub fn physical_time(&self) -> f64 {
        f64::from_bits(self.physical_time)
    }
    pub fn boundary_bits(&self) -> &[u64] {
        &self.boundary
    }
    pub fn ready_bits(&self) -> &[u64] {
        &self.ready
    }
    pub fn memory_bits(&self) -> &[u64; MEMORY_VALUES] {
        &self.memory
    }
    pub fn receipt(&self) -> (i8, Option<u64>) {
        (self.receipt, self.receipt_cursor)
    }

    pub(super) fn validate(&self, model: &HcsnLeasedModelV1) -> Result<(), CellExecutionError> {
        if self.core != model.core_digest()
            || self.cursor >= 1 << 63
            || !self.physical_time().is_finite()
            || self.physical_time() < 0.0
            || self.boundary.len() != model.width() * model.layers()
            || self.ready.len() != self.boundary.len()
            || self
                .boundary
                .iter()
                .chain(&self.ready)
                .chain(&self.memory)
                .any(|&bits| {
                    let v = f64::from_bits(bits);
                    !v.is_finite() || !(-1e-12..=1.0 + 1e-12).contains(&v)
                })
            || !(-1..=1).contains(&self.receipt)
            || match (self.receipt, self.receipt_cursor) {
                (0, None) => false,
                (-1 | 1, Some(cursor)) => cursor >= self.cursor,
                _ => true,
            }
            || (model.0.receipt == HcsnLeasedReceiptModeV1::Disabled && self.receipt != 0)
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }
}

/// Unquantized numerical readout; the final four Cell ports are separately
/// named observable normalized memory levels, not additional probe families.
#[derive(Clone, Debug)]
pub struct HcsnLeasedStepV1 {
    pub state: HcsnLeasedStateV1,
    pub probes: [f64; 28],
    pub memory_levels: [f64; 4],
    pub features: Vec<f64>,
}

impl HcsnLeasedModelV1 {
    pub fn initial(&self) -> HcsnLeasedStateV1 {
        HcsnLeasedStateV1 {
            core: self.core_digest(),
            cursor: 0,
            physical_time: 0.0_f64.to_bits(),
            boundary: vec![self.0.dynamics[3]; self.width() * self.layers()],
            ready: vec![self.0.dynamics[4]; self.width() * self.layers()],
            memory: [0.5_f64.to_bits(); MEMORY_VALUES],
            receipt: 0,
            receipt_cursor: None,
        }
    }

    /// Each call advances internal renewal time even when elapsed_seconds is
    /// zero. Only normalized memory uses the external physical-time interval.
    pub fn step_numeric32(
        &self,
        input: &[f64; 32],
        elapsed_seconds: f64,
        previous: &HcsnLeasedStateV1,
    ) -> Result<HcsnLeasedStepV1, CellExecutionError> {
        previous.validate(self)?;
        if input
            .iter()
            .any(|x| !x.is_finite() || !(-1.0..=1.0).contains(x))
            || !elapsed_seconds.is_finite()
            || !(0.0..=1e6).contains(&elapsed_seconds)
            || (self.0.receipt == HcsnLeasedReceiptModeV1::LatestNumericSign
                && ![-1.0, 0.0, 1.0].contains(&input[0]))
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let [dt_min, dt_max, rms_epsilon, _, _, residual_scale] =
            self.0.dynamics.map(f64::from_bits);
        let mut next = previous.clone();
        next.cursor += 1;
        next.physical_time = (previous.physical_time() + elapsed_seconds).to_bits();
        let mut hidden = self.0.input.project(input);
        for (layer, block) in self.0.blocks.iter().enumerate() {
            let norm = (hidden.iter().map(|x| x * x).sum::<f64>() / self.width() as f64
                + rms_epsilon)
                .sqrt();
            if !norm.is_finite() || norm <= 0.0 {
                return Err(CellExecutionError::StateTransitionRejected);
            }
            let normalized: Vec<_> = hidden.iter().map(|x| x / norm).collect();
            let drive = block.drive.project(&normalized);
            let time = block.time.project(&normalized);
            let gate = block.gate.project(&normalized);
            if drive
                .iter()
                .chain(&time)
                .chain(&gate)
                .any(|x| !x.is_finite())
            {
                return Err(CellExecutionError::StateTransitionRejected);
            }
            let mut mix = Vec::with_capacity(self.width());
            for neuron in 0..self.width() {
                let tau =
                    dt_min + (dt_max - dt_min) / (1.0 + (-time[neuron].clamp(-700.0, 700.0)).exp());
                let distance = 0.825 - drive[neuron];
                let y = distance.max(0.0);
                let z = (-y).exp();
                let gap = -(-y).exp_m1();
                let call = (gap
                    * gap
                    * ((469.0 / 2474.0) * (2.0 + z)
                        + (2944.0 / 11133.0) * (3.0 + 2.0 * z + z * z))
                    + (640.0 / 3711.0) * (y * (-4.0 * y).exp() - gap))
                    .clamp(0.0, 1.0);
                let put = (1.0 + 3.0 * y) * (-3.0 * y).exp();
                let hit = if distance >= 0.0 {
                    (0.625 + 0.5 * y) * z * z
                } else {
                    1.0 - 0.375 * (2.0 * distance).exp()
                };
                let lambda = 0.5 + hit;
                let equilibrium = 0.5 / lambda;
                let steady = (3.0 * call + 9.0 * put + 4.0 * equilibrium * hit) / 16.0;
                let absolute = (lambda - 0.75).abs() * tau;
                let ratio = if absolute == 0.0 {
                    1.0
                } else {
                    -(-absolute).exp_m1() / absolute
                };
                let g = 0.75 * 0.25 * hit * tau * (-lambda.min(0.75) * tau).exp() * ratio;
                let rb = -(-0.75 * tau).exp_m1() * steady - g * equilibrium;
                let ra = -(-lambda * tau).exp_m1() * equilibrium;
                let index = layer * self.width() + neuron;
                let b = (-0.75 * tau).exp() * f64::from_bits(previous.boundary[index])
                    + g * f64::from_bits(previous.ready[index])
                    + rb;
                let a = (-lambda * tau).exp() * f64::from_bits(previous.ready[index]) + ra;
                next.boundary[index] = b.to_bits();
                next.ready[index] = a.to_bits();
                mix.push(6.0 * (b - 0.375) / (1.0 + (-gate[neuron].clamp(-700.0, 700.0)).exp()));
            }
            for (value, out) in hidden.iter_mut().zip(block.out.project(&mix)) {
                *value += residual_scale * out;
            }
            if hidden.iter().any(|x| !x.is_finite()) {
                return Err(CellExecutionError::StateTransitionRejected);
            }
        }
        let mut memory_levels = [0.0; 4];
        for (stream, level) in memory_levels.iter_mut().enumerate() {
            let drive = f64::from_bits(next.boundary[(self.layers() - 1) * self.width() + stream]);
            for mode in 0..15 {
                let argument = -f64::from_bits(self.0.rates[mode]) * elapsed_seconds;
                let index = stream * 15 + mode;
                let value = argument.exp() * f64::from_bits(previous.memory[index])
                    - argument.exp_m1() * drive;
                next.memory[index] = value.to_bits();
                *level += value * f64::from_bits(self.0.memory_weights[mode]);
            }
        }
        if self.0.receipt == HcsnLeasedReceiptModeV1::LatestNumericSign && input[0] != 0.0 {
            next.receipt = input[0] as i8;
            next.receipt_cursor = Some(previous.cursor);
        }
        hidden.extend(memory_levels.map(|value| 2.0 * (value - 0.5)));
        hidden.push(f64::from(next.receipt));
        hidden.push(f64::from(u8::from(
            self.0.receipt == HcsnLeasedReceiptModeV1::LatestNumericSign && next.receipt == 0,
        )));
        hidden.push(1.0);
        let mut probes = [0.0; 28];
        for (probe, row) in probes
            .iter_mut()
            .zip(self.0.readout.chunks_exact(self.width() + 7))
        {
            *probe = row
                .iter()
                .zip(&hidden)
                .fold(0.0, |sum, (&w, &x)| sum + f64::from(f32::from_bits(w)) * x);
        }
        next.validate(self)?;
        if hidden
            .iter()
            .chain(&probes)
            .chain(&memory_levels)
            .any(|x| !x.is_finite())
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(HcsnLeasedStepV1 {
            state: next,
            probes,
            memory_levels,
            features: hidden,
        })
    }
}
