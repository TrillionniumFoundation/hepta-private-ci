use std::cell::RefCell;
use std::io;
use std::marker::PhantomData;
use std::os::windows::io::AsRawHandle;
use std::os::windows::io::BorrowedHandle;
use std::os::windows::io::OwnedHandle;
use std::rc::Rc;
use windows_sys::Win32::Foundation::HANDLE;
use windows_sys::Win32::Foundation::WAIT_FAILED;
use windows_sys::Win32::Foundation::WAIT_OBJECT_0;
use windows_sys::Win32::Foundation::WAIT_TIMEOUT;
use windows_sys::Win32::System::Threading::GetProcessId;
use windows_sys::Win32::System::Threading::WaitForSingleObject;

enum Observation {
    AwaitingSpawn,
    Process(OwnedHandle),
    Error(String),
}

std::thread_local! {
    static OBSERVATION: RefCell<Option<Observation>> = const { RefCell::new(None) };
}

// The capture API and original test are synchronous. Do not move this probe
// to another thread, where the armed observation would no longer be visible.
pub(crate) struct Probe {
    _same_thread: PhantomData<Rc<()>>,
}

pub(crate) fn begin() -> io::Result<Probe> {
    OBSERVATION.with(|slot| {
        let mut slot = slot.borrow_mut();
        if slot.is_some() {
            return Err(io::Error::other(
                "capture runner observation is already armed",
            ));
        }
        *slot = Some(Observation::AwaitingSpawn);
        Ok(Probe {
            _same_thread: PhantomData,
        })
    })
}

// Called while the original successful startup still owns this exact HANDLE.
// Record failures without changing the retained process owner's startup result.
pub(super) fn retain_spawned_handle(process: HANDLE) {
    OBSERVATION.with(|slot| {
        let mut slot = slot.borrow_mut();
        let Some(state) = slot.as_mut() else {
            return;
        };
        if !matches!(state, Observation::AwaitingSpawn) {
            *state =
                Observation::Error("multiple runners reached one capture observation".to_owned());
            return;
        }
        // Startup still owns a valid nonzero process HANDLE until this call returns.
        let process = unsafe { BorrowedHandle::borrow_raw(process as _) };
        *state = match process.try_clone_to_owned() {
            Ok(handle) => Observation::Process(handle),
            Err(error) => Observation::Error(format!("duplicate original runner HANDLE: {error}")),
        };
    });
}

impl Probe {
    pub(crate) fn observe(&self, phase: &str) -> io::Result<()> {
        OBSERVATION.with(|slot| {
            let slot = slot.borrow();
            let process = match slot.as_ref() {
                Some(Observation::Process(handle)) => handle,
                Some(Observation::AwaitingSpawn) => {
                    return Err(io::Error::other("capture runner HANDLE was not observed"));
                }
                Some(Observation::Error(error)) => {
                    return Err(io::Error::other(error.clone()));
                }
                None => return Err(io::Error::other("capture runner observation is not armed")),
            };
            let process_id = unsafe { GetProcessId(process.as_raw_handle() as _) };
            if process_id == 0 {
                return Err(io::Error::last_os_error());
            }
            // Zero timeout only observes the original process object's current state.
            let result = unsafe {
                WaitForSingleObject(process.as_raw_handle() as _, /*dwmilliseconds*/ 0)
            };
            if result == WAIT_FAILED {
                return Err(io::Error::last_os_error());
            }
            if result != WAIT_OBJECT_0 && result != WAIT_TIMEOUT {
                return Err(io::Error::other(format!("unexpected runner wait result: {result}")));
            }
            eprintln!(
                "capture-runner-owner phase={phase} pid={process_id} observed_exit={} wait_result={result}",
                result == WAIT_OBJECT_0
            );
            Ok(())
        })
    }
}

impl Drop for Probe {
    fn drop(&mut self) {
        if let Err(error) = self.observe("after-original-fixtures-drop") {
            eprintln!(
                "capture-runner-owner phase=after-original-fixtures-drop observation_error={error}"
            );
        }
        OBSERVATION.with(|slot| {
            let _ = slot.borrow_mut().take();
        });
    }
}
