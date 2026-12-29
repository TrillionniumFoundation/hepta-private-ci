//! Bounded, live two-action capture for a separate image research profile.
//! A callback is an already-authorized effect port, not a physical-law proof.
//! The public entry observes its own monotone clock; detached reports cannot
//! create an admitted source. MP1's four-output owner is not altered.

use std::error::Error;
use std::fmt;
use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::CohortErrorV2;
use crate::CohortObservationProfileV2;
use crate::CohortOriginInputV2;
use crate::InformationContextV1;
use crate::InformationCostErrorV1;
use crate::episode_work::EpisodeCounter;
use crate::episode_work::EpisodeWorkFailureV1;

#[path = "controlled_action_capture_owner.rs"]
mod owner;
pub use owner::ControlledActionCaptureOwnerV1;

pub const CONTROLLED_CAPTURE_MAX_OUTPUT_BYTES_V1: usize = 65_536;
const SETUP_WORK: u64 = 65_536;
const CALL_WORK: u64 = 4_096;
const CLOCK_WORK: u64 = 6 * 64;
const Q: i64 = 1_i64 << 32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ControlledImageActionV1 {
    StopEmit,
    RefineFullEmit,
}
impl ControlledImageActionV1 {
    fn id(self) -> &'static str {
        match self {
            Self::StopEmit => "controlled-image.stop-emit.v1",
            Self::RefineFullEmit => "controlled-image.refine-full-emit.v1",
        }
    }
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ControlledImageContextV1 {
    Low,
    High,
}
impl ControlledImageContextV1 {
    fn id(self) -> &'static str {
        match self {
            Self::Low => "controlled-image.low",
            Self::High => "controlled-image.high",
        }
    }
}

/// Local monotone ticks are floor(elapsed_ns / frozen_quantum_ns).
/// Raw nanoseconds remain in the capture. This is NOT an assertion that the
/// discrete Riccati value equals a continuous wall-clock value.
#[derive(Debug)]
pub struct ControlledCaptureClockV1 {
    origin: Instant,
    quantum_ns: u64,
}
impl ControlledCaptureClockV1 {
    pub fn new(quantum_ns: u64) -> Result<Self, ControlledCaptureErrorV1> {
        if quantum_ns == 0 {
            return Err(ControlledCaptureErrorV1::Clock);
        }
        Ok(Self {
            origin: Instant::now(),
            quantum_ns,
        })
    }
    pub fn quantum_ns(&self) -> u64 {
        self.quantum_ns
    }
    pub fn units_digest(&self, accounting: Digest32) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.ndu.controlled-capture.monotonic-floor-ticks.v1\0",
            &self.quantum_ns.to_be_bytes(),
            accounting.as_array(),
        ])
    }
    fn elapsed_ns(&self) -> Result<u64, ControlledCaptureErrorV1> {
        u64::try_from(self.origin.elapsed().as_nanos()).map_err(|_| ControlledCaptureErrorV1::Clock)
    }
    fn tick(&self, ns: u64) -> Result<u8, ControlledCaptureErrorV1> {
        u8::try_from(ns / self.quantum_ns).map_err(|_| ControlledCaptureErrorV1::Clock)
    }
}

pub fn controlled_capture_disclosure_digest_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.ndu.controlled-capture.done-only-at-output-ack.v1\0")
}

pub fn controlled_capture_numeric_profile_digest_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.ndu.controlled-capture.post-payment-P0-floor-ticks.v1\0")
}

