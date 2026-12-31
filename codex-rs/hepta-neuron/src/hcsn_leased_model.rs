//! Immutable F32 parameters for the explicit leased numeric32 stem profile.

use std::sync::Arc;

use codex_hepta_types::Digest32;

use crate::CellExecutionError;

pub const HCSN_LEASED_INPUT_WIDTH_V1: usize = 32;
pub const HCSN_LEASED_PROBE_WIDTH_V1: usize = 28;
pub const HCSN_LEASED_MEMORY_MODES_V1: usize = 15;
pub(super) const MEMORY_VALUES: usize = 4 * HCSN_LEASED_MEMORY_MODES_V1;

/// A complete biased affine projection, stored as exact F32 parameter bits.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnLeasedDenseV1 {
    pub(super) columns: usize,
    pub(super) weights: Vec<u32>,
    pub(super) bias: Vec<u32>,
}

impl HcsnLeasedDenseV1 {
    pub fn new(
        columns: usize,
        weights: Vec<f32>,
        bias: Vec<f32>,
    ) -> Result<Self, CellExecutionError> {
        if !(1..=256).contains(&columns)
            || !(1..=256).contains(&bias.len())
            || weights.len() != columns * bias.len()
            || weights.iter().chain(&bias).any(|v| !v.is_finite())
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        Ok(Self {
            columns,
            weights: weights.into_iter().map(f32::to_bits).collect(),
            bias: bias.into_iter().map(f32::to_bits).collect(),
        })
    }

    pub(super) fn project(&self, input: &[f64]) -> Vec<f64> {
        self.weights
            .chunks_exact(self.columns)
            .zip(&self.bias)
            .map(|(row, bias)| {
                let dot = row
                    .iter()
                    .zip(input)
                    .fold(0.0, |sum, (&w, &x)| sum + f64::from(f32::from_bits(w)) * x);
                dot + f64::from(f32::from_bits(*bias))
            })
            .collect()
    }

    fn encode(&self, bytes: &mut Vec<u8>) {
        for value in [self.columns as u64, self.bias.len() as u64] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in self.weights.iter().chain(&self.bias) {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
    }
}

/// All four dense sites of one leased renewal block; no omitted parameters.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnLeasedBlockV1 {
    pub drive: HcsnLeasedDenseV1,
    pub time: HcsnLeasedDenseV1,
    pub gate: HcsnLeasedDenseV1,
    pub out: HcsnLeasedDenseV1,
}

/// Exact-receipt state is explicit programmed knowledge, not learned semantics.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnLeasedReceiptModeV1 {
    Disabled,
    LatestNumericSign,
}

