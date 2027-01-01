//! Fixed borrowed-buffer boundary for the HIA cart state machine.
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::super::CART_Q24_SCALE;
use super::super::CartCommandV1;
use super::super::CartControlMode;
use super::super::CartError;
use super::super::CartSensorProfileV1;
use super::super::CartStateV1;
use super::super::SyntheticCartObservationV1;

const SOURCE_BYTES: usize = 928;
const REPLY_BYTES: usize = 1280;

#[derive(Clone, Copy)]
#[repr(u64)]
pub(super) enum Operation {
    ValidateState = 0,
    NewPlant = 1,
    Command = 2,
    Advance = 3,
    ReadSensor = 4,
    NewIo = 5,
    DispatchIo = 6,
    ProfileDigest = 7,
    ObservationDigest = 8,
    CommandDigest = 9,
    Emergency = 10,
}

pub(super) struct Packet {
    operation: Operation,
    bytes: [u8; SOURCE_BYTES],
}

pub(super) struct Reply {
    pub(super) status: u64,
    pub(super) values: [u64; 4],
    bytes: [u8; REPLY_BYTES],
    preimage_len: usize,
}

impl Packet {
    pub(super) fn new(operation: Operation) -> Self {
        let mut packet = Self {
            operation,
            bytes: [0; SOURCE_BYTES],
        };
        packet.word(/*offset*/ 0, /*value*/ 1);
        packet.word(/*offset*/ 8, operation as u64);
        packet
    }

    pub(super) fn word(&mut self, offset: usize, value: u64) {
        self.bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }

    pub(super) fn signed(&mut self, offset: usize, value: i64) {
        self.bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
    }

    pub(super) fn digest(&mut self, offset: usize, value: Digest32) {
        self.bytes[offset..offset + 32].copy_from_slice(value.as_array());
    }

    pub(super) fn state(&mut self, state: CartStateV1) {
        self.signed(/*offset*/ 16, state.position_q24);
        self.signed(/*offset*/ 24, state.velocity_q24);
    }

    pub(super) fn profile_identity(&mut self, profile: CartSensorProfileV1) {
        self.word(/*offset*/ 32, profile.generation.get());
        self.digest(/*offset*/ 40, profile.clock);
        self.digest(/*offset*/ 72, profile.synthetic_calibration);
    }

    pub(super) fn profile(&mut self, profile: CartSensorProfileV1) {
        self.profile_identity(profile);
        self.word(/*offset*/ 104, profile.valid_until_tick);
    }

    pub(super) fn sample_identity(&mut self, sample: SyntheticCartObservationV1) {
        self.word(/*offset*/ 136, sample.generation.get());
        self.digest(/*offset*/ 144, sample.clock);
        self.digest(/*offset*/ 176, sample.synthetic_calibration);
    }

    pub(super) fn sample(&mut self, sample: SyntheticCartObservationV1) {
        self.signed(/*offset*/ 112, sample.state.position_q24);
        self.signed(/*offset*/ 120, sample.state.velocity_q24);
        self.word(/*offset*/ 128, sample.tick);
        self.sample_identity(sample);
    }

    pub(super) fn command_payload(&mut self, command: CartCommandV1) {
        self.word(/*offset*/ 280, command.generation.get());
        self.word(/*offset*/ 288, command.observed_tick);
        self.digest(/*offset*/ 296, command.profile_digest);
        self.digest(/*offset*/ 328, command.observation_digest);
        self.word(/*offset*/ 360, u64::from(command.mode.digest_tag()));
        self.signed(/*offset*/ 368, command.acceleration_q24);
        self.word(/*offset*/ 376, u64::from(command.saturated));
    }

    pub(super) fn id(
        &mut self,
        length_offset: usize,
        data_offset: usize,
        value: &StableId,
    ) -> Result<(), CartError> {
        let raw = value.as_str().as_bytes();
        if raw.len() > 128 {
            return Err(CartError::NativeBoundary);
        }
        self.word(length_offset, raw.len() as u64);
        self.bytes[data_offset..data_offset + raw.len()].copy_from_slice(raw);
        Ok(())
    }