/// Frozen caller declarations; hashes bind identity, not authority or sampling.
/// Stop's input digest is the already-produced draft's exact output bytes.
/// Refine's input digest is the full input artifact. Fees are prepaid once.
/// The Cohort begins only after that payment, with its total cost already in C0.
#[derive(Clone, Debug)]
pub struct ControlledCaptureContractV1 {
    pub origin: CohortOriginInputV2,
    pub information: InformationContextV1,
    pub accounting_manifest: Digest32,
    pub public_context: ControlledImageContextV1,
    pub sample_id: StableId,
    pub action: ControlledImageActionV1,
    pub input_digest: Digest32,
    pub fee_upper: FixedQ32,
    pub deadline: u8,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ControlledCapturePaymentV1 {
    pub receipt_digest: Digest32,
    pub paid_fee: FixedQ32,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ControlledCaptureProducedV1 {
    pub input_digest: Digest32,
    pub model_revision: Digest32,
    pub private_next_state: StableId,
    /// Audit join value only; it is not automatically added to terminal reward.
    pub outcome: FixedQ32,
    pub disclosure: CohortObservationProfileV2,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ControlledCaptureAckV1 {
    pub receipt_digest: Digest32,
    pub output_digest: Digest32,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ControlledCapturePortErrorV1 {
    Failed,
    Unknown,
}

/// Implementations own their external authorization and must retain actual
/// receipts. They must precharge delegated work through the supplied meter.
/// The entry tariff covers this bridge only, not arbitrary model CPU or fees.
/// Production hosts must honor the fixed no-intermediate-disclosure contract.
pub trait ControlledCapturePortV1 {
    fn prepay(
        &mut self,
        contract: &ControlledCaptureContractV1,
        work: &mut ControlledCaptureWorkV1<'_>,
    ) -> Result<ControlledCapturePaymentV1, ControlledCapturePortErrorV1>;
    fn produce(
        &mut self,
        contract: &ControlledCaptureContractV1,
        output: &mut ControlledCaptureOutputV1<'_>,
    ) -> Result<ControlledCaptureProducedV1, ControlledCapturePortErrorV1>;
    fn acknowledge(
        &mut self,
        contract: &ControlledCaptureContractV1,
        output: &[u8],
        work: &mut ControlledCaptureWorkV1<'_>,
    ) -> Result<ControlledCaptureAckV1, ControlledCapturePortErrorV1>;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ControlledCaptureErrorV1 {
    Work(EpisodeWorkFailureV1),
    Journal(InformationCostErrorV1),
    Cohort(CohortErrorV2),
    Port(ControlledCapturePortErrorV1),
    Binding,
    Clock,
    Phase,
    Shape,
    Payment,
    OutputBinding,
    AckBinding,
    Unwound,
}
impl fmt::Display for ControlledCaptureErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for ControlledCaptureErrorV1 {}

/// Host audit observations only; no setter or constructor can seed admission.
/// Under this profile, raw nanoseconds/private join fields are not actor inputs.
/// A host exposing them needs a different full-public-history model.
#[derive(Debug, Default)]
pub struct ControlledCaptureProgressV1 {
    charged: u64,
    first_error: Option<ControlledCaptureErrorV1>,
    cleanup_error: Option<InformationCostErrorV1>,
    clock_error: Option<ControlledCaptureErrorV1>,
    clock_prepaid: bool,
    request_ns: Option<u64>,
    prepay_start_ns: Option<u64>,
    prepay_end_ns: Option<u64>,
    start_ns: Option<u64>,
    end_ns: Option<u64>,
    start_tick: Option<u8>,
    end_tick: Option<u8>,
    reservation: Option<Digest32>,
    payment: Option<ControlledCapturePaymentV1>,
    produced: Option<ControlledCaptureProducedV1>,
    acknowledgement: Option<ControlledCaptureAckV1>,
    payment_error: Option<ControlledCapturePortErrorV1>,
    produce_error: Option<ControlledCapturePortErrorV1>,
    ack_error: Option<ControlledCapturePortErrorV1>,
    observation_error: Option<InformationCostErrorV1>,
    output_digest: Option<Digest32>,
    output: Vec<u8>,
    source_digest: Option<Digest32>,
    used: bool,
    in_flight: bool,
    unwound: bool,
}
impl ControlledCaptureProgressV1 {
    pub fn charged_work_units(&self) -> u64 {
        self.charged
    }
    pub fn first_error(&self) -> Option<ControlledCaptureErrorV1> {
        self.first_error
    }
    pub fn cleanup_error(&self) -> Option<InformationCostErrorV1> {
        self.cleanup_error
    }
    pub fn clock_error(&self) -> Option<ControlledCaptureErrorV1> {
        self.clock_error
    }
    pub fn request_nanoseconds(&self) -> Option<u64> {
        self.request_ns
    }
    pub fn prepay_nanoseconds(&self) -> (Option<u64>, Option<u64>) {
        (self.prepay_start_ns, self.prepay_end_ns)
    }
    /// Committed post-payment service interval, not the complete decision trace.
    pub fn raw_nanoseconds(&self) -> (Option<u64>, Option<u64>) {
        (self.start_ns, self.end_ns)
    }
    pub fn ticks(&self) -> (Option<u8>, Option<u8>) {
        (self.start_tick, self.end_tick)
    }
    pub fn reservation(&self) -> Option<Digest32> {
        self.reservation
    }
    pub fn payment(&self) -> Option<ControlledCapturePaymentV1> {
        self.payment
    }
    pub fn produced(&self) -> Option<&ControlledCaptureProducedV1> {
        self.produced.as_ref()
    }
    pub fn acknowledgement(&self) -> Option<ControlledCaptureAckV1> {
        self.acknowledgement
    }
    pub fn port_errors(&self) -> [Option<ControlledCapturePortErrorV1>; 3] {
        [self.payment_error, self.produce_error, self.ack_error]
    }
    pub fn observation_error(&self) -> Option<InformationCostErrorV1> {
        self.observation_error
    }
    pub fn output_digest(&self) -> Option<Digest32> {
        self.output_digest
    }
    pub fn in_flight(&self) -> bool {
        self.in_flight
    }
    pub fn unwound(&self) -> bool {
        self.unwound
    }
    pub fn output_prefix(&self) -> &[u8] {
        &self.output
    }
    pub fn source_digest(&self) -> Option<Digest32> {
        self.source_digest
    }
}

/// Exclusive non-resettable access to this capture's existing private counter.
pub struct ControlledCaptureWorkV1<'a> {
    counter: &'a mut EpisodeCounter,
    charged: &'a mut u64,
    first_error: &'a mut Option<ControlledCaptureErrorV1>,
}
impl ControlledCaptureWorkV1<'_> {
    pub fn charge(&mut self, units: u64) -> Result<(), ControlledCaptureErrorV1> {
        if let Some(error) = *self.first_error {
            return Err(error);
        }
        if let Err(error) = self.counter.charge(units) {
            let error = ControlledCaptureErrorV1::Work(error);
            self.first_error.get_or_insert(error);
            return Err(error);
        }
        *self.charged = self.counter.spent();
        Ok(())
    }
    pub fn checkpoint(&mut self) -> Result<(), ControlledCaptureErrorV1> {
        self.charge(/*units*/ 0)
    }
}

/// Bounded output writer; a failed or panicking port leaves its written prefix.
/// Constructing input chunks before append is the port's separately charged work.
pub struct ControlledCaptureOutputV1<'a> {
    work: ControlledCaptureWorkV1<'a>,
    output: &'a mut Vec<u8>,
}
impl ControlledCaptureOutputV1<'_> {
    pub fn charge(&mut self, units: u64) -> Result<(), ControlledCaptureErrorV1> {
        self.work.charge(units)
    }
    pub fn append(&mut self, bytes: &[u8]) -> Result<(), ControlledCaptureErrorV1> {
        self.work.checkpoint()?;
        if self
            .output
            .len()
            .checked_add(bytes.len())
            .is_none_or(|n| n > CONTROLLED_CAPTURE_MAX_OUTPUT_BYTES_V1)
        {
            let error = ControlledCaptureErrorV1::Shape;
            self.work.first_error.get_or_insert(error);
            self.work
                .counter
                .reject(EpisodeWorkFailureV1::Consumer("capture output bound"));
            return Err(error);
        }
        self.work.charge(8 + bytes.len() as u64)?;
        self.output.extend_from_slice(bytes);
        Ok(())
    }
}

#[cfg(test)]
#[path = "controlled_action_capture_failure_tests.rs"]
mod failure_tests;
#[cfg(test)]
#[path = "controlled_action_capture_tests.rs"]
mod tests;
