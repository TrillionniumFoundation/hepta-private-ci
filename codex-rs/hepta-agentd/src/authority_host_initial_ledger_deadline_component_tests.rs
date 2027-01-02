//! Real original registration and a fixed, naturally expired component session.
//! This helper is test-only. The ordinary positive test uses both product mains.

use super::*;
use std::path::Path;

impl PreparedHostAuthoritySession {
    pub(crate) fn exercise_original_ledger_expiry_for_test(
        mut self,
        files: RootGenerationInitialDeploymentFilesV1,
        ready: impl FnOnce() -> io::Result<()> + Send,
        consumer_ready: impl FnOnce() -> io::Result<()>,
        consumer_finished: impl FnOnce() -> io::Result<()>,
        root_path: &Path,
    ) -> io::Result<serde_json::Value> {
        assert_eq!(self.config.timeout_ms, 500);
        // The existing Root component fixture's fifteen-second session is
        // fixed before this test opens its service. No ordinary A budget changes.
        assert_eq!(self.config.lifetime_ms, 15_000);
        let session_start = Instant::now();
        let session_end = session_start
            .checked_add(Duration::from_millis(self.config.lifetime_ms))
            .ok_or_else(|| io::Error::other("component session end overflow"))?;
        let initial = BoundInitial::bind(
            self.initial_publication
                .take()
                .ok_or_else(|| io::Error::other("original Initial runtime missing"))?,
            &self.config,
            session_end,
        )?;
        assert_eq!(initial.runtime.original_end.get(), Some(&session_end));
        initial
            .runtime
            .phase
            .compare_exchange(PREPARED, ACTIVE, Ordering::AcqRel, Ordering::Acquire)
            .map_err(|_| io::Error::other("original component Initial already active"))?;
        let stopping = AtomicBool::new(false);
        std::thread::scope(|scope| {
            let worker = scope.spawn(|| {
                let outcome = crate::authority_host_runtime::listeners::serve_lanes_with_ready(
                    &self.service,
                    &self.config,
                    &self.registration,
                    &self.owner_pidfd,
                    ready,
                );
                (Instant::now(), outcome)
            });
            let observed: io::Result<serde_json::Value> = (|| {
                consumer_ready()?;
                let request_started = Instant::now();
                let request_end = request_started
                    .checked_add(Duration::from_millis(self.config.timeout_ms))
                    .ok_or_else(|| io::Error::other("component request end overflow"))?
                    .min(session_end);
                assert!(request_end < session_end);
                let context = InitialEnrollmentContext {
                    initial: &initial,
                    service: &self.service,
                    config: &self.config,
                    registration: &self.registration,
                    owner: &self.owner_pidfd,
                    stopping: &stopping,
                    end: session_end,
                };
                // This calls the production Initial, Cell and Ledger
                // enrollment path with its original before/after checks.
                let (slot, _run_start) = files.with_original_enrollment_inputs_for_deadline_test(
                    self.config.peer_uid,
                    |inputs| context.enroll_original(inputs, request_end),
                )?;
                let original = initial
                    .runtime
                    .source_capture
                    .as_ref()
                    .ok_or_else(|| io::Error::other("original Source attachment missing"))?
                    .take_original_ledger_for_deadline_test()?;
                original.require_actual_deadlines_for_test(request_end, session_end)?;
                assert!(Instant::now() < request_end);
                let registration_micros = request_started.elapsed().as_micros();
                RegisteredGenerationInitial::require_original_enrollment_profile(&slot)?;
                // A single real wait for the previously fixed end. No new end
                // is computed, no fake clock is installed and no retry occurs.
                std::thread::sleep(session_end.saturating_duration_since(Instant::now()));
                assert!(Instant::now() >= session_end);
                let proof = original.assert_expired_capture_stays_armed_for_test(root_path)?;
                Ok(serde_json::json!({
                    "actual_original_registration_micros": registration_micros,
                    "unchanged_request_timeout_ms": self.config.timeout_ms,
                    "predeclared_component_session_ms": self.config.lifetime_ms,
                    "fixed_original_session_elapsed_micros": session_start.elapsed().as_micros(),
                    "capture": proof
                }))
            })();
            let finished = consumer_finished();
            let (served_until, served) = worker
                .join()
                .map_err(|_| io::Error::other("original component service worker panicked"))?;
            let mut proof = observed?;
            finished?;
            assert!(
                served_until >= session_end,
                "original five-lane service ended before the fixed component session"
            );
            proof["original_five_lane_result_after_fixed_end"] = serde_json::json!({
                "exit_success": served.is_ok(),
                "error_kind": served.err().map(|error| format!("{:?}", error.kind()))
            });
            Ok(proof)
        })
    }
}
