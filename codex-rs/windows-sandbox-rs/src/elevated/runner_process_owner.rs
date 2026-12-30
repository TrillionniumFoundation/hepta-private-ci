use super::RunnerProcess;
use super::custody::RunnerAdmission;
use super::custody::RunnerCustody;
use super::custody::RunnerResourceKeepalive;
use crate::token::fresh_managed_base::FreshManagedRunnerBase;
use crate::token::fresh_managed_base::ManagedRunnerPreparation;
use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use codex_utils_pty::ProcessCleanupCustody;
use std::fs::File;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::OwnedHandle;
use std::sync::Arc;
use std::sync::Mutex;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::System::Threading::TerminateProcess;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

/// Cleanup custody for a broker created by this call. The pure observer never
/// terminates a process; production keeps this owner until native reconciliation.
pub(crate) struct RunnerProcessOwner {
    process: RunnerProcess,
    abort_attempted: bool,
    custody: Option<Arc<RunnerCustody>>,
    failed: bool,
    managed_preparation: Option<Arc<Mutex<ManagedRunnerPreparation>>>,
    managed_base: Option<Arc<Mutex<FreshManagedRunnerBase>>>,
    capture_control: Option<super::capture_control::CaptureControl>,
}

impl RunnerProcessOwner {
    #[cfg(test)]
    pub(crate) fn new(handle: OwnedHandle) -> Self {
        Self {
            process: RunnerProcess::new(handle),
            abort_attempted: false,
            custody: None,
            failed: false,
            managed_preparation: None,
            managed_base: None,
            capture_control: None,
        }
    }

    pub(crate) fn from_admission(handle: OwnedHandle, admission: RunnerAdmission) -> Self {
        let process = RunnerProcess::new(handle);
        let custody = admission.attach(Arc::clone(&process.handle));
        Self {
            process,
            abort_attempted: false,
            custody: Some(custody),
            failed: false,
            managed_preparation: None,
            managed_base: None,
            capture_control: None,
        }
    }

    /// Retain source custody before native queries can fail or unwind.
    /// A pending preparation is not a successfully captured witness.
    pub(crate) fn retain_managed_preparation(
        &mut self,
        preparation: Arc<Mutex<ManagedRunnerPreparation>>,
    ) -> Result<()> {
        anyhow::ensure!(
            !self.failed && self.managed_preparation.is_none() && self.managed_base.is_none(),
            "managed runner preparation was already retained or refused"
        );
        let custody = self
            .custody
            .as_ref()
            .context("runner managed resource has no native cleanup custody")?;
        self.managed_preparation = Some(Arc::clone(&preparation));
        let resource = preparation as Arc<dyn RunnerResourceKeepalive>;
        let result = custody.retain_managed_resource(resource);
        self.failed |= result.is_err();
        self.publish_custody();
        result.map_err(anyhow::Error::from)
    }

    /// Accept only the witness borrowing the already retained original resources.
    /// This does not qualify a sandbox or extend any observation deadline.
    pub(crate) fn retain_managed_base(
        &mut self,
        managed_base: FreshManagedRunnerBase,
    ) -> Result<()> {
        anyhow::ensure!(
            !self.failed && self.managed_base.is_none(),
            "managed runner witness was already retained or refused"
        );
        let preparation = self
            .managed_preparation
            .as_ref()
            .context("runner managed preparation was not retained")?;
        anyhow::ensure!(
            managed_base.retains_preparation(preparation),
            "managed runner witness belongs to another preparation"
        );
        self.managed_base = Some(Arc::new(Mutex::new(managed_base)));
        Ok(())
    }

    pub(crate) fn require_managed_base_retained(&self) -> Result<()> {
        anyhow::ensure!(
            !self.failed
                && self.managed_base.is_some()
                && self.managed_preparation.is_some()
                && self.custody.is_some(),
            "runner managed resource was not retained"
        );
        Ok(())
    }

    pub(crate) fn revalidate_managed_base(&mut self) -> Result<()> {
        let result = (|| {
            let managed_base = self
                .managed_base
                .as_ref()
                .context("runner managed resource was not retained")?;
            let mut managed_base = managed_base
                .lock()
                .map_err(|_| anyhow::anyhow!("runner managed resource validation poisoned"))?;
            managed_base.revalidate()
        })();
        self.failed |= result.is_err();
        self.publish_custody();
        result
    }

    pub(crate) fn cleanup_custody(&self) -> Result<Arc<dyn ProcessCleanupCustody>> {
        self.custody
            .as_ref()
            .map(|custody| Arc::clone(custody) as Arc<dyn ProcessCleanupCustody>)
            .context("runner native cleanup custody was not registered")
    }

    fn publish_custody(&self) {
        if let Some(custody) = &self.custody {
            custody.publish_owner_facts(
                self.process.deadline,
                self.process.observation_deadline,
                self.process.native_exit_code,
                self.failed,
            );
        }
    }

    pub(crate) fn arm_timeout(&mut self, timeout_ms: Option<u64>) -> Result<()> {
        let result = self.process.arm_timeout(timeout_ms);
        self.failed |= result.is_err();
        self.publish_custody();
        result
    }

