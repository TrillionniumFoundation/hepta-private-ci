//! Synthetic status bytes exercise parsing and the distinct reported-process budget.
//! They are never accepted as production observations or injected into the actor.

use super::*;

fn sample(peak_kib: u64, resident_kib: u64) -> Result<ProcessMemorySampleV2, ProcessMemoryObservationErrorV2> {
    ProcessMemorySampleV2::parse(
        format!("Name:\tfixture\nPid:\t17\nVmHWM:\t{peak_kib} kB\nVmRSS:\t{resident_kib} kB\n").into_bytes(),
        17,
    )
}

#[test]
fn reported_process_budget_counts_old_peak_and_rejects_missing_or_regressed_observation() {
    let before = sample(8_192, 1_024);
    let unchanged = sample(8_192, 512);
    let limit = SharedTerminalProcessBudgetV2::new(4_096 * 1_024).unwrap();
    assert_eq!(limit.admit(&before, &unchanged), Err(ProcessMemoryRefusalV2::ReportedPeakExceeded));
    let limit = SharedTerminalProcessBudgetV2::new(8_192 * 1_024).unwrap();
    assert_eq!(limit.admit(&before, &unchanged), Ok(()));
    assert_eq!(limit.admit(&before, &sample(8_191, 512)), Err(ProcessMemoryRefusalV2::IdentityOrHighWaterChanged));
    assert_eq!(limit.admit(&before, &Err(ProcessMemoryObservationErrorV2::UnsupportedPlatform)), Err(ProcessMemoryRefusalV2::Unobserved));
    let before = before.unwrap();
    assert_eq!((before.pid(), before.reported_peak_bytes(), before.reported_resident_bytes()), (17, 8_388_608, 1_048_576));
    assert_eq!(before.status_digest(), Digest32::of_bytes(before.raw_status()));
}

#[test]
fn status_parser_refuses_ambiguous_units_identity_overflow_and_missing_fields() {
    let original = "Pid: 17\nVmHWM: 8192 kB\nVmRSS: 1024 kB\n";
    for bad in [
        original.replace("Pid: 17", "Pid: 18"),
        original.replace("VmHWM: 8192 kB", "VmHWM: 8192 bytes"),
        original.replace("VmHWM: 8192 kB", "VmHWM: 18014398509481984 kB"),
        original.replace("VmRSS: 1024 kB\n", ""),
        format!("{original}VmHWM: 8192 kB\n"),
        original.replace("VmRSS: 1024 kB", "VmRSS: 8193 kB"),
    ] {
        assert_eq!(ProcessMemorySampleV2::parse(bad.into_bytes(), 17), Err(ProcessMemoryObservationErrorV2::StatusShape));
    }
    assert_eq!(ProcessMemorySampleV2::parse(vec![b'x'; STATUS_LIMIT + 1], 17), Err(ProcessMemoryObservationErrorV2::StatusShape));
    assert_eq!(SharedTerminalProcessBudgetV2::new(0), Err(ProcessMemoryRefusalV2::InvalidBudget));
}