/// Internal event duration is distinct from elapsed physical seconds.
#[derive(Clone, Copy, Debug)]
pub struct HcsnLeasedDynamicsV1 {
    pub dt_min: f64,
    pub dt_max: f64,
    pub rms_epsilon: f64,
    pub initial_boundary: f64,
    pub initial_ready: f64,
    pub residual_scale: f64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Parameters {
    pub(super) width: usize,
    pub(super) input: HcsnLeasedDenseV1,
    pub(super) blocks: Vec<HcsnLeasedBlockV1>,
    pub(super) dynamics: [u64; 6],
    pub(super) readout: Vec<u32>,
    pub(super) rates: [u64; HCSN_LEASED_MEMORY_MODES_V1],
    pub(super) memory_weights: [u64; HCSN_LEASED_MEMORY_MODES_V1],
    pub(super) receipt: HcsnLeasedReceiptModeV1,
    pub(super) core: Digest32,
    pub(super) identity: Digest32,
    pub(super) head: Digest32,
}

/// Complete immutable leased stem. Cloning a Cell definition shares its weights.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnLeasedModelV1(pub(super) Arc<Parameters>);

impl HcsnLeasedModelV1 {
    pub fn new(
        input: HcsnLeasedDenseV1,
        blocks: Vec<HcsnLeasedBlockV1>,
        dynamics: HcsnLeasedDynamicsV1,
        readout: Vec<f32>,
        rates: [f64; HCSN_LEASED_MEMORY_MODES_V1],
        memory_weights: [f64; HCSN_LEASED_MEMORY_MODES_V1],
        receipt: HcsnLeasedReceiptModeV1,
    ) -> Result<Self, CellExecutionError> {
        let width = input.bias.len();
        let values = [
            dynamics.dt_min,
            dynamics.dt_max,
            dynamics.rms_epsilon,
            dynamics.initial_boundary,
            dynamics.initial_ready,
            dynamics.residual_scale,
        ];
        if input.columns != HCSN_LEASED_INPUT_WIDTH_V1
            || !(4..=256).contains(&width)
            || !(1..=8).contains(&blocks.len())
            || blocks.iter().any(|b| {
                [&b.drive, &b.time, &b.gate, &b.out]
                    .iter()
                    .any(|p| p.columns != width || p.bias.len() != width)
            })
            || values.iter().any(|v| !v.is_finite())
            || !(0.0 < values[0] && values[0] <= values[1])
            || values[2] <= 0.0
            || !(0.0..=1.0).contains(&values[3])
            || !(0.0..=1.0).contains(&values[4])
            || values[5] <= 0.0
            || readout.len() != HCSN_LEASED_PROBE_WIDTH_V1 * (width + 7)
            || readout.iter().any(|v| !v.is_finite())
            || rates
                .iter()
                .chain(&memory_weights)
                .any(|v| !v.is_finite() || *v <= 0.0)
            || (memory_weights.iter().sum::<f64>() - 1.0).abs() > 1e-12
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut parameters = Parameters {
            width,
            input,
            blocks,
            dynamics: values.map(f64::to_bits),
            readout: readout.into_iter().map(f32::to_bits).collect(),
            rates: rates.map(f64::to_bits),
            memory_weights: memory_weights.map(f64::to_bits),
            receipt,
            core: Digest32::ZERO,
            identity: Digest32::ZERO,
            head: Digest32::ZERO,
        };
        parameters.refresh_identities();
        Ok(Self(Arc::new(parameters)))
    }

    pub fn width(&self) -> usize {
        self.0.width
    }

    pub fn layers(&self) -> usize {
        self.0.blocks.len()
    }

    pub fn core_digest(&self) -> Digest32 {
        self.0.core
    }

    pub fn digest(&self) -> Digest32 {
        self.0.identity
    }

    pub fn readout_digest(&self) -> Digest32 {
        self.0.head
    }

    /// Construct an immutable candidate. This does not adopt it in a Cell owner.
    pub fn with_readout(&self, readout: Vec<f32>) -> Result<Self, CellExecutionError> {
        if readout.len() != self.0.readout.len() || readout.iter().any(|v| !v.is_finite()) {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut candidate = self.0.as_ref().clone();
        candidate.readout = readout.into_iter().map(f32::to_bits).collect();
        candidate.refresh_identities();
        Ok(Self(Arc::new(candidate)))
    }
}

impl Parameters {
    fn refresh_identities(&mut self) {
        let mut core = b"hepta.hcsn.leased.numeric32.normalized15.core.v1".to_vec();
        core.extend_from_slice(std::env::consts::ARCH.as_bytes());
        core.push(0);
        core.extend_from_slice(std::env::consts::OS.as_bytes());
        core.push(0);
        core.push(match self.receipt {
            HcsnLeasedReceiptModeV1::Disabled => 0,
            HcsnLeasedReceiptModeV1::LatestNumericSign => 1,
        });
        core.extend_from_slice(&(self.blocks.len() as u64).to_be_bytes());
        self.input.encode(&mut core);
        for block in &self.blocks {
            for projection in [&block.drive, &block.time, &block.gate, &block.out] {
                projection.encode(&mut core);
            }
        }
        for value in self
            .dynamics
            .iter()
            .chain(&self.rates)
            .chain(&self.memory_weights)
        {
            core.extend_from_slice(&value.to_be_bytes());
        }
        self.core = Digest32::of_bytes(&core);
        let mut head = b"hepta.hcsn.leased.probes28.readout.v1".to_vec();
        head.extend_from_slice(&(self.width as u64).to_be_bytes());
        for value in &self.readout {
            head.extend_from_slice(&value.to_be_bytes());
        }
        self.head = Digest32::of_bytes(&head);
        let mut identity = b"hepta.hcsn.leased.model.v1".to_vec();
        identity.extend_from_slice(self.core.as_array());
        identity.extend_from_slice(self.head.as_array());
        self.identity = Digest32::of_bytes(&identity);
    }
}
