//! Retain unreaped process handles without detaching I/O or reaper threads.
//!
//! A reservation exists before spawn. An unconfirmed child occupies that same
//! slot after the originating call returns and permanently closes its owner.

use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::ExitStatus;
use std::sync::Mutex;

use std::process::Child;
use std::process::Command;
use tokio_util::sync::CancellationToken;

// Reserve actual storage before spawn. Existing per-cell admission still owns
// concurrency; this table does not impose an unrelated process-wide limit.
static CUSTODY: Mutex<Vec<Slot>> = Mutex::new(Vec::new());

enum Slot {
    Vacant,
    Reserved,
    Retained(RetainedChild),
}

struct RetainedChild {
    child: Child,
    pid: Option<u32>,
    receipt_directory: PathBuf,
    wait_failed: bool,
    private_receipts: bool,
}

pub(super) struct Cleanup {
    pub(super) status: Option<ExitStatus>,
    pub(super) pending: bool,
    pub(super) error: Option<String>,
}

/// Own one reserved slot and, after spawn, the sole process handle.
/// Drop preserves custody on all early-return and unwinding paths.
pub(super) struct ProcessCustody<'a> {
    table: &'a Mutex<Vec<Slot>>,
    slot: Option<usize>,
    pub(super) child: Option<Child>,
    pid: Option<u32>,
    receipt_directory: PathBuf,
    cancellation: CancellationToken,
    pub(super) wait_failed: bool,
    private_receipts: bool,
}

impl ProcessCustody<'static> {
    pub(super) fn reserve(
        cancellation: &CancellationToken,
        receipt_directory: &Path,
    ) -> Result<Self, String> {
        Self::from_table(&CUSTODY, cancellation, receipt_directory)
    }
}

impl ProcessCustody<'static> {
    #[cfg(unix)]
    pub(super) fn reserve_private(
        cancellation: &CancellationToken,
        receipt_directory: &Path,
    ) -> Result<Self, String> {
        let mut custody = Self::reserve(cancellation, receipt_directory)?;
        custody.private_receipts = true;
        Ok(custody)
    }
}

impl<'a> ProcessCustody<'a> {
    fn from_table(
        table: &'a Mutex<Vec<Slot>>,
        cancellation: &CancellationToken,
        receipt_directory: &Path,
    ) -> Result<Self, String> {
        let mut custody = Self {
            table,
            slot: None,
            child: None,
            pid: None,
            receipt_directory: receipt_directory.to_path_buf(),
            cancellation: cancellation.clone(),
            wait_failed: false,
            private_receipts: false,
        };
        let mut reaped = Vec::new();
        let mut reap_errors = Vec::new();
        custody.slot = Some({
            let mut slots = match table.lock() {
                Ok(slots) => slots,
                Err(poisoned) => {
                    // Release the poisoned guard before cancellation wakes any
                    // task that could attempt another custody reservation.
                    drop(poisoned.into_inner());
                    cancellation.cancel();
                    return Err("native process custody is poisoned".to_string());
                }
            };
            for slot in slots.iter_mut() {
                if let Slot::Retained(retained) = slot
                    && !retained.wait_failed
                {
                    match retained.child.try_wait() {
                        Ok(Some(status)) => {
                            reaped.push((
                                retained.receipt_directory.clone(),
                                retained.pid,
                                status,
                                retained.private_receipts,
                            ));
                            *slot = Slot::Vacant;
                        }
                        Ok(None) => {}
                        Err(error) => {
                            retained.wait_failed = true;
                            reap_errors.push((retained.pid, error));
                        }
                    }
                }
            }
            if let Some(index) = slots.iter().position(|slot| matches!(slot, Slot::Vacant)) {
                slots[index] = Slot::Reserved;
                index
            } else {
                slots.try_reserve(/*additional*/ 1).map_err(|error| {
                    format!("native process custody reservation failed: {error}")
                })?;
                let index = slots.len();
                slots.push(Slot::Reserved);
                index
            }
        });
        // No filesystem operation, callback, await, or blocking wait holds the
        // custody mutex. A retained receipt remains conservative if this fails.
        for (pid, error) in reap_errors {
            tracing::warn!(?pid, %error, "native process remains in retained custody");
        }
        for (receipt_directory, pid, status, private_receipts) in reaped {
            let receipt = serde_json::json!({
                "pid": pid,
                "exit_code": status.code(),
                "cleanup_pending": false,
                "reaped_after_retention": true,
                "owner_reopened": false,
            });
            let recorded = if private_receipts {
                write_private_receipt(
                    &receipt_directory.join("cleanup.json"),
                    receipt.to_string().as_bytes(),
                )
                .map_err(std::io::Error::other)
            } else {
                std::fs::write(receipt_directory.join("cleanup.json"), receipt.to_string())
            };
            if let Err(error) = recorded {
                tracing::warn!(?pid, %error, "cleanup receipt write failed");
            }
        }
        Ok(custody)
    }

