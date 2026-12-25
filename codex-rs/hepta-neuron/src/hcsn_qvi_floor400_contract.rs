//! Separate cap40 protocol. An external return is a quote, never a physical receipt.
use crate::HcsnQviBoundaryOutputErrorV2;
use crate::HcsnQviObservedImageV1;
use codex_hepta_types::Digest32;

pub const HCSN_QVI_FLOOR400_PROFILE_V1: &str =
    "hepta.hcsn.qvi.floor400.v1.rust-carry.ipc-hia-u8-u32.innovation.cap40";
pub const HCSN_QVI_FLOOR400_REQUEST_BYTES_V1: usize = 656;
pub const HCSN_QVI_FLOOR400_REPLY_BYTES_V1: usize = 80;
pub const HCSN_QVI_FLOOR400_MODEL_BYTES_V1: usize = 1952;
pub const HCSN_QVI_FLOOR400_BUDGET_V1: usize = 40;
pub const HCSN_QVI_FLOOR400_NATIVE_SHA256_V1: &str =
    "d9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68";
pub(crate) const SELECTED_MODEL: &str =
    "d306732754ad041be15fb9f360b9ca7f81413b3691ca8dd39006e7799d5763f9";
pub(crate) const SELECTED_POLICY: &str =
    "cab6665c8753aa58e7739ee3c3a7782bb29d089f54e486156b927b0785136f74";
pub(crate) const ORIGINAL_ARRAYS: &str =
    "f895b11e9c9915d82e3bc5ea9a835fa9a971152d61e1b19bc0058130975f4d0f";
pub(crate) const OBSERVED_WORDS: &str =
    "c95994a28ba54bca32bd2272165b91ddb38e309d49abc4c87ff32a12c3925689";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HcsnQviFloor400ErrorV1 {
    Envelope,
    Binding,
    Budget,
    RandomVariate,
    UnknownContext,
    Reply,
    Transport,
    SessionIdentity,
    Numerical,
    Invariant,
    Output(HcsnQviBoundaryOutputErrorV2),
}

impl std::fmt::Display for HcsnQviFloor400ErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "Floor400 rejected: {self:?}")
    }
}
impl std::error::Error for HcsnQviFloor400ErrorV1 {}

pub(crate) fn digest_word(bytes: &[u8]) -> Digest32 {
    let mut word = [0; 32];
    word.copy_from_slice(bytes);
    Digest32::from_array(word)
}

pub(crate) fn float_word(bytes: &[u8]) -> f64 {
    let mut word = [0; 8];
    word.copy_from_slice(bytes);
    f64::from_le_bytes(word)
}

/// The request carries observations and variates, never a state or a route.
#[derive(Clone, Debug)]
pub struct HcsnQviFloor400RequestV1 {
    pub(crate) digest: Digest32,
    pub(crate) expected_output: Digest32,
    pub(crate) expected_floor: Digest32,
    pub(crate) input: HcsnQviObservedImageV1,
    pub(crate) buckets: [u8; 2],
    pub(crate) innovations: [f64; 2],
    pub(crate) token_uniform: f64,
}

impl HcsnQviFloor400RequestV1 {
    pub fn decode(bytes: &[u8]) -> Result<Self, HcsnQviFloor400ErrorV1> {
        if bytes.len() != HCSN_QVI_FLOOR400_REQUEST_BYTES_V1
            || &bytes[..8] != b"HCSNFQ01"
            || bytes[8..12] != 1_u32.to_be_bytes()
            || bytes[626..632] != [0; 6]
        {
            return Err(HcsnQviFloor400ErrorV1::Envelope);
        }
        if bytes[12..16] != 40_u32.to_be_bytes() {
            return Err(HcsnQviFloor400ErrorV1::Budget);
        }
        let input = HcsnQviObservedImageV1 {
            source_digest: digest_word(&bytes[16..48]),
            pixels: std::array::from_fn(|i| float_word(&bytes[112 + 8 * i..120 + 8 * i])),
        };
        let innovations = [float_word(&bytes[632..640]), float_word(&bytes[640..648])];
        let token_uniform = float_word(&bytes[648..656]);
        if bytes[624] > 15
            || bytes[625] > 15
            || innovations
                .iter()
                .chain(std::iter::once(&token_uniform))
                .any(|u| !u.is_finite() || !(0.0..1.0).contains(u))
        {
            return Err(HcsnQviFloor400ErrorV1::RandomVariate);
        }
        Ok(Self {
            digest: Digest32::of_bytes(bytes),
            expected_output: digest_word(&bytes[48..80]),
            expected_floor: digest_word(&bytes[80..112]),
            input,
            buckets: [bytes[624], bytes[625]],
            innovations,
            token_uniform,
        })
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }
}

/// Exact response bytes from the frozen bridge. Identity checks do not by
/// themselves attest that a particular ELF executed; its independent journal does.
#[derive(Clone, Copy, Debug)]
pub struct HcsnQviFloor400ReplyV1 {
    pub(crate) challenge: Digest32,
    pub(crate) code: u8,
    pub(crate) word: u32,
    pub(crate) artifact: Digest32,
}

impl HcsnQviFloor400ReplyV1 {
    pub fn decode(bytes: &[u8]) -> Result<Self, HcsnQviFloor400ErrorV1> {
        if bytes.len() != HCSN_QVI_FLOOR400_REPLY_BYTES_V1
            || &bytes[..8] != b"HCSNFR01"
            || bytes[41..44] != [0; 3]
        {
            return Err(HcsnQviFloor400ErrorV1::Envelope);
        }
        let mut word = [0; 4];
        word.copy_from_slice(&bytes[44..48]);
        Ok(Self {
            challenge: digest_word(&bytes[8..40]),
            code: bytes[40],
            word: u32::from_le_bytes(word),
            artifact: digest_word(&bytes[48..80]),
        })
    }
}

/// Independent integer transition contract for the retained native symbol.
pub(crate) fn quoted_word(code: u8) -> Option<u32> {
    let bucket = u32::from(code % 16);
    let horizon = u32::from((code / 16) % 4);
    let reserve = code / 64;
    if reserve == 0 || horizon > 2 {
        return None;
    }
    let budget = [3, 21, 39][usize::from(reserve - 1)];
    if budget < 3 + 18 * horizon {
        return None;
    }
    let action = if horizon == 0 || bucket < 14 {
        0
    } else {
        bucket - 13
    };
    if action == 0 {
        Some(16 * (budget - 3) + 1024)
    } else {
        Some(action + 4 * (horizon - 1) + 16 * (budget - 18))
    }
}
