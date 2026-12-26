// Standalone arithmetic oracle. The complete predict method below is copied
// verbatim from the exact original source recorded in binary64_affine_original_source.json.
// The raw oracle uses only identity equality, ordered feature placement and that method;
// the complete original loader and authority tests remain real consumer obligations.
use std::io::Read;
use std::io::Write;
use std::io::{self};

type Digest32 = [u8; 32];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ObservationLaw {
    LegacyStepInitialActiveRisk,
    PhysicalStepFullPopulationRisk,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct FeatureOrigin {
    pub graph: Digest32,
    pub base_checkpoint: Digest32,
    pub observation_law: ObservationLaw,
}

#[derive(Clone, Copy, Debug)]
pub struct FrozenFlowRow {
    pub expected_event_count: f64,
    pub marked_event_count: [f64; 2],
    pub initial_active_first_risk: f64,
    pub margin: f64,
    pub occupation_rate: f64,
    pub continuation_value: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReadoutError {
    Size,
    Identity,
    Schema,
    Geometry,
    FrozenFlow,
    NonFinite,
}

#[derive(Debug)]
pub struct HcsnShadowReadoutV1 {
    origin: FeatureOrigin,
    weight: [f64; 7],
    bias: f64,
}

#[rustfmt::skip]
impl HcsnShadowReadoutV1 {
    pub fn predict(&self, origin: FeatureOrigin, row: FrozenFlowRow) -> Result<f64, ReadoutError> {
        if origin != self.origin {
            return Err(ReadoutError::Identity);
        }
        let x = [
            row.expected_event_count,
            row.marked_event_count[0],
            row.marked_event_count[1],
            row.initial_active_first_risk,
            row.margin,
            row.occupation_rate,
            row.continuation_value,
        ];
        let y = self
            .weight
            .iter()
            .zip(x)
            .fold(self.bias, |acc, (w, v)| acc + w * v);
        if y.is_finite() {
            Ok(y)
        } else {
            Err(ReadoutError::NonFinite)
        }
    }
}

fn origin() -> FeatureOrigin {
    FeatureOrigin {
        graph: [1; 32],
        base_checkpoint: [2; 32],
        observation_law: ObservationLaw::LegacyStepInitialActiveRisk,
    }
}

fn row(values: [f64; 7]) -> FrozenFlowRow {
    FrozenFlowRow {
        expected_event_count: values[0],
        marked_event_count: [values[1], values[2]],
        initial_active_first_risk: values[3],
        margin: values[4],
        occupation_rate: values[5],
        continuation_value: values[6],
    }
}

#[inline(never)]
fn binary(op: u64, a: f64, b: f64) -> f64 {
    match op {
        0 => a + b,
        1 => a * b,
        _ => panic!("unexpected binary opcode"),
    }
}

fn evaluate(frame: &[u8]) -> (u64, u64) {
    assert!(frame.len() == 24 || frame.len() == 128);
    let words: Vec<_> = frame
        .chunks_exact(8)
        .map(|part| u64::from_le_bytes(part.try_into().unwrap()))
        .collect();
    let value = if frame.len() == 24 {
        binary(words[0], f64::from_bits(words[1]), f64::from_bits(words[2]))
    } else {
        assert_eq!(words[0], 2);
        let model = HcsnShadowReadoutV1 {
            origin: origin(),
            weight: std::array::from_fn(|i| f64::from_bits(words[2 + i])),
            bias: f64::from_bits(words[1]),
        };
        let values = std::array::from_fn(|i| f64::from_bits(words[9 + i]));
        match model.predict(origin(), row(values)) {
            Ok(value) => value,
            Err(ReadoutError::NonFinite) => return (0xffff_fffc, 0),
            Err(error) => panic!("unexpected original arithmetic error: {error:?}"),
        }
    };
    if value.is_finite() {
        (8, value.to_bits())
    } else {
        (0xffff_fffc, 0)
    }
}

fn main() {
    #[allow(deprecated)]
    let mxcsr = unsafe { core::arch::x86_64::_mm_getcsr() };
    assert_eq!(
        mxcsr & ((3 << 13) | (1 << 15) | (1 << 6)),
        0,
        "original oracle requires round-to-nearest-even and gradual underflow"
    );
    let model = HcsnShadowReadoutV1 {
        origin: origin(),
        weight: [f64::MAX; 7],
        bias: f64::MAX,
    };
    let wrong = FeatureOrigin {
        graph: [3; 32],
        ..origin()
    };
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, f64::MAX] {
        assert_eq!(
            model.predict(wrong, row([value; 7])),
            Err(ReadoutError::Identity)
        );
    }
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes).unwrap();
    let mut cursor = 0;
    let mut output = io::BufWriter::new(io::stdout().lock());
    while cursor < bytes.len() {
        assert!(cursor + 4 <= bytes.len());
        let length = u32::from_le_bytes(bytes[cursor..cursor + 4].try_into().unwrap()) as usize;
        cursor += 4;
        assert!((length == 24 || length == 128) && cursor + length <= bytes.len());
        let (status, bits) = evaluate(&bytes[cursor..cursor + length]);
        output.write_all(&status.to_le_bytes()).unwrap();
        output.write_all(&bits.to_le_bytes()).unwrap();
        cursor += length;
    }
    assert_eq!(cursor, bytes.len());
    output.flush().unwrap();
}
