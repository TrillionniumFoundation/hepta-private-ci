//! A bounded streaming hold register and authenticated numeric message codec.
//! This explicit profile changes the representation; it is not an HCSN PDE.
//! Caller keys and scope digests describe a channel, not consent or authority.
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::error::Error;
use std::fmt;

pub const SPARSE_MEMORY_HOLD_PROFILE_V1: &str = "hepta.neuron.sparse-memory-hold-q24-message-v1";
pub const SPARSE_MEMORY_PACKET_BYTES_V1: usize = 116;
const Q: i32 = 1 << 24;
const TICKS: u8 = 40;

mod deadline;
pub use deadline::SparseMemoryDeadlineObservationV1;
pub use deadline::SparseMemoryDeadlineReceiverV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SparseMemoryPolicyV1 {
    EveryTick,
    Heartbeat,
    FirstEvent,
    FirstEventRetry,
}
impl SparseMemoryPolicyV1 {
    fn sends(self, flags: u16) -> bool {
        match self {
            Self::EveryTick => true,
            Self::Heartbeat => flags & 1 != 0,
            Self::FirstEvent => flags & 3 != 0,
            Self::FirstEventRetry => flags & 7 != 0,
        }
    }
}

/// One source sees only its own current value/availability pair. Emission uses
/// prior state, before consuming that input. Only the first arrival triggers
/// event/retry; this is not a general reliable multi-event session protocol.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SparseMemorySourceV1 {
    source: u8,
    policy: SparseMemoryPolicyV1,
    tick: u8,
    sequence: u16,
    first_arrival: Option<u8>,
    value: [i32; 2],
}
impl SparseMemorySourceV1 {
    pub fn new(source: u8, policy: SparseMemoryPolicyV1) -> Result<Self, SparseMemoryErrorV1> {
        if source >= 7 {
            return Err(SparseMemoryErrorV1::Identity);
        }
        Ok(Self {
            source,
            policy,
            tick: 0,
            sequence: 0,
            first_arrival: None,
            value: [0; 2],
        })
    }

    pub fn advance(
        &mut self,
        input: [i32; 2],
    ) -> Result<Option<SparseMemoryFrameV1>, SparseMemoryErrorV1> {
        if self.tick >= TICKS {
            return Err(SparseMemoryErrorV1::Exhausted);
        }
        validate_value(input)?;
        let flags = u16::from(self.tick.is_multiple_of(8))
            | (u16::from(
                self.first_arrival
                    .is_some_and(|first| self.tick == first + 1),
            ) << 1)
            | (u16::from(
                self.first_arrival
                    .is_some_and(|first| self.tick == first + 2),
            ) << 2);
        let emitted = if self.policy.sends(flags) {
            self.sequence += 1;
            Some(SparseMemoryFrameV1 {
                source: self.source,
                sequence: self.sequence,
                tick: self.tick,
                flags,
                value: self.value,
            })
        } else {
            None
        };
        if input[1] == Q {
            self.value = input;
            self.first_arrival.get_or_insert(self.tick);
        }
        self.tick += 1;
        Ok(emitted)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SparseMemoryFrameV1 {
    source: u8,
    sequence: u16,
    tick: u8,
    flags: u16,
    value: [i32; 2],
}
impl SparseMemoryFrameV1 {
    pub fn tick(&self) -> u8 {
        self.tick
    }
    pub fn flags(&self) -> u16 {
        self.flags
    }

    /// HMAC-SHA256 with an explicit 32-byte caller key. Domain identity must be
    /// chosen independently of future inputs if a causal channel claim is made.
    pub fn encode(
        &self,
        scope: Digest32,
        profile: Digest32,
        key: &[u8; 32],
    ) -> Result<[u8; SPARSE_MEMORY_PACKET_BYTES_V1], SparseMemoryErrorV1> {
        if scope.is_zero() || profile.is_zero() {
            return Err(SparseMemoryErrorV1::Domain);
        }
        let mut raw = [0; SPARSE_MEMORY_PACKET_BYTES_V1];
        raw[..4].copy_from_slice(b"HNM1");
        raw[4] = self.source;
        raw[5] = 7;
        raw[6..8].copy_from_slice(&self.sequence.to_le_bytes());
        raw[8..10].copy_from_slice(&u16::from(self.tick).to_le_bytes());
        raw[10..12].copy_from_slice(&self.flags.to_le_bytes());
        raw[12..44].copy_from_slice(scope.as_array());
        raw[44..76].copy_from_slice(profile.as_array());
        raw[76..80].copy_from_slice(&self.value[0].to_le_bytes());
        raw[80..84].copy_from_slice(&self.value[1].to_le_bytes());
        let tag = authenticate(key, &raw[..84]);
        raw[84..].copy_from_slice(tag.as_array());
        Ok(raw)
    }
}

/// Private replay state for exactly two selected links. All input rejection
/// precedes mutation. The receipt is numerical data and always DENY_ALL.
#[derive(Clone, Eq, PartialEq)]
pub struct SparseMemoryReceiverV1 {
    selected: [u8; 2],
    scope: Digest32,
    profile: Digest32,
    keys: [[u8; 32]; 2],
    sequences: [u16; 2],
    values: [[i32; 2]; 2],
    accepted: u16,
}
impl fmt::Debug for SparseMemoryReceiverV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("SparseMemoryReceiverV1")
            .field("selected", &self.selected)
            .field("scope", &self.scope)
            .field("profile", &self.profile)
            .field("sequences", &self.sequences)
            .field("values", &self.values)
            .field("accepted", &self.accepted)
            .finish_non_exhaustive()
    }
}
impl SparseMemoryReceiverV1 {
    pub fn new(
        selected: [u8; 2],
        scope: Digest32,
        profile: Digest32,
        keys: [[u8; 32]; 2],
    ) -> Result<Self, SparseMemoryErrorV1> {
        if selected[0] >= selected[1] || selected[1] >= 7 {
            return Err(SparseMemoryErrorV1::Identity);
        }
        if scope.is_zero() || profile.is_zero() {
            return Err(SparseMemoryErrorV1::Domain);
        }
        Ok(Self {
            selected,
            scope,
            profile,
            keys,
            sequences: [0; 2],
            values: [[0; 2]; 2],
            accepted: 0,
        })
    }