    pub(super) fn invoke(self) -> Result<Reply, CartError> {
        let mut bytes = [0_u8; REPLY_BYTES];
        let mut workspace = [0_u8; REPLY_BYTES];
        let used = codex_utils_hia_native::control_cart(&self.bytes, &mut bytes, &mut workspace)
            .map_err(|_| CartError::NativeBoundary)?;
        self.decode_reply(used, bytes, &workspace)
    }

    fn decode_reply(
        &self,
        used: u32,
        bytes: [u8; REPLY_BYTES],
        workspace: &[u8],
    ) -> Result<Reply, CartError> {
        let read = |offset: usize| -> u64 {
            u64::from_le_bytes(
                bytes[offset..offset + 8]
                    .try_into()
                    .expect("fixed reply word"),
            )
        };
        let source_word = |offset: usize| -> u64 {
            u64::from_le_bytes(
                self.bytes[offset..offset + 8]
                    .try_into()
                    .expect("fixed source word"),
            )
        };
        if used != REPLY_BYTES as u32
            || workspace.len() != REPLY_BYTES
            || workspace.iter().any(|byte| *byte != 0)
            || read(/*offset*/ 0) != 1
            || read(/*offset*/ 8) != self.operation as u64
            || bytes[256..1184] != self.bytes[..]
            || bytes[1184..].iter().any(|byte| *byte != 0)
        {
            return Err(CartError::NativeBoundary);
        }
        let status = read(/*offset*/ 16);
        let values = [
            read(/*offset*/ 24),
            read(/*offset*/ 32),
            read(/*offset*/ 40),
            read(/*offset*/ 48),
        ];
        let status_allowed = match self.operation {
            Operation::ValidateState => matches!(status, 0..=2),
            Operation::NewPlant => matches!(status, 0..=3),
            Operation::Command => matches!(status, 0..=6),
            Operation::Advance => matches!(status, 0..=2 | 7 | 8),
            Operation::ReadSensor => matches!(status, 0 | 4 | 5),
            Operation::NewIo => matches!(status, 0 | 9),
            Operation::DispatchIo => matches!(status, 0 | 10 | 11),
            Operation::ProfileDigest
            | Operation::ObservationDigest
            | Operation::CommandDigest
            | Operation::Emergency => status == 0,
        };
        let preimage_len = match self.operation {
            Operation::ProfileDigest => 119,
            Operation::ObservationDigest => 132,
            Operation::CommandDigest => 122,
            Operation::ValidateState
            | Operation::NewPlant
            | Operation::Command
            | Operation::Advance
            | Operation::ReadSensor
            | Operation::NewIo
            | Operation::DispatchIo
            | Operation::Emergency => 0,
        };
        let values_allowed = if status != 0 {
            values == [0; 4]
        } else {
            match self.operation {
                Operation::Command | Operation::Emergency => {
                    let acceleration = i64::from_le_bytes(values[0].to_le_bytes());
                    acceleration.unsigned_abs() <= (2 * CART_Q24_SCALE) as u64
                        && values[1] <= 1
                        && values[2] <= 1
                        && values[3] <= 1
                        && values[1] == values[3]
                        && match self.operation {
                            Operation::Emergency => values[3] == 1,
                            Operation::Command => {
                                values[3]
                                    == u64::from(
                                        source_word(/*offset*/ 240) == 1
                                            || source_word(/*offset*/ 256) == 1,
                                    )
                            }
                            _ => false,
                        }
                }
                Operation::Advance => {
                    let position = i64::from_le_bytes(values[0].to_le_bytes());
                    let velocity = i64::from_le_bytes(values[1].to_le_bytes());
                    let stopped =
                        source_word(/*offset*/ 272) == 1 || source_word(/*offset*/ 360) == 1;
                    position.unsigned_abs() <= CART_Q24_SCALE as u64
                        && velocity.unsigned_abs() <= CART_Q24_SCALE as u64
                        && {
                            let position = i128::from(position).abs();
                            let velocity = i128::from(velocity).abs();
                            let scale = i128::from(CART_Q24_SCALE);
                            100 * position * scale + 25 * velocity * velocity + velocity * scale
                                <= 100 * scale * scale
                        }
                        && Some(values[2])
                            == source_word(/*offset*/ 264).checked_add(/*rhs*/ 1)
                        && values[3] == u64::from(stopped)
                }
                Operation::ValidateState
                | Operation::NewPlant
                | Operation::ReadSensor
                | Operation::NewIo
                | Operation::DispatchIo
                | Operation::ProfileDigest
                | Operation::ObservationDigest
                | Operation::CommandDigest => values == [0; 4],
            }
        };
        let preimage = &bytes[64..64 + preimage_len];
        let be_word_matches = |source_offset: usize, preimage_offset: usize| -> bool {
            source_word(source_offset)
                == u64::from_be_bytes(
                    preimage[preimage_offset..preimage_offset + 8]
                        .try_into()
                        .expect("fixed preimage word"),
                )
        };
        let preimage_matches = match self.operation {
            Operation::ProfileDigest => {
                preimage.starts_with(b"hepta.synthetic-cart.sensor-profile.v1\0")
                    && be_word_matches(/*source_offset*/ 32, /*preimage_offset*/ 39)
                    && preimage[47..79] == self.bytes[40..72]
                    && preimage[79..111] == self.bytes[72..104]
                    && be_word_matches(/*source_offset*/ 104, /*preimage_offset*/ 111)
            }
            Operation::ObservationDigest => {
                preimage.starts_with(b"hepta.synthetic-cart.observation.v1\0")
                    && be_word_matches(/*source_offset*/ 112, /*preimage_offset*/ 36)
                    && be_word_matches(/*source_offset*/ 120, /*preimage_offset*/ 44)
                    && be_word_matches(/*source_offset*/ 128, /*preimage_offset*/ 52)
                    && be_word_matches(/*source_offset*/ 136, /*preimage_offset*/ 60)
                    && preimage[68..100] == self.bytes[144..176]
                    && preimage[100..132] == self.bytes[176..208]
            }
            Operation::CommandDigest => {
                preimage.starts_with(b"hepta.synthetic-cart.command.v1\0")
                    && be_word_matches(/*source_offset*/ 280, /*preimage_offset*/ 32)
                    && be_word_matches(/*source_offset*/ 288, /*preimage_offset*/ 40)
                    && preimage[48..80] == self.bytes[296..328]
                    && preimage[80..112] == self.bytes[328..360]
                    && u64::from(preimage[112]) == source_word(/*offset*/ 360)
                    && be_word_matches(/*source_offset*/ 368, /*preimage_offset*/ 113)
                    && u64::from(preimage[121]) == source_word(/*offset*/ 376)
            }
            Operation::ValidateState
            | Operation::NewPlant
            | Operation::Command
            | Operation::Advance
            | Operation::ReadSensor
            | Operation::NewIo
            | Operation::DispatchIo
            | Operation::Emergency => true,
        };
        if !status_allowed
            || !values_allowed
            || !preimage_matches
            || read(/*offset*/ 56) != preimage_len as u64
            || bytes[64 + preimage_len..256].iter().any(|byte| *byte != 0)
        {
            return Err(CartError::NativeBoundary);
        }
        Ok(Reply {
            status,
            values,
            bytes,
            preimage_len,
        })
    }
}

impl Reply {
    pub(super) fn cart_result(&self) -> Result<(), CartError> {
        match self.status {
            0 => Ok(()),
            1 => Err(CartError::OutsideEnvelope),
            2 => Err(CartError::StoppingMargin),
            3 => Err(CartError::IdentityMismatch),
            4 => Err(CartError::ExpiredCalibration),
            5 => Err(CartError::StaleOrFutureSample),
            6 => Err(CartError::ClockRegression),
            7 => Err(CartError::InvalidCommand),
            8 => Err(CartError::TickOverflow),
            _ => Err(CartError::NativeBoundary),
        }
    }

    pub(super) fn digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.bytes[64..64 + self.preimage_len])
    }

    pub(super) fn mode(&self) -> CartControlMode {
        if self.values[1] == 0 {
            CartControlMode::TrackOrigin
        } else {
            CartControlMode::EmergencyBrake
        }
    }
}

#[cfg(test)]
#[path = "cart_native_transport_tests.rs"]
mod tests;
