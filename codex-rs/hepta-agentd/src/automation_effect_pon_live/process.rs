//! One admitted native client, with the original deadline and cancellation.
//! No live request opens a Node or falls back to a cold namespace.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Instant;

use super::config::LiveNativeProfile;
use super::config::Operation;
use crate::automation_effect_pon::NativeCapture;
use crate::automation_effect_pon::run_native_process;

struct Cancellation(Arc<AtomicBool>);

impl Drop for Cancellation {
    fn drop(&mut self) {
        self.0.store(true, Ordering::Release);
    }
}

pub(super) async fn invoke_before(
    profile: Arc<LiveNativeProfile>,
    operation: Operation,
    packet: Vec<u8>,
    deadline: Instant,
) -> Option<NativeCapture> {
    pon_qualification_phase!("native.live.queue.enter operation={operation:?}");
    let admission = Arc::clone(&profile.gate).try_acquire_owned().ok()?;
    let cancellation = Cancellation(Arc::new(AtomicBool::new(false)));
    let cancelled = Arc::clone(&cancellation.0);
    tokio::task::spawn_blocking(move || {
        let _admission = admission;
        pon_qualification_phase!("native.live.worker.enter operation={operation:?}");
        let alive = || Instant::now() < deadline && !cancelled.load(Ordering::Acquire);
        if !alive() {
            return None;
        }
        profile.check_identity().ok()?;
        if !alive() {
            return None;
        }
        let command = profile.command(operation, deadline)?;
        // The common runner rechecks the fixed deadline immediately before
        // spawn and owns process-group cancellation, output bounds and reaping.
        #[cfg(test)]
        profile.run_entries.fetch_add(1, Ordering::Relaxed);
        let result = run_native_process(command, &packet, deadline, &cancelled);
        pon_qualification_phase!(
            "native.live.worker.run.end operation={operation:?} ok={} error_kind={:?}",
            result.is_ok(),
            result.as_ref().err().map(std::io::Error::kind)
        );
        let result = result.ok()?;
        profile.check_identity().ok()?;
        alive().then_some(result)
    })
    .await
    .ok()
    .flatten()
}

#[cfg(test)]
#[path = "process_tests.rs"]
mod tests;
