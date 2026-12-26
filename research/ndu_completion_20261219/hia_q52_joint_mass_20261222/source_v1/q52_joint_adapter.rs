//! Source-only adapter for the unchanged exact_f64_q52_18limb Receipt.
//! The native callback must be the separately bound HIA ABI, never a fallback.
//! This module has not been compiled or run. No unsafe code or floating arithmetic.
#![forbid(unsafe_code)]

use crate::exact_f64_q52_18limb::{Phase, Receipt as ProjectionReceipt};

pub const Q52_TOTAL: u64 = 1u64 << 52;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum NativeFailure { NotReturnedOrUnproved }

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AdmissionError {
    ReceiptReuse, ProjectionNotComplete, MissingOutput, MassInvariant,
    NativeNotReturnedOrUnproved, InvalidNativeStatus, NativeDisagreement,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct AdmissionReceipt {
    pub started: bool,
    pub finished: bool,
    pub original_input_words: Option<[u64; 4]>,
    pub counts_q00_q10_q01_q11: Option<[u64; 4]>,
    pub range_comparisons: u8,
    pub checked_adds: u8,
    pub total_equalities: u8,
    pub reference_accepts: Option<bool>,
    pub callback_attempted: bool,
    pub callback_returned: bool,
    pub native_status: Option<u64>,
    pub accepted: bool,
    pub first_error: Option<AdmissionError>,
}

/// This type means integer joint-error mass only. It has no conversion to
/// portfolio weights, preference parameters, or a calibrated risk certificate.
/// The caller must separately establish that the source coordinates mean
/// q00,q10,q01,q11. Numeric validation cannot establish these semantic labels.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct JointErrorQ52 {
    counts: [u64; 4],
}

impl JointErrorQ52 {
    pub fn counts(&self) -> [u64; 4] { self.counts }
    pub fn left_error_mass(&self) -> u64 { self.counts[1] + self.counts[3] }
    pub fn right_error_mass(&self) -> u64 { self.counts[2] + self.counts[3] }
    pub fn both_error_mass(&self) -> u64 { self.counts[3] }
}

/// Independent reference: early range rejection, then checked additions.
/// This intentionally differs from the HIA sanitized straight-line graph.
/// At most four range comparisons, three checked additions and one equality.
fn reference(counts: [u64; 4], receipt: &mut AdmissionReceipt) -> bool {
    for count in counts {
        receipt.range_comparisons += 1;
        if count > Q52_TOTAL { return false; }
    }
    let mut sum = counts[0];
    for count in &counts[1..] {
        receipt.checked_adds += 1;
        match sum.checked_add(*count) {
            Some(next) => sum = next,
            None => return false,
        }
    }
    receipt.total_equalities += 1;
    sum == Q52_TOTAL
}

fn fail(receipt: &mut AdmissionReceipt, error: AdmissionError)
    -> Result<JointErrorQ52, AdmissionError>
{
    if receipt.first_error.is_none() { receipt.first_error = Some(error); }
    receipt.finished = true;
    receipt.accepted = false;
    Err(error)
}

/// Append one admission to a fresh caller-owned receipt. The original projection
/// receipt is only borrowed. No projection, decode, fit or model is rerun.
///
/// Incomplete/failed projections and malformed completed counts make zero native
/// attempts. A fresh successful projection makes exactly one callback attempt.
/// On a callback panic the caller-owned receipt keeps attempted=true and
/// finished=false; an outer owner must preserve that prefix and fail closed.
/// An Err callback gives no evidence whether native code ran or terminated.
/// Transport, ELF identity, SysV ABI and durable publication are outer obligations.
pub fn admit_projection_q00_q10_q01_q11<F>(
    projection: &ProjectionReceipt,
    receipt: &mut AdmissionReceipt,
    native: F,
) -> Result<JointErrorQ52, AdmissionError>
where F: FnOnce([u64; 4]) -> Result<u64, NativeFailure>
{
    if *receipt != AdmissionReceipt::default() {
        return Err(AdmissionError::ReceiptReuse);
    }
    receipt.started = true;
    receipt.original_input_words = Some(projection.input_words);
    if !projection.complete || projection.first_error.is_some()
        || projection.phase != Phase::Complete
    {
        return fail(receipt, AdmissionError::ProjectionNotComplete);
    }
    let counts = match projection.output {
        Some(output) => output.counts,
        None => return fail(receipt, AdmissionError::MissingOutput),
    };
    receipt.counts_q00_q10_q01_q11 = Some(counts);
    let expected = reference(counts, receipt);
    receipt.reference_accepts = Some(expected);
    if !expected { return fail(receipt, AdmissionError::MassInvariant); }

    receipt.callback_attempted = true;
    let outcome = native(counts);
    receipt.callback_returned = true;
    let status = match outcome {
        Ok(value) => value,
        Err(_) => return fail(receipt, AdmissionError::NativeNotReturnedOrUnproved),
    };
    receipt.native_status = Some(status);
    if status > 1 { return fail(receipt, AdmissionError::InvalidNativeStatus); }
    if status != 1 { return fail(receipt, AdmissionError::NativeDisagreement); }
    receipt.accepted = true;
    receipt.finished = true;
    Ok(JointErrorQ52 { counts })
}