    pub(crate) fn wait_for_exit(
        &mut self,
        expected_exit_code: i32,
        cancelled: impl Fn() -> bool,
    ) -> Result<()> {
        let result = self.process.wait_for_exit(expected_exit_code, cancelled);
        self.failed |= result.is_err();
        self.publish_custody();
        result
    }

    pub(crate) fn read_frame(
        &mut self,
        pipe: &mut File,
        cancelled: impl Fn() -> bool,
    ) -> Result<Option<crate::ipc_framed::FramedMessage>> {
        if !self.process.armed {
            bail!("runner command deadline was not armed");
        }
        super::pipe_read::read_frame(pipe, self.process.deadline, cancelled)
    }

    /// The capture transport has one control writer. Keep its original File in
    /// this owner so a partial termination frame can never be sent on a new pipe.
    pub(crate) fn retain_capture_control(&mut self, pipe: File) -> Result<()> {
        anyhow::ensure!(self.process.armed, "runner command deadline was not armed");
        anyhow::ensure!(
            self.capture_control.is_none(),
            "runner capture control was already retained"
        );
        self.capture_control = Some(super::capture_control::CaptureControl::new(pipe));
        Ok(())
    }

    /// A capture cancellation requests termination; it does not supply an exit
    /// result. The original decoder and the same native process observer still
    /// have to establish the command result within the first absolute budget.
    pub(crate) fn read_capture_frame(
        &mut self,
        pipe: &mut File,
        cancelled: impl Fn() -> bool,
    ) -> Result<Option<crate::ipc_framed::FramedMessage>> {
        anyhow::ensure!(self.process.armed, "runner command deadline was not armed");
        let process = &mut self.process;
        let control = self
            .capture_control
            .as_mut()
            .context("runner capture control was not retained")?;
        let result = super::pipe_read::read_frame_with_control(pipe, process.deadline, || {
            if !control.requested() && cancelled() {
                let deadline = process.observation_end().map_err(std::io::Error::other)?;
                control.request(deadline)?;
            }
            control.poll()
        });
        self.publish_custody();
        result
    }

    /// Preserve the original error even if cleanup observes native termination.
    /// A failed protocol or cancelled observation cannot become successful Exit.
    pub(crate) fn reconcile_failure(&mut self, error: anyhow::Error) -> anyhow::Error {
        self.failed = true;
        // Admission is fenced before cleanup can block or perform an abort.
        self.publish_custody();
        #[cfg(test)]
        custody_tests::after_failure_fence();
        let result = match self.abort_and_reconcile() {
            Ok(code) => error.context(format!("retained runner native exit observed: {code}")),
            Err(cleanup) => error.context(format!(
                "retained runner terminal state unknown: {cleanup:#}"
            )),
        };
        self.publish_custody();
        result
    }

    fn abort_and_reconcile(&mut self) -> Result<u32> {
        if let Some(code) = self.process.native_exit_code {
            return Ok(code);
        }
        if self.abort_attempted {
            bail!("runner abort was already attempted without native confirmation");
        }
        self.abort_attempted = true;
        if !self.process.armed {
            // Pipe startup used to request abort and close its native handle.
            // Preserve that no-wait policy; retain unknown custody instead.
            let handle = self.process.handle.as_raw_handle() as HANDLE;
            if unsafe {
                TerminateProcess(handle, /*uexitcode*/ 1)
            } == 0
            {
                return Err(std::io::Error::last_os_error())
                    .context("could not abort retained runner during startup");
            }
            bail!("runner startup abort requested without a native terminal observation");
        }
        // Retain the first observation deadline, including after cancellation
        // or an error. An exhausted budget permits no new terminal wait.
        let deadline = self.process.observation_end()?;
        let handle = self.process.handle.as_raw_handle() as HANDLE;
        if unsafe {
            TerminateProcess(handle, /*uexitcode*/ 1)
        } == 0
        {
            let error = std::io::Error::last_os_error();
            // TerminateProcess can also fail when the exact process has already
            // exited. Only the retained handle and the same budget prove that.
            if unsafe {
                WaitForSingleObject(handle, /*dwmilliseconds*/ 0)
            } == WAIT_OBJECT_0
            {
                return self.process.read_native_exit(deadline, &|| false);
            }
            return Err(error).context("could not abort the retained runner process");
        }
        self.process.wait_native_until(deadline, || false)
    }
}

impl Drop for RunnerProcessOwner {
    fn drop(&mut self) {
        if self.process.native_exit_code.is_none() {
            self.failed = true;
            self.publish_custody();
        }
        if self.process.native_exit_code.is_none() && !self.abort_attempted {
            // Covers an early return or unwinding before explicit failure
            // reconciliation. Drop never publishes a terminal result.
            let _ = self.abort_and_reconcile();
        }
        self.publish_custody();
    }
}

#[cfg(test)]
#[path = "runner_process_owner_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "runner_owned_job_tests.rs"]
mod job_tests;

#[cfg(test)]
#[path = "runner_custody_tests.rs"]
mod custody_tests;

#[cfg(test)]
#[path = "runner_capture_cancellation_tests.rs"]
mod capture_cancellation_tests;

#[cfg(test)]
#[path = "runner_resource_custody_tests.rs"]
mod resource_custody_tests;

#[cfg(test)]
#[path = "runner_capture_staging_tests.rs"]
mod capture_staging_tests;
