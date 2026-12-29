//! Test-only realtime interposition. Monotonic clocks retain the real syscall.
use serde::Deserialize;
use serde::Serialize;
use std::collections::VecDeque;
use std::ffi::c_int;
use std::ffi::c_long;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::Mutex;

#[cfg(not(all(target_os = "linux", target_arch = "x86_64", target_env = "gnu")))]
compile_error!("the clock oracle requires Linux x86-64 GNU");

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
pub struct Instant {
    pub seconds: i64,
    pub nanoseconds: u32,
}

#[derive(Debug, Serialize)]
pub struct Observation {
    pub supplied: Vec<Instant>,
    pub reads: Vec<Instant>,
    pub unused: usize,
    pub exhausted_reads: usize,
}

struct Active {
    supplied: Vec<Instant>,
    remaining: VecDeque<Instant>,
    reads: Vec<Instant>,
    exhausted_reads: usize,
}

static ACTIVE: AtomicBool = AtomicBool::new(false);
static STATE: Mutex<Option<Active>> = Mutex::new(None);

#[repr(C)]
pub struct Timespec {
    seconds: i64,
    nanoseconds: i64,
}

unsafe extern "C" {
    fn syscall(number: c_long, ...) -> c_long;
}

/// Interpose only the realtime clock while one deterministic case is active.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn clock_gettime(clock_id: c_int, output: *mut Timespec) -> c_int {
    if clock_id == 0 && !output.is_null() && ACTIVE.load(Ordering::Acquire) {
        let Ok(mut state) = STATE.lock() else {
            std::process::abort();
        };
        let Some(active) = state.as_mut() else {
            std::process::abort();
        };
        let next = match active.remaining.pop_front() {
            Some(value) => value,
            None => {
                active.exhausted_reads += 1;
                Instant {
                    seconds: 0,
                    nanoseconds: 0,
                }
            }
        };
        active.reads.push(next);
        unsafe {
            output.write(Timespec {
                seconds: next.seconds,
                nanoseconds: i64::from(next.nanoseconds),
            });
        }
        return 0;
    }
    // Linux x86-64 SYS_clock_gettime. Harness deadlines use a real monotonic clock.
    unsafe { syscall(228 as c_long, clock_id, output) as c_int }
}

pub fn begin(values: &[Instant]) {
    assert!(!ACTIVE.load(Ordering::Acquire), "nested oracle clock");
    let mut state = STATE.lock().unwrap();
    assert!(state.is_none(), "uncollected oracle clock");
    *state = Some(Active {
        supplied: values.to_vec(),
        remaining: values.iter().copied().collect(),
        reads: Vec::new(),
        exhausted_reads: 0,
    });
    ACTIVE.store(true, Ordering::Release);
}

pub fn finish() -> Observation {
    assert!(
        ACTIVE.swap(false, Ordering::AcqRel),
        "inactive oracle clock"
    );
    let active = STATE.lock().unwrap().take().unwrap();
    Observation {
        supplied: active.supplied,
        reads: active.reads,
        unused: active.remaining.len(),
        exhausted_reads: active.exhausted_reads,
    }
}

pub fn actual_time_source_probe() {
    let expected = Instant {
        seconds: -12_345_678,
        nanoseconds: 765_432_109,
    };
    begin(&[expected]);
    let observed = codex_utils_time::Timestamp::now();
    let calls = finish();
    assert_eq!(observed.timestamp(), expected.seconds);
    assert_eq!(observed.timestamp_subsec_nanos(), expected.nanoseconds);
    assert_eq!(calls.reads, vec![expected]);
    assert_eq!(calls.unused, 0);
    assert_eq!(calls.exhausted_reads, 0);
}