    pub(super) fn spawn(&mut self, command: &mut Command) -> Result<u32, String> {
        if self.slot.is_none() || self.child.is_some() || self.wait_failed {
            return Err("native process custody reservation was already consumed".to_string());
        }
        // Install the returned handle before any fallible inspection or pipe
        // extraction. No other owner may replace a Reserved slot.
        self.child = Some(command.spawn().map_err(|error| error.to_string())?);
        let pid = self
            .child
            .as_ref()
            .ok_or("spawned worker handle absent")?
            .id();
        self.pid = Some(pid);
        Ok(pid)
    }

    pub(super) fn finish(&mut self) -> Cleanup {
        let Some(index) = self.slot.take() else {
            return Cleanup {
                status: None,
                pending: false,
                error: None,
            };
        };
        let (replacement, cleanup) = match self.child.take() {
            None => (
                Slot::Vacant,
                Cleanup {
                    status: None,
                    pending: false,
                    error: None,
                },
            ),
            Some(mut child) => {
                drop(child.stdin.take());
                drop(child.stdout.take());
                drop(child.stderr.take());
                let observed = if self.wait_failed {
                    Err(std::io::Error::other("worker wait identity is unconfirmed"))
                } else {
                    child.try_wait()
                };
                match observed {
                    Ok(Some(status)) => (
                        Slot::Vacant,
                        Cleanup {
                            status: Some(status),
                            pending: false,
                            error: None,
                        },
                    ),
                    pending => {
                        self.cancellation.cancel();
                        let error = match pending {
                            Ok(None) => child.kill().err().map(|error| error.to_string()),
                            Err(error) => {
                                // ECHILD may mean the numeric PID no longer
                                // denotes our waitable child. Never signal or
                                // automatically poll that identity again.
                                self.wait_failed = true;
                                Some(format!("wait failed: {error}"))
                            }
                            Ok(Some(_)) => unreachable!("reaped child handled above"),
                        };
                        (
                            Slot::Retained(RetainedChild {
                                child,
                                pid: self.pid,
                                receipt_directory: self.receipt_directory.clone(),
                                wait_failed: self.wait_failed,
                                private_receipts: self.private_receipts,
                            }),
                            Cleanup {
                                status: None,
                                pending: true,
                                error,
                            },
                        )
                    }
                }
            }
        };
        // A poisoned table still has to retain its outstanding process. The
        // poison is never cleared; future admissions fail closed.
        let mut slots = self
            .table
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        slots[index] = replacement;
        cleanup
    }
}

pub(super) fn write_private_receipt(path: &Path, bytes: &[u8]) -> Result<(), String> {
    let mut options = std::fs::OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options
            .mode(0o600)
            .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC);
    }
    options
        .open(path)
        .and_then(|mut file| file.write_all(bytes))
        .map_err(|e| e.to_string())
}

impl Drop for ProcessCustody<'_> {
    fn drop(&mut self) {
        let cleanup = self.finish();
        if cleanup.pending {
            tracing::error!(
                pid = self.pid,
                error = ?cleanup.error,
                "native owner closed with unconfirmed process cleanup"
            );
        }
    }
}

#[cfg(all(test, unix))]
#[path = "native_memory_process_custody_tests.rs"]
mod tests;

#[cfg(all(test, windows))]
#[path = "native_memory_process_windows_custody_tests.rs"]
mod tests;
