//! Qualification-only trusted Linux clock; no production provider installation.
use super::*;
use pretty_assertions::assert_eq;
use std::io::Read;
use std::os::unix::fs::MetadataExt;

const KIND: &str = "CLOCK_MONOTONIC/rustix-1.1.4-ceil-us/v1";

#[derive(Debug, Eq, PartialEq)]
pub(super) struct ClockIdentity {
    boot_id: String,
    namespace: String,
    device: u64,
    inode: u64,
}

fn proc_text(path: &str) -> String {
    let file = std::fs::File::open(path).expect("trusted Linux clock source");
    let mut bytes = Vec::new();
    file.take(/*limit*/ 257)
        .read_to_end(&mut bytes)
        .expect("bounded clock read");
    assert!(bytes.len() <= 256);
    String::from_utf8(bytes).expect("clock text")
}

pub(super) fn clock_identity() -> ClockIdentity {
    let boot_id = proc_text("/proc/sys/kernel/random/boot_id")
        .trim()
        .to_owned();
    assert_eq!(boot_id.len(), 36);
    let namespace = std::fs::read_link("/proc/thread-self/ns/time")
        .expect("current thread time namespace")
        .into_os_string()
        .into_string()
        .expect("namespace identity text");
    let metadata = std::fs::metadata("/proc/thread-self/ns/time").expect("namespace inode");
    assert_eq!(namespace, format!("time:[{}]", metadata.ino()));
    ClockIdentity {
        boot_id,
        namespace,
        device: metadata.dev(),
        inode: metadata.ino(),
    }
}

impl ClockIdentity {
    fn epoch(&self) -> Digest32 {
        let mut bytes = b"hepta.composite.qualification.clock-domain.v1\0".to_vec();
        for value in [KIND, &self.boot_id, &self.namespace] {
            bytes.extend_from_slice(&(value.len() as u32).to_be_bytes());
            bytes.extend_from_slice(value.as_bytes());
        }
        for value in [self.device, self.inode] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        Digest32::of_bytes(&bytes)
    }
}

pub(super) fn clock_json(identity: &ClockIdentity) -> Value {
    json!({"kind":KIND, "boot_id":identity.boot_id, "time_namespace":identity.namespace,
        "device":identity.device, "inode":identity.inode, "epoch":identity.epoch().to_string(),
        "rounding_step_micros":1,
        "sample":"ceil raw nonnegative timespec to microseconds; resolution not measured",
        "trust":"host kernel/proc namespace trusted; identity coherence is not authentication",
        "instant_relation":"Linux std::Instant and this sample use CLOCK_MONOTONIC; both exclude suspend; no cross-platform clock claim"})
}

pub(super) fn actual_clock_record() -> (crate::AgentdSparseMemClockSampleV1, Value) {
    let identity = clock_identity();
    let instant = rustix::time::clock_gettime(rustix::time::ClockId::Monotonic);
    let seconds = u64::try_from(instant.tv_sec).expect("nonnegative monotonic seconds");
    let nanos = u64::try_from(instant.tv_nsec).expect("nonnegative nanoseconds");
    assert!(nanos < 1_000_000_000);
    let lower = seconds
        .checked_mul(1_000_000)
        .and_then(|value| value.checked_add(nanos / 1_000))
        .expect("clock floor microseconds");
    assert_eq!(clock_identity(), identity);
    let sample = crate::AgentdSparseMemClockSampleV1 {
        epoch: identity.epoch(),
        micros: lower
            .checked_add(u64::from(nanos % 1_000 != 0))
            .expect("conservative ceil microseconds"),
    };
    let record = json!({"domain":clock_json(&identity), "tv_sec":instant.tv_sec, "tv_nsec":instant.tv_nsec,
        "lower_bound_micros":lower, "upper_bound_micros":sample.micros});
    (sample, record)
}
