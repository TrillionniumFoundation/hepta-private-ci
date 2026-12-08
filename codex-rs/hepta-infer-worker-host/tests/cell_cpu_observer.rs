//! Real Linux executable/RSS/counter integration for the explicit Q24 profile.
//! Only this executable installs GlobalAlloc; the production library stays safe.
#![cfg(target_os = "linux")]

use std::alloc::GlobalAlloc;
use std::alloc::Layout;
use std::alloc::System;
use std::cell::Cell;
use std::rc::Rc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Instant;

use codex_hepta_infer_worker_host::*;
use codex_hepta_neuron::CellReadoutHostObserverV1;
use codex_hepta_neuron::CellReadoutModelPortV1;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronModelPort;
use codex_hepta_types::Digest32;
use serde_json::json;

#[path = "support/cell_cpu_fixture.rs"]
mod fixture;
use fixture::*;

static BYTES: AtomicU64 = AtomicU64::new(0);
static OVERFLOW: AtomicBool = AtomicBool::new(false);
struct InstrumentedSystem;
#[global_allocator]
static ALLOCATOR: InstrumentedSystem = InstrumentedSystem;

fn count_success(size: usize) {
    let Ok(size) = u64::try_from(size) else {
        OVERFLOW.store(true, Ordering::SeqCst);
        return;
    };
    let mut old = BYTES.load(Ordering::SeqCst);
    loop {
        let new = match old.checked_add(size) {
            Some(value) => value,
            None => {
                OVERFLOW.store(true, Ordering::SeqCst);
                u64::MAX
            }
        };
        match BYTES.compare_exchange_weak(old, new, Ordering::SeqCst, Ordering::SeqCst) {
            Ok(_) => return,
            Err(observed) => old = observed,
        }
    }
}

// SAFETY: forward original System pointer/layout contracts unchanged. Hooks
// allocate no storage, acquire no locks and cannot unwind. Count success only.
unsafe impl GlobalAlloc for InstrumentedSystem {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        // SAFETY: original valid layout is forwarded unchanged.
        let result = unsafe { System.alloc(layout) };
        if !result.is_null() {
            count_success(layout.size());
        }
        result
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        // SAFETY: original valid layout is forwarded unchanged.
        let result = unsafe { System.alloc_zeroed(layout) };
        if !result.is_null() {
            count_success(layout.size());
        }
        result
    }
    unsafe fn realloc(&self, pointer: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        // SAFETY: pointer/layout originate from System, new_size from its caller.
        let result = unsafe { System.realloc(pointer, layout, new_size) };
        if !result.is_null() {
            count_success(new_size);
        }
        result
    }
    unsafe fn dealloc(&self, pointer: *mut u8, layout: Layout) {
        // SAFETY: allocation above belongs to System with the original layout.
        unsafe { System.dealloc(pointer, layout) }
    }
}

#[derive(Clone, Copy, Debug)]
enum Fault {
    None,
    Unavailable,
    Epoch,
    Decrease,
    Overflow,
    ResetBeforeSecondWindow,
}
#[derive(Default)]
struct Trace {
    count: Cell<usize>,
    raw: Cell<[Option<CpuAllocationSnapshotV1>; 4]>,
}
struct Counter {
    epoch: Digest32,
    fault: Fault,
    trace: Rc<Trace>,
}

impl CpuAllocationCounterV1 for Counter {
    fn snapshot(&self) -> Result<CpuAllocationSnapshotV1, CpuReadoutObservationErrorV1> {
        let bytes = BYTES.load(Ordering::SeqCst);
        let mut value = CpuAllocationSnapshotV1 {
            process_id: std::process::id(),
            counter_epoch: self.epoch,
            successful_requested_bytes: bytes,
            overflowed: OVERFLOW.load(Ordering::SeqCst) || bytes == u64::MAX,
        };
        let index = self.trace.count.get();
        let mut raw = self.trace.raw.get();
        let Some(slot) = raw.get_mut(index) else {
            return Err(CpuReadoutObservationErrorV1::CounterUnavailable);
        };
        *slot = Some(value);
        self.trace.raw.set(raw);
        self.trace.count.set(index + 1);
        if index == 2 && matches!(self.fault, Fault::ResetBeforeSecondWindow) {
            value.successful_requested_bytes = 0;
        }
        if index % 2 == 1 {
            // Fault injection changes only the delivered observation after the
            // real kernel window. The original allocator snapshot is retained.
            match self.fault {
                Fault::None | Fault::ResetBeforeSecondWindow => {}
                Fault::Unavailable => return Err(CpuReadoutObservationErrorV1::CounterUnavailable),
                Fault::Epoch => value.counter_epoch = Digest32::ZERO,
                Fault::Decrease => value.successful_requested_bytes = 0,
                Fault::Overflow => value.overflowed = true,
            }
        }
        Ok(value)
    }
}

