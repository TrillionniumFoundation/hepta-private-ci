use std::time::Duration;

use pretty_assertions::assert_eq;

use super::ProcessDeadlineOutcomeV1;
use super::ProcessDeadlinePolicyV1;
use super::ProcessTerminationOutcomeV1;
use super::enforce_process_deadline_v1;
use super::enforce_process_termination_deadline_v1;
use crate::ManagedProcess;
use crate::ProcessDriverError;
use crate::ProcessExit;
use crate::ProcessObservation;
use crate::ProcessState;

struct ReapedChild {
    kill_calls: usize,
}

impl ManagedProcess for ReapedChild {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        Ok(ProcessObservation {
            state: ProcessState::ExitedPendingLogs(ProcessExit {
                success: false,
                code: Some(17),
            }),
            logs: Vec::new(),
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        panic!("a reaped child must never receive drain requests");
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        panic!("a reaped child must never receive stop requests");
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        self.kill_calls += 1;
        Ok(())
    }
}

#[test]
fn pending_diagnostic_capture_does_not_reclassify_an_exited_execution_as_timeout() {
    let mut child = ReapedChild { kill_calls: 0 };
    let policy = ProcessDeadlinePolicyV1::new(
        Duration::from_millis(5),
        Duration::from_millis(1),
        /*max_logs_per_poll*/ 8,
    )
    .expect("deadline policy");
    assert_eq!(
        enforce_process_deadline_v1(&mut child, policy).expect("completed execution"),
        ProcessDeadlineOutcomeV1::Exited
    );
    assert_eq!(
        enforce_process_termination_deadline_v1(&mut child, policy, Duration::from_millis(5))
            .expect("confirmed termination"),
        ProcessTerminationOutcomeV1::Exited
    );
    assert_eq!(child.kill_calls, 0);
}
