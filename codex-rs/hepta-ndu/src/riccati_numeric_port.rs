//! Exact-checked HIA co-evaluation at the counted numeric seam.
//! Original Rust arithmetic remains a reference on every admitted row.
//! A callback is not evidence that a native target was actually invoked.

use std::error::Error;
use std::fmt;

use codex_hepta_bellman_operator::JointWorldModelV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::FixedQ32;

use crate::CountedRiccatiReceiptV1;
use crate::JointCountedErrorV1;
use crate::JointCountedReceiptV1;
use crate::JointCountedRequestV1;
use crate::episode_work_meter::LocalWorkMeter;
use crate::episode_work_meter::WorkMeter;
use crate::episode_work_meter::WorkMeterError;
use crate::riccati_common_clock::evaluate_joint_counted_riccati_metered_v1;

#[path = "riccati_hia_wire.rs"]
mod wire;

pub use wire::NumericOutput as HiaRiccatiOutputV1;
pub use wire::NumericRequest as HiaRiccatiInputV1;
pub use wire::ObservedCall as HiaRiccatiObservationV1;
pub use wire::RetainedAttempt as HiaRiccatiReturnedV1;
pub use wire::RetainedFrame as HiaRiccatiFrameV1;
pub use wire::WireError as HiaRiccatiWireErrorV1;

pub const HIA_RICCATI_OUTWARD_BYTES_V1: usize = wire::OUTWARD_BYTES;
pub const HIA_RICCATI_MAX_ATTEMPTS_V1: u32 = 4096;
/// Bounded packing/retention/comparison charge. Not native CPU instructions,
/// physical elapsed time, or a change to any modeled utility fee.
pub const HIA_RICCATI_BRIDGE_WORK_V1: u64 = 4096;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RiccatiNumericPortErrorV1 {
    Cap,
    Allocation,
    FailedAttempt,
    InFlightOrUnwound,
    ReferenceAuthority,
    Wire(HiaRiccatiWireErrorV1),
    CallDidNotReturn,
    ReferenceMismatch,
}

impl fmt::Display for RiccatiNumericPortErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for RiccatiNumericPortErrorV1 {}

/// Implementations must retain failed original transport/native prefixes.
/// The caller independently checks returned values against its original receipt.
pub trait CountedRiccatiNumericPortV1 {
    fn preflight(&mut self) -> Result<(), RiccatiNumericPortErrorV1>;

    fn evaluate(
        &mut self,
        reference: &CountedRiccatiReceiptV1,
    ) -> Result<HiaRiccatiOutputV1, RiccatiNumericPortErrorV1>;
}

#[derive(Debug)]
pub struct HiaCountedAttemptV1<E> {
    pub reference: CountedRiccatiReceiptV1,
    pub frame: Option<HiaRiccatiFrameV1>,
    pub observation: Option<HiaRiccatiObservationV1<E>>,
    pub failure: Option<RiccatiNumericPortErrorV1>,
}

/// One bounded attempt stream. Any failure closes it to subsequent calls.
/// E must be a bounded provider error; the real host owns raw transport retention.
pub struct HiaCountedNumericPortV1<F, E> {
    callback: F,
    cap: u32,
    first_error: Option<RiccatiNumericPortErrorV1>,
    in_flight: bool,
    callback_attempts: u32,
    callback_returns: u32,
    attempts: Vec<HiaCountedAttemptV1<E>>,
}

impl<F, E> HiaCountedNumericPortV1<F, E>
where
    F: FnMut(&CountedRiccatiReceiptV1, &mut [u8; HIA_RICCATI_OUTWARD_BYTES_V1]) -> Result<u64, E>,
{
    pub fn new(cap: u32, callback: F) -> Result<Self, RiccatiNumericPortErrorV1> {
        if cap == 0 || cap > HIA_RICCATI_MAX_ATTEMPTS_V1 {
            return Err(RiccatiNumericPortErrorV1::Cap);
        }
        let mut attempts = Vec::new();
        attempts
            .try_reserve_exact(cap as usize)
            .map_err(|_| RiccatiNumericPortErrorV1::Allocation)?;
        Ok(Self {
            callback,
            cap,
            first_error: None,
            in_flight: false,
            callback_attempts: 0,
            callback_returns: 0,
            attempts,
        })
    }

    pub fn attempts(&self) -> &[HiaCountedAttemptV1<E>] {
        &self.attempts
    }
    pub fn first_error(&self) -> Option<RiccatiNumericPortErrorV1> {
        self.first_error.or(self
            .in_flight
            .then_some(RiccatiNumericPortErrorV1::InFlightOrUnwound))
    }
    pub fn callback_attempts(&self) -> u32 {
        self.callback_attempts
    }
    pub fn callback_returns(&self) -> u32 {
        self.callback_returns
    }
}