fn observer(
    host: &LinuxCpuReadoutHostV1,
    definition: &codex_hepta_neuron::CellDefinitionV1,
    fault: Fault,
) -> (
    LinuxCpuReadoutObserverV1<Counter>,
    CpuReadoutReadbackV1,
    Rc<Trace>,
) {
    let trace = Rc::new(Trace::default());
    let (observer, readback) = LinuxCpuReadoutObserverV1::new(
        host.clone(),
        definition,
        Counter {
            epoch: host.process_identity_digest(),
            fault,
            trace: Rc::clone(&trace),
        },
    )
    .expect("bound real host profile");
    (observer, readback, trace)
}

fn emit(
    case: &str,
    measurement: &CpuReadoutMeasurementV1,
    trace: &Trace,
    port_micros: Option<u128>,
) {
    let rss = |value: &CpuRssSampleV1| {
        json!({
            "bytes": value.bytes, "raw_rss_field": value.original_rss_field,
            "body_sha256": value.proc_body_digest.to_string(), "read_micros": value.read_duration_micros,
        })
    };
    let counter = |value: CpuAllocationSnapshotV1| {
        json!({
            "pid": value.process_id, "epoch": value.counter_epoch.to_string(),
            "bytes": value.successful_requested_bytes, "overflow": value.overflowed,
        })
    };
    println!(
        "CPU_OBSERVATION {}",
        json!({
            "case": case, "profile": LinuxCpuReadoutHostV1::measurement_profile_digest().to_string(),
            "executable_sha256": measurement.host.executable_digest().to_string(),
            "executable_bytes": measurement.host.executable_bytes(),
            "runtime": measurement.host.runtime_digest().to_string(),
            "device": measurement.host.device_digest().to_string(),
            "process": measurement.host.process_identity_digest().to_string(),
            "definition": measurement.definition_digest.to_string(), "request": measurement.request_digest.to_string(),
            "rss_before": measurement.rss_before.as_ref().ok().map(rss),
            "rss_after": measurement.rss_after.as_ref().and_then(|v| v.as_ref().ok()).map(rss),
            "counter_before": measurement.counter_before.ok().map(counter),
            "counter_after": measurement.counter_after.and_then(Result::ok).map(counter),
            "counter_after_error": measurement.counter_after.and_then(Result::err).map(|e| format!("{e:?}")),
            "raw_allocator_snapshots": trace.raw.get().into_iter().flatten().map(counter).collect::<Vec<_>>(),
            "allocation_window_micros": measurement.allocation_window_micros.and_then(Result::ok),
            "whole_port_call_micros": port_micros,
            "model_call_attempts": usize::from(port_micros.is_some()),
            "outcome": format!("{:?}", measurement.outcome),
            "observed_resident_bytes": measurement.outcome.as_ref().ok().map(|v| v.resident_bytes),
            "observed_allocation_bytes": measurement.outcome.as_ref().ok().map(|v| v.transient_allocation_bytes),
        })
    );
}

