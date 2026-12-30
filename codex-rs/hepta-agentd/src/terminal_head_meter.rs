//! CPU-only conservative charging from Linux process address-space high water.
//!
//! VmPeak is an absolute process virtual-memory peak, not a per-call allocation
//! measurement. It includes previous work, other threads, stacks and reserved
//! mappings. VmHWM is retained separately and is never used as an allocation
//! upper bound. This profile does not cover GPU or other external allocations.

use std::io::Read;
use std::time::Instant;

use super::TerminalHeadUpdateErrorV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TerminalHeadMemoryProfileV1 {
    LinuxAbsoluteProcessVirtualPeakV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TerminalHeadMemoryObservationV1 {
    pub process_id: u32,
    pub vm_peak_kib: u64,
    pub vm_hwm_kib: u64,
    pub charged_upper_bound_bytes: u64,
}

pub(super) fn observe_memory() -> Result<TerminalHeadMemoryObservationV1, TerminalHeadUpdateErrorV1>
{
    if !cfg!(target_os = "linux") {
        return Err(TerminalHeadUpdateErrorV1::Memory(
            "Linux memory profile unavailable",
        ));
    }
    let file = std::fs::File::open("/proc/self/status")
        .map_err(|_| TerminalHeadUpdateErrorV1::Memory("process status unavailable"))?;
    let mut text = String::new();
    file.take(65_537)
        .read_to_string(&mut text)
        .map_err(|_| TerminalHeadUpdateErrorV1::Memory("process status read failed"))?;
    if text.len() > 65_536 {
        return Err(TerminalHeadUpdateErrorV1::Memory("process status capacity"));
    }
    parse_memory(&text, std::process::id())
}

fn parse_memory(
    text: &str,
    process_id: u32,
) -> Result<TerminalHeadMemoryObservationV1, TerminalHeadUpdateErrorV1> {
    let mut fields = [None, None];
    for line in text.lines() {
        let index = if line.starts_with("VmPeak:") {
            0
        } else if line.starts_with("VmHWM:") {
            1
        } else {
            continue;
        };
        let mut parts = line.split_whitespace();
        let _name = parts.next();
        let value = parts
            .next()
            .and_then(|value| value.parse::<u64>().ok())
            .filter(|value| *value > 0)
            .ok_or(TerminalHeadUpdateErrorV1::Memory(
                "invalid process memory value",
            ))?;
        if parts.next() != Some("kB")
            || parts.next().is_some()
            || fields[index].replace(value).is_some()
        {
            return Err(TerminalHeadUpdateErrorV1::Memory(
                "invalid process memory units",
            ));
        }
    }
    let vm_peak_kib = fields[0].ok_or(TerminalHeadUpdateErrorV1::Memory("VmPeak missing"))?;
    let vm_hwm_kib = fields[1].ok_or(TerminalHeadUpdateErrorV1::Memory("VmHWM missing"))?;
    let charged_upper_bound_bytes = vm_peak_kib
        .checked_mul(1024)
        .ok_or(TerminalHeadUpdateErrorV1::Memory("process memory overflow"))?;
    if vm_hwm_kib > vm_peak_kib {
        return Err(TerminalHeadUpdateErrorV1::Memory(
            "inconsistent memory peaks",
        ));
    }
    Ok(TerminalHeadMemoryObservationV1 {
        process_id,
        vm_peak_kib,
        vm_hwm_kib,
        charged_upper_bound_bytes,
    })
}

pub(super) fn elapsed_micros(started: Instant) -> Result<u64, TerminalHeadUpdateErrorV1> {
    u64::try_from(started.elapsed().as_nanos().div_ceil(1_000))
        .map_err(|_| TerminalHeadUpdateErrorV1::Budget("elapsed time overflow"))
}

#[cfg(test)]
#[path = "terminal_head_meter_tests.rs"]
mod tests;