impl<F, E> CountedRiccatiNumericPortV1 for HiaCountedNumericPortV1<F, E>
where
    F: FnMut(&CountedRiccatiReceiptV1, &mut [u8; HIA_RICCATI_OUTWARD_BYTES_V1]) -> Result<u64, E>,
{
    fn preflight(&mut self) -> Result<(), RiccatiNumericPortErrorV1> {
        if self.first_error.is_some() || self.in_flight {
            return Err(RiccatiNumericPortErrorV1::FailedAttempt);
        }
        if self.attempts.len() >= self.cap as usize {
            self.first_error = Some(RiccatiNumericPortErrorV1::Cap);
            return Err(RiccatiNumericPortErrorV1::Cap);
        }
        Ok(())
    }

    fn evaluate(
        &mut self,
        reference: &CountedRiccatiReceiptV1,
    ) -> Result<HiaRiccatiOutputV1, RiccatiNumericPortErrorV1> {
        self.preflight()?;
        // Only a complete, validated success clears this private poison.
        // A caller catching an unwind cannot re-enter this attempt stream.
        self.in_flight = true;
        // Retain the full original receipt before entering the provider.
        let index = self.attempts.len();
        self.attempts.push(HiaCountedAttemptV1 {
            reference: reference.clone(),
            frame: None,
            observation: None,
            failure: Some(RiccatiNumericPortErrorV1::InFlightOrUnwound),
        });
        let result = (|| {
            if reference.authority != AuthorityPosture::DENY_ALL {
                return Err(RiccatiNumericPortErrorV1::ReferenceAuthority);
            }
            let request = HiaRiccatiInputV1::from_counted_mean(
                u128::from(reference.exponent_numerator_q38),
                reference.mean_interval.lower.raw(),
                reference.mean_interval.upper.raw(),
            )
            .map_err(RiccatiNumericPortErrorV1::Wire)?;
            // Store the mutable frame before callback entry so unwind retains it.
            self.attempts[index].frame =
                Some(HiaRiccatiFrameV1::new(request).map_err(RiccatiNumericPortErrorV1::Wire)?);
            let frame = self.attempts[index]
                .frame
                .as_mut()
                .ok_or(RiccatiNumericPortErrorV1::InFlightOrUnwound)?;
            let callback = &mut self.callback;
            self.callback_attempts += 1;
            let observed = wire::invoke_once(frame, |bytes| callback(reference, bytes));
            let result = match &observed {
                HiaRiccatiObservationV1::Returned { validation, .. } => {
                    self.callback_returns += 1;
                    validation.map_err(RiccatiNumericPortErrorV1::Wire)
                }
                HiaRiccatiObservationV1::NotReturned { .. } => {
                    Err(RiccatiNumericPortErrorV1::CallDidNotReturn)
                }
            };
            self.attempts[index].observation = Some(observed);
            let output = result?;
            if !matches_reference(reference, &output) {
                return Err(RiccatiNumericPortErrorV1::ReferenceMismatch);
            }
            Ok(output)
        })();
        if let Err(error) = &result {
            self.attempts[index].failure = Some(*error);
            self.first_error = Some(*error);
        } else {
            self.attempts[index].failure = None;
            self.in_flight = false;
        }
        result
    }
}