#[test]
fn real_cpu_samples_match_two_calls_after_cold_load() {
    let host = LinuxCpuReadoutHostV1::probe().expect("actual Linux executable");
    let (definition, bytes) = fixture(&host, vec![Q / 2, -Q / 2, Q, 0, Q / 4]);
    let (observer, readback, trace) = observer(&host, &definition, Fault::None);
    let mut model = CellReadoutModelPortV1::from_bytes(
        &definition,
        &bytes,
        definition.runtime.head_digest,
        observer,
    )
    .expect("cold load");
    for index in 0..2 {
        let mut request = request(&definition, vec![Q, -Q, Q / 2, 2 * Q, -Q]);
        request.request_id = id(&format!("measured-{index}"));
        let began = Instant::now();
        let output = model.execute(&request).expect("real diagonal execution");
        let port_micros = began.elapsed().as_micros();
        let measurement = readback
            .latest()
            .expect("readback")
            .expect("finished sample");
        assert_eq!(
            (&output.drive_q24, &output.prediction_q24),
            (
                &request.feature_vector_q24,
                &vec![Q / 2, Q / 2, Q / 2, 0, -Q / 4]
            )
        );
        let before = measurement.counter_before.expect("before counter");
        let after = measurement
            .counter_after
            .expect("finished counter")
            .expect("after counter");
        assert_eq!(
            output.transient_allocation_bytes,
            after.successful_requested_bytes - before.successful_requested_bytes
        );
        assert_eq!(
            output.runtime_receipt.resident_bytes,
            measurement.rss_before.as_ref().expect("RSS").bytes.max(
                measurement
                    .rss_after
                    .as_ref()
                    .expect("finished RSS")
                    .as_ref()
                    .expect("RSS")
                    .bytes
            )
        );
        assert_eq!(
            (
                output.runtime_receipt.runtime_digest,
                output.runtime_receipt.device_identity_digest,
                output.queue_age_micros
            ),
            (host.runtime_digest(), host.device_digest(), 0)
        );
        assert!(output.runtime_receipt.resident_bytes > 0);
        println!(
            "CPU_MODEL {}",
            json!({
                "request_id": request.request_id.as_str(),
                "artifact_utf8": std::str::from_utf8(&bytes).expect("canonical JSON"),
                "head_sha256": definition.runtime.head_digest.to_string(),
                "drive_q24": output.drive_q24, "prediction_q24": output.prediction_q24,
                "forward_latency_micros": output.runtime_receipt.latency_micros,
                "whole_port_call_micros": port_micros,
            })
        );
        emit("two_real_calls", &measurement, &trace, Some(port_micros));
    }
    assert_eq!(trace.count.get(), 4);
}

#[test]
fn post_kernel_counter_faults_retain_actual_sampling_and_refuse_receipts() {
    let host = LinuxCpuReadoutHostV1::probe().expect("actual Linux executable");
    let (definition, bytes) = fixture(&host, vec![Q / 2; 5]);
    for (fault, expected) in [
        (
            Fault::Unavailable,
            CpuReadoutObservationErrorV1::CounterUnavailable,
        ),
        (
            Fault::Epoch,
            CpuReadoutObservationErrorV1::CounterIdentityMismatch,
        ),
        (
            Fault::Decrease,
            CpuReadoutObservationErrorV1::CounterDecreased,
        ),
        (
            Fault::Overflow,
            CpuReadoutObservationErrorV1::CounterOverflow,
        ),
    ] {
        let (observer, readback, trace) = observer(&host, &definition, fault);
        let mut model = CellReadoutModelPortV1::from_bytes(
            &definition,
            &bytes,
            definition.runtime.head_digest,
            observer,
        )
        .expect("cold load");
        let request = request(&definition, vec![Q; 5]);
        let began = Instant::now();
        assert!(model.execute(&request).is_err());
        let port_micros = began.elapsed().as_micros();
        let measurement = readback
            .latest()
            .expect("readback")
            .expect("retained sampling");
        assert_eq!(measurement.outcome, Err(expected));
        assert!(measurement.rss_before.is_ok());
        assert!(
            measurement
                .rss_after
                .as_ref()
                .expect("finish ran after real kernel")
                .is_ok()
        );
        assert_eq!(trace.count.get(), 2);
        let snapshots = trace.raw.get();
        assert!(
            snapshots[1]
                .expect("actual after")
                .successful_requested_bytes
                >= snapshots[0]
                    .expect("actual before")
                    .successful_requested_bytes
        );
        emit(
            &format!("injected_{fault:?}"),
            &measurement,
            &trace,
            Some(port_micros),
        );
    }
}

