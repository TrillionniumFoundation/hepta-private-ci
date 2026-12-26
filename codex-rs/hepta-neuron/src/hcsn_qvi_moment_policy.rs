//! Frozen full-net-return moment heads for the independent 71-unit QVI profile.
//! Binds the actual output model and the frozen backward continuation chain.
use codex_hepta_types::Digest32;

use crate::HCSN_QVI_OUTPUT_EXITS_V1;
use crate::HCSN_QVI_OUTPUT_UNIT_PRICE_V1;
use crate::HcsnQviOutputErrorV1;
use crate::HcsnQviOutputModelV1;

pub const HCSN_QVI_CONTROL_FEATURES_V1: usize = 415;
pub const HCSN_QVI_CONTROL_BUDGET_V1: usize = 71;
pub const HCSN_QVI_CONTROL_PROFILE_V1: &str =
    "hepta.hcsn.qvi.control.v1.HCSNC001.f64le.visible-415.eta-4.budget-71.emit-continue";
const MAGIC: &[u8; 8] = b"HCSNC001";
const ETA: f64 = 4.0;
const LOW: f64 = -0.0355;
const HIGH: f64 = 1.0;
const MAX_BYTES: usize = 65_536;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviControlErrorV1 {
    Envelope,
    Profile,
    ModelBinding,
    Parameters,
    ChildPolicyBinding,
    Prediction,
    Budget,
    Output(HcsnQviOutputErrorV1),
}
impl std::fmt::Display for HcsnQviControlErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "QVI moment control rejected: {self:?}")
    }
}
impl std::error::Error for HcsnQviControlErrorV1 {}
impl From<HcsnQviOutputErrorV1> for HcsnQviControlErrorV1 {
    fn from(value: HcsnQviOutputErrorV1) -> Self {
        Self::Output(value)
    }
}

#[derive(Clone, Debug)]
struct Stage {
    target_policy_id: String,
    center: [f64; HCSN_QVI_CONTROL_FEATURES_V1],
    scale: [f64; HCSN_QVI_CONTROL_FEATURES_V1],
    coefficients: Vec<f64>,
    digest: Digest32,
}
impl Stage {
    fn words(&self) -> impl Iterator<Item = &f64> {
        self.center
            .iter()
            .chain(&self.scale)
            .chain(&self.coefficients)
    }
}

#[derive(Clone, Debug)]
pub struct HcsnQviVisibleMomentPolicyV1 {
    model_digest: Digest32,
    model_checkpoint_digest: Digest32,
    checkpoint_digest: Digest32,
    ridge: u32,
    stages: [Stage; 4],
    digest: Digest32,
}

struct Reader<'a> {
    bytes: &'a [u8],
    position: usize,
}
impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], HcsnQviControlErrorV1> {
        let end = self
            .position
            .checked_add(N)
            .ok_or(HcsnQviControlErrorV1::Envelope)?;
        let slice = self
            .bytes
            .get(self.position..end)
            .ok_or(HcsnQviControlErrorV1::Envelope)?;
        self.position = end;
        slice
            .try_into()
            .map_err(|_| HcsnQviControlErrorV1::Envelope)
    }
    fn u32(&mut self) -> Result<u32, HcsnQviControlErrorV1> {
        Ok(u32::from_be_bytes(self.take()?))
    }
    fn f64(&mut self) -> Result<f64, HcsnQviControlErrorV1> {
        Ok(f64::from_le_bytes(self.take()?))
    }
    fn string(&mut self) -> Result<String, HcsnQviControlErrorV1> {
        let length = self.u32()? as usize;
        if !(1..=512).contains(&length) {
            return Err(HcsnQviControlErrorV1::Envelope);
        }
        let end = self
            .position
            .checked_add(length)
            .ok_or(HcsnQviControlErrorV1::Envelope)?;
        let slice = self
            .bytes
            .get(self.position..end)
            .ok_or(HcsnQviControlErrorV1::Envelope)?;
        self.position = end;
        std::str::from_utf8(slice)
            .map(str::to_owned)
            .map_err(|_| HcsnQviControlErrorV1::Envelope)
    }
}