fn matches_reference(reference: &CountedRiccatiReceiptV1, output: &HiaRiccatiOutputV1) -> bool {
    output.lower_q32 == reference.value.lower.raw()
        && output.upper_q32 == reference.value.upper.raw()
        && output.exp_lower_q48 == reference.exp_lower_q48
        && output.exp_upper_q48 == reference.exp_upper_q48
        && output.terms == reference.series_terms
        && reference.exp_upper_q48.checked_sub(reference.exp_lower_q48) == Some(output.width_q48)
        && (if reference.exponent_numerator_q38 == 0 {
            (
                output.final_lower_term_q48,
                output.final_upper_term_q48,
                output.tail_q48,
            ) == (1_u64 << 48, 1_u64 << 48, 0)
        } else {
            (
                output.final_lower_term_q48,
                output.final_upper_term_q48,
                output.tail_q48,
            ) == (0, 1, 1)
        })
}

/// Preserves the original predict/count/mean/exp/flow path and its complete fees,
/// then admits the port result before any graph row can use it.
/// This is exact-checked co-evaluation, not a measured speed optimization.
/// Reference/work errors before evaluate do not poison the port. A later outer
/// checkpoint or public-trait mismatch rejects the graph row; it does not erase
/// a completed port attempt or retroactively mark it as a callback failure.
pub fn evaluate_joint_counted_riccati_with_port_v1(
    model: &JointWorldModelV1,
    request: &JointCountedRequestV1,
    control: &WorkControlV1,
    cumulative_work: &mut u64,
    port: &mut dyn CountedRiccatiNumericPortV1,
) -> Result<JointCountedReceiptV1, JointCountedErrorV1> {
    let mut meter = LocalWorkMeter::new(control);
    evaluate_joint_counted_with_port_metered_v1(model, request, &mut meter, cumulative_work, port)
}

/// Shared-account graph callers pass their existing private meter here.
/// No detached report or new LocalWorkMeter is admitted on this path.
pub(crate) fn evaluate_joint_counted_with_port_metered_v1(
    model: &JointWorldModelV1,
    request: &JointCountedRequestV1,
    meter: &mut dyn WorkMeter,
    cumulative_work: &mut u64,
    port: &mut dyn CountedRiccatiNumericPortV1,
) -> Result<JointCountedReceiptV1, JointCountedErrorV1> {
    let initial_work = *cumulative_work;
    port.preflight().map_err(JointCountedErrorV1::NumericPort)?;
    // Reserve bridge retention and I/O work before starting this row's reference.
    meter
        .charge(cumulative_work, HIA_RICCATI_BRIDGE_WORK_V1)
        .map_err(meter_error)?;
    let mut receipt =
        evaluate_joint_counted_riccati_metered_v1(model, request, meter, cumulative_work)?;
    let output = port
        .evaluate(&receipt.numeric)
        .map_err(JointCountedErrorV1::NumericPort)?;
    // The public trait cannot change the admitted arithmetic or its value digest.
    if !matches_reference(&receipt.numeric, &output) {
        return Err(JointCountedErrorV1::NumericPort(
            RiccatiNumericPortErrorV1::ReferenceMismatch,
        ));
    }
    meter.checkpoint(*cumulative_work).map_err(meter_error)?;
    receipt.numeric.value.lower = FixedQ32::from_raw(output.lower_q32);
    receipt.numeric.value.upper = FixedQ32::from_raw(output.upper_q32);
    receipt.numeric.exp_lower_q48 = output.exp_lower_q48;
    receipt.numeric.exp_upper_q48 = output.exp_upper_q48;
    receipt.numeric.series_terms = output.terms;
    receipt.charged_work_units = *cumulative_work - initial_work;
    receipt.cumulative_work_units = *cumulative_work;
    Ok(receipt)
}

fn meter_error(error: WorkMeterError) -> JointCountedErrorV1 {
    match error {
        WorkMeterError::Control(error) => JointCountedErrorV1::Work(error),
        WorkMeterError::Arithmetic => JointCountedErrorV1::Arithmetic,
        WorkMeterError::Episode(error) => JointCountedErrorV1::Episode(error),
    }
}

#[cfg(test)]
#[path = "riccati_numeric_port_test_fixture.rs"]
mod test_fixture;

#[cfg(test)]
#[path = "riccati_numeric_port_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "riccati_numeric_port_host_tests.rs"]
mod host_tests;