#[test]
fn runtime_device_and_quantization_mismatch_refuse_before_sampling() {
    let host = LinuxCpuReadoutHostV1::probe().expect("actual Linux executable");
    let (definition, _) = fixture(&host, vec![Q; 5]);
    for field in 0..3 {
        let mut changed = definition.clone();
        match field {
            0 => changed.runtime.runtime_digest = digest("wrong runtime"),
            1 => changed.runtime.device_digest = digest("wrong device"),
            2 => changed.runtime.quantization_digest = digest("wrong quantization"),
            _ => unreachable!("three fixture fields"),
        }
        let trace = Rc::new(Trace::default());
        let result = LinuxCpuReadoutObserverV1::new(
            host.clone(),
            &changed,
            Counter {
                epoch: host.process_identity_digest(),
                fault: Fault::None,
                trace: Rc::clone(&trace),
            },
        );
        assert!(matches!(
            result,
            Err(CpuReadoutObservationErrorV1::RuntimeMismatch)
        ));
        assert_eq!(trace.count.get(), 0);
    }
}

#[test]
fn overlapping_and_wrong_request_windows_cannot_return_success() {
    let host = LinuxCpuReadoutHostV1::probe().expect("actual Linux executable");
    let (definition, _) = fixture(&host, vec![Q; 5]);
    let request = request(&definition, vec![Q; 5]);
    let (mut overlap, readback, trace) = observer(&host, &definition, Fault::None);
    overlap.begin(&request).expect("first begin");
    assert_eq!(overlap.begin(&request), Err(NeuronModelError::Rejected));
    assert!(overlap.finish(&request).is_err());
    let measurement = readback
        .latest()
        .expect("readback")
        .expect("overlap sampling");
    assert_eq!(
        measurement.outcome,
        Err(CpuReadoutObservationErrorV1::OverlappingWindow)
    );
    emit(
        "overlap_no_model",
        &measurement,
        &trace,
        /*port_micros*/ None,
    );
    let (mut changed, readback, trace) = observer(&host, &definition, Fault::None);
    changed.begin(&request).expect("begin");
    let mut other = request.clone();
    other.input_digest = digest("different request");
    assert!(changed.finish(&other).is_err());
    let measurement = readback
        .latest()
        .expect("readback")
        .expect("mismatch sampling");
    assert_eq!(
        measurement.outcome,
        Err(CpuReadoutObservationErrorV1::RequestMismatch)
    );
    emit(
        "wrong_request_no_model",
        &measurement,
        &trace,
        /*port_micros*/ None,
    );
    let (mut reset, readback, trace) = observer(&host, &definition, Fault::ResetBeforeSecondWindow);
    reset.begin(&request).expect("first measurement");
    reset
        .finish(&request)
        .expect("direct observer has no model call");
    emit(
        "direct_first_window_no_model",
        &readback.latest().expect("readback").expect("first window"),
        &trace,
        /*port_micros*/ None,
    );
    assert!(reset.begin(&request).is_err());
    let measurement = readback
        .latest()
        .expect("readback")
        .expect("cross-window reset refusal");
    assert_eq!(
        measurement.outcome,
        Err(CpuReadoutObservationErrorV1::CounterDecreased)
    );
    assert!(measurement.counter_after.is_none());
    assert_eq!(trace.count.get(), 3);
    emit(
        "between_windows_reset_no_model",
        &measurement,
        &trace,
        /*port_micros*/ None,
    );
}

#[test]
fn numerical_range_rejection_still_finishes_real_measurement() {
    let host = LinuxCpuReadoutHostV1::probe().expect("actual Linux executable");
    let (definition, bytes) = fixture(&host, vec![8 * Q; 5]);
    let (observer, readback, trace) = observer(&host, &definition, Fault::None);
    let mut model = CellReadoutModelPortV1::from_bytes(
        &definition,
        &bytes,
        definition.runtime.head_digest,
        observer,
    )
    .expect("cold load");
    let began = Instant::now();
    assert_eq!(
        model.execute(&request(&definition, vec![8 * Q; 5])),
        Err(NeuronModelError::Rejected)
    );
    let port_micros = began.elapsed().as_micros();
    let measurement = readback
        .latest()
        .expect("readback")
        .expect("finish after 64Q result");
    assert!(measurement.outcome.is_ok());
    assert_eq!(trace.count.get(), 2);
    emit(
        "64q_numerical_rejection",
        &measurement,
        &trace,
        Some(port_micros),
    );
}
