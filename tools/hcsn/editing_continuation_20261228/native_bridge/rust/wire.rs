//! Exact Float32 producer frames. Expected pins must come from the caller.
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

pub type Result<T> = std::result::Result<T, String>;
pub const Q24: i64 = 1 << 24;

#[derive(Clone, Debug, Deserialize, Serialize, Eq, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Context {
    pub checkpoint: String,
    pub source: String,
    pub profile: String,
    pub session: String,
    pub generation: u64,
    pub start_event: u64,
    pub steps: usize,
    pub width: usize,
    pub before_state: String,
    pub after_state: String,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Frame {
    pub schema: String,
    pub context: Context,
    pub inputs: Vec<u32>,
    pub hidden: Vec<u32>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Projection {
    pub schema: String,
    pub checkpoint: String,
    pub source: String,
    pub profile: String,
    pub head: String,
    pub width: usize,
    pub outputs: usize,
    pub weights: Vec<u32>,
    pub bias: Vec<u32>,
}

pub fn require(value: bool, message: &str) -> Result<()> {
    if value {
        Ok(())
    } else {
        Err(message.to_string())
    }
}

pub fn pin(value: &str) -> Result<Digest32> {
    let digest: Digest32 = value.parse().map_err(|_| "invalid digest".to_string())?;
    require(!digest.is_zero(), "zero digest")?;
    Ok(digest)
}

pub fn q24(bits: u32, bound: f64) -> Result<i64> {
    let value = f64::from(f32::from_bits(bits));
    require(value.is_finite() && value.abs() <= bound, "Float32 range")?;
    Ok((value * Q24 as f64).round_ties_even() as i64)
}

pub fn verified<T: serde::de::DeserializeOwned>(
    raw: &[u8],
    expected: &str,
    limit: usize,
) -> Result<T> {
    require(
        raw.len() <= limit && Digest32::of_bytes(raw) == pin(expected)?,
        "raw artifact pin",
    )?;
    serde_json::from_slice(raw).map_err(|error| error.to_string())
}

impl Frame {
    pub fn decode(raw: &[u8], expected: &str, context: &Context) -> Result<Self> {
        let frame: Self = verified(raw, expected, 1_048_576)?;
        require(
            frame.schema == "hepta.hcsn.native-event-frame.v1" && frame.context == *context,
            "frame context",
        )?;
        require(
            (1..=64).contains(&context.steps) && (1..=1024).contains(&context.width),
            "frame dimensions",
        )?;
        require(
            context
                .start_event
                .checked_add(context.steps as u64)
                .is_some_and(|end| end < 1 << 63),
            "event interval",
        )?;
        Generation::new(context.generation).map_err(|error| error.to_string())?;
        StableId::new(context.session.clone()).map_err(|error| error.to_string())?;
        for value in [
            &context.checkpoint,
            &context.source,
            &context.profile,
            &context.before_state,
            &context.after_state,
        ] {
            pin(value)?;
        }
        require(
            frame.inputs.len() == context.steps * 32
                && frame.hidden.len() == context.steps * context.width,
            "frame array shape",
        )?;
        for bits in &frame.inputs {
            q24(*bits, 1.0)?;
        }
        for bits in &frame.hidden {
            q24(*bits, 8.0)?;
        }
        Ok(frame)
    }

    /// Complete causal input identity. Outputs/final state stay in the frame pin,
    /// so differing outputs under identical input cannot evade cache conflict.
    pub fn input_digest(&self, row: usize) -> Result<Digest32> {
        require(row < self.context.steps, "row index")?;
        let c = &self.context;
        let mut bytes = b"hepta.hcsn.native-event-input.v1\0".to_vec();
        for value in [&c.checkpoint, &c.source, &c.profile, &c.before_state] {
            bytes.extend_from_slice(pin(value)?.as_array());
        }
        bytes.extend_from_slice(&(c.session.len() as u32).to_be_bytes());
        bytes.extend_from_slice(c.session.as_bytes());
        for value in [
            c.generation,
            c.start_event,
            c.steps as u64,
            c.width as u64,
            row as u64,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in &self.inputs {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        Ok(Digest32::of_bytes(&bytes))
    }
}

impl Projection {
    pub fn decode(raw: &[u8], expected: &str, frame: &Frame) -> Result<Self> {
        let projection: Self = verified(raw, expected, 8_388_608)?;
        let c = &frame.context;
        require(
            projection.schema == "hepta.hcsn.native-act-projection.v1"
                && projection.checkpoint == c.checkpoint
                && projection.source == c.source
                && projection.profile == c.profile
                && projection.width == c.width
                && projection.head == "ACT",
            "projection context",
        )?;
        require(
            (1..=512).contains(&projection.outputs)
                && projection.weights.len() == c.width * projection.outputs
                && projection.bias.len() == projection.outputs,
            "projection dimensions",
        )?;
        for value in projection.weights.iter().chain(&projection.bias) {
            q24(*value, 8.0)?;
        }
        Ok(projection)
    }
}