impl HcsnQviVisibleMomentPolicyV1 {
    /// Validate the frozen artifact and model before any physical execution.
    pub fn decode(
        bytes: &[u8],
        model: &HcsnQviOutputModelV1,
    ) -> Result<Self, HcsnQviControlErrorV1> {
        if bytes.len() > MAX_BYTES {
            return Err(HcsnQviControlErrorV1::Envelope);
        }
        let mut reader = Reader { bytes, position: 0 };
        if &reader.take::<8>()? != MAGIC || reader.u32()? != 1 {
            return Err(HcsnQviControlErrorV1::Envelope);
        }
        let ridge = reader.u32()?;
        if ridge > 2 {
            return Err(HcsnQviControlErrorV1::Profile);
        }
        let model_digest = Digest32::from_array(reader.take()?);
        let model_checkpoint_digest = Digest32::from_array(reader.take()?);
        let checkpoint_digest = Digest32::from_array(reader.take()?);
        if model_digest != model.digest()
            || model_checkpoint_digest != model.parameters().checkpoint_digest
            || checkpoint_digest.is_zero()
        {
            return Err(HcsnQviControlErrorV1::ModelBinding);
        }
        for expected in [ETA, LOW, HIGH] {
            if reader.f64()?.to_bits() != expected.to_bits() {
                return Err(HcsnQviControlErrorV1::Profile);
            }
        }
        if reader.u32()? != HCSN_QVI_CONTROL_BUDGET_V1 as u32
            || reader.u32()? != 64
            || reader.f64()?.to_bits() != HCSN_QVI_OUTPUT_UNIT_PRICE_V1.to_bits()
            || reader.u32()? != 1
            || reader.u32()? != 4
        {
            return Err(HcsnQviControlErrorV1::Profile);
        }
        let mut stages = Vec::with_capacity(HCSN_QVI_OUTPUT_EXITS_V1.len());
        for (index, depth) in HCSN_QVI_OUTPUT_EXITS_V1.iter().enumerate() {
            let actions = if index == 3 { 1 } else { 2 };
            if reader.u32()? != *depth as u32 || reader.u32()? != actions as u32 {
                return Err(HcsnQviControlErrorV1::Profile);
            }
            let target_policy_id = reader.string()?;
            let mut center = [0.0; HCSN_QVI_CONTROL_FEATURES_V1];
            let mut scale = center;
            let mut coefficients = vec![0.0; (HCSN_QVI_CONTROL_FEATURES_V1 + 1) * actions];
            for value in center.iter_mut().chain(&mut scale).chain(&mut coefficients) {
                *value = reader.f64()?;
            }
            let mut stage = Stage {
                target_policy_id,
                center,
                scale,
                coefficients,
                digest: Digest32::ZERO,
            };
            if stage.words().any(|v| !v.is_finite()) || stage.scale.iter().any(|v| *v <= 0.0) {
                return Err(HcsnQviControlErrorV1::Parameters);
            }
            let mut identity_bytes = stage.target_policy_id.as_bytes().to_vec();
            for value in stage.words() {
                identity_bytes.extend_from_slice(&value.to_le_bytes());
            }
            stage.digest = Digest32::of_bytes(&identity_bytes);
            stages.push(stage);
        }
        if reader.position != bytes.len() {
            return Err(HcsnQviControlErrorV1::Envelope);
        }
        let ridge_text = ["0.1", "1.0", "10.0"][ridge as usize];
        for index in (0..4).rev() {
            let child = if index == 3 {
                "terminal-Emit".to_owned()
            } else {
                stages[index + 1].digest.to_string()
            };
            let depth = HCSN_QVI_OUTPUT_EXITS_V1[index];
            let expected = format!(
                "model:{model_checkpoint_digest};depth:{depth};ridge:{ridge_text};child:{child}"
            );
            if stages[index].target_policy_id != expected {
                return Err(HcsnQviControlErrorV1::ChildPolicyBinding);
            }
        }
        Ok(Self {
            model_digest,
            model_checkpoint_digest,
            checkpoint_digest,
            ridge,
            stages: stages
                .try_into()
                .map_err(|_| HcsnQviControlErrorV1::Envelope)?,
            digest: Digest32::of_bytes(bytes),
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    pub fn encode(&self) -> Vec<u8> {
        let mut bytes = MAGIC.to_vec();
        bytes.extend_from_slice(&1_u32.to_be_bytes());
        bytes.extend_from_slice(&self.ridge.to_be_bytes());
        for digest in [
            self.model_digest,
            self.model_checkpoint_digest,
            self.checkpoint_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [ETA, LOW, HIGH] {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        bytes.extend_from_slice(&(HCSN_QVI_CONTROL_BUDGET_V1 as u32).to_be_bytes());
        bytes.extend_from_slice(&64_u32.to_be_bytes());
        bytes.extend_from_slice(&HCSN_QVI_OUTPUT_UNIT_PRICE_V1.to_le_bytes());
        bytes.extend_from_slice(&1_u32.to_be_bytes());
        bytes.extend_from_slice(&4_u32.to_be_bytes());
        for (index, stage) in self.stages.iter().enumerate() {
            bytes.extend_from_slice(&(HCSN_QVI_OUTPUT_EXITS_V1[index] as u32).to_be_bytes());
            let actions = if index == 3 { 1_u32 } else { 2_u32 };
            bytes.extend_from_slice(&actions.to_be_bytes());
            bytes.extend_from_slice(&(stage.target_policy_id.len() as u32).to_be_bytes());
            bytes.extend_from_slice(stage.target_policy_id.as_bytes());
            for value in stage.words() {
                bytes.extend_from_slice(&value.to_le_bytes());
            }
        }
        bytes
    }
}

#[path = "hcsn_qvi_moment_control.rs"]
mod control;
pub use control::HcsnQviControlActionV1;
pub use control::HcsnQviControlDecisionV1;
pub use control::HcsnQviControlledOutputV1;

#[cfg(test)]
#[path = "hcsn_qvi_moment_policy_tests.rs"]
mod tests;