    pub fn accept(&mut self, raw: &[u8], now: u8) -> Result<(), SparseMemoryErrorV1> {
        self.accept_with_deadline(raw, u16::from(now), 39)
    }

    fn accept_with_deadline(
        &mut self,
        raw: &[u8],
        now: u16,
        receive_deadline: u16,
    ) -> Result<(), SparseMemoryErrorV1> {
        if raw.len() != SPARSE_MEMORY_PACKET_BYTES_V1 {
            return Err(SparseMemoryErrorV1::Packet);
        }
        let slot = self
            .selected
            .iter()
            .position(|source| *source == raw[4])
            .ok_or(SparseMemoryErrorV1::Identity)?;
        let expected = authenticate(&self.keys[slot], &raw[..84]);
        let mismatch = expected
            .as_array()
            .iter()
            .zip(&raw[84..])
            .fold(0, |v, (a, b)| v | (a ^ b));
        if mismatch != 0 {
            return Err(SparseMemoryErrorV1::Authentication);
        }
        let sequence = u16::from_le_bytes(
            raw[6..8]
                .try_into()
                .map_err(|_| SparseMemoryErrorV1::Packet)?,
        );
        let tick = u16::from_le_bytes(
            raw[8..10]
                .try_into()
                .map_err(|_| SparseMemoryErrorV1::Packet)?,
        );
        let flags = u16::from_le_bytes(
            raw[10..12]
                .try_into()
                .map_err(|_| SparseMemoryErrorV1::Packet)?,
        );
        if &raw[..4] != b"HNM1" || raw[5] != 7 || flags > 7 {
            return Err(SparseMemoryErrorV1::Packet);
        }
        if &raw[12..44] != self.scope.as_array() || &raw[44..76] != self.profile.as_array() {
            return Err(SparseMemoryErrorV1::Domain);
        }
        if now > receive_deadline
            || tick >= u16::from(TICKS)
            || tick > now
            || !(1..=u16::from(TICKS)).contains(&sequence)
        {
            return Err(SparseMemoryErrorV1::Time);
        }
        if sequence <= self.sequences[slot] {
            return Err(SparseMemoryErrorV1::Replay);
        }
        let value = [
            i32::from_le_bytes(
                raw[76..80]
                    .try_into()
                    .map_err(|_| SparseMemoryErrorV1::Packet)?,
            ),
            i32::from_le_bytes(
                raw[80..84]
                    .try_into()
                    .map_err(|_| SparseMemoryErrorV1::Packet)?,
            ),
        ];
        validate_value(value)?;
        self.sequences[slot] = sequence;
        self.values[slot] = value;
        self.accepted += 1;
        Ok(())
    }

    pub fn observation(&self) -> SparseMemoryObservationV1 {
        SparseMemoryObservationV1 {
            features_q24: [
                i64::from(self.values[0][0]),
                i64::from(self.values[0][1]),
                i64::from(self.values[1][0]),
                i64::from(self.values[1][1]),
            ],
            accepted_packets: self.accepted,
            authority: AuthorityPosture::DENY_ALL,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SparseMemoryObservationV1 {
    pub features_q24: [i64; 4],
    pub accepted_packets: u16,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SparseMemoryErrorV1 {
    Identity,
    Domain,
    Packet,
    Authentication,
    Time,
    Replay,
    Value,
    Exhausted,
}
impl fmt::Display for SparseMemoryErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for SparseMemoryErrorV1 {}

fn validate_value(value: [i32; 2]) -> Result<(), SparseMemoryErrorV1> {
    if i64::from(value[0]).abs() > i64::from(3 * Q / 2)
        || ![0, Q].contains(&value[1])
        || (value[1] == 0 && value[0] != 0)
    {
        return Err(SparseMemoryErrorV1::Value);
    }
    Ok(())
}
fn authenticate(key: &[u8; 32], body: &[u8]) -> Digest32 {
    let mut inner = vec![0x36; 64];
    let mut outer = vec![0x5c; 64];
    for (i, byte) in key.iter().enumerate() {
        inner[i] ^= byte;
        outer[i] ^= byte;
    }
    inner.extend_from_slice(body);
    outer.extend_from_slice(Digest32::of_bytes(&inner).as_array());
    Digest32::of_bytes(&outer)
}

#[cfg(test)]
#[path = "sparse_memory_hold_tests.rs"]
mod tests;
