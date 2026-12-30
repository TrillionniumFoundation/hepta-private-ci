use super::*;

#[test]
fn process_profile_rejects_missing_units_duplicates_and_overflow() {
    for text in [
        "VmPeak: 10 kB\n",
        "VmPeak: 10 B\nVmHWM: 2 kB\n",
        "VmPeak: 10 kB\nVmPeak: 11 kB\nVmHWM: 2 kB\n",
        "VmPeak: 18446744073709551615 kB\nVmHWM: 2 kB\n",
        "VmPeak: 10 kB\nVmHWM: 11 kB\n",
    ] {
        assert!(parse_memory(text, /*process_id*/ 1).is_err());
    }
}

#[test]
fn absolute_virtual_peak_is_charged_without_subtracting_history_or_using_rss() {
    let value = parse_memory("VmPeak: 12345 kB\nVmHWM: 2345 kB\n", /*process_id*/ 7)
        .expect("memory profile");
    assert_eq!(
        value,
        TerminalHeadMemoryObservationV1 {
            process_id: 7,
            vm_peak_kib: 12345,
            vm_hwm_kib: 2345,
            charged_upper_bound_bytes: 12_641_280
        }
    );
}

#[cfg(target_os = "linux")]
#[test]
fn actual_process_meter_reads_nonzero_kernel_values() {
    let value = observe_memory().expect("Linux process memory");
    assert_eq!(value.process_id, std::process::id());
    assert!(value.vm_peak_kib >= value.vm_hwm_kib);
    assert!(value.vm_hwm_kib > 0);
}
