//! Actual runtime owner and process File survive until the same Child exits.
//! The child is an ownership fixture, not V13 model or adoption evidence.

use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io;
use std::io::Write;
use std::path::Path;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use anyhow::Result;
use pretty_assertions::assert_eq;

use super::Fixture;
use super::V13GenerationOwnerModeV1;
use super::bootstrap_agentd_v13_generation_v1;

const WATCHDOG: Duration = Duration::from_secs(/*secs*/ 5);

fn locked(path: &Path) -> io::Result<bool> {
    let probe = OpenOptions::new().read(true).write(true).open(path)?;
    match probe.try_lock() {
        Err(TryLockError::WouldBlock) => Ok(true),
        Err(TryLockError::Error(error)) => Err(error),
        Ok(()) => {
            probe.unlock()?;
            Ok(false)
        }
    }
}

fn writer(path: &Path) -> Result<Arc<File>> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(path)?;
    file.try_lock()
        .map_err(|error| io::Error::other(error.to_string()))?;
    Ok(Arc::new(file))
}

struct ObservedChild {
    child: Option<Child>,
    owner: Option<Arc<dyn Send + Sync>>,
}

impl ObservedChild {
    fn start(owner: Arc<dyn Send + Sync>) -> Result<Self> {
        let child = Command::new("/usr/bin/python3")
            .args(["-I", "-B", "-c", "import sys; sys.stdin.buffer.read(1)"])
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()?;
        Ok(Self {
            child: Some(child),
            owner: Some(owner),
        })
    }

    fn finish(mut self) -> Result<()> {
        let child = self
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("fixture child absent"))?;
        let mut input = child
            .stdin
            .take()
            .ok_or_else(|| io::Error::other("fixture stdin absent"))?;
        input.write_all(b"x")?;
        drop(input);
        let until = Instant::now() + WATCHDOG;
        let status = loop {
            if let Some(status) = child.try_wait()? {
                break status;
            }
            if Instant::now() >= until {
                return Err(io::Error::other("fixture exit unconfirmed").into());
            }
            thread::park_timeout(Duration::from_millis(/*millis*/ 2));
        };
        drop(self.child.take());
        drop(self.owner.take());
        assert!(status.success());
        Ok(())
    }
}

impl Drop for ObservedChild {
    fn drop(&mut self) {
        if self.child.is_some() {
            // Failed test cleanup cannot certify exit or release the owner.
            // Production wait/error/Drop behavior is tested in Neuron's actual
            // retained-slot helper, including full capacity and poison paths.
            std::mem::forget((self.child.take(), self.owner.take()));
        }
    }
}

#[test]
fn original_runtime_files_outlive_bootstrap_drop_and_rejected_writer_rebinding() -> Result<()> {
    for reject_replacement in [false, true] {
        let fixture = Fixture::new()?;
        let (handle, bootstrap) = bootstrap_agentd_v13_generation_v1(
            &fixture.identity,
            fixture.config.clone(),
            fixture.files()?,
            V13GenerationOwnerModeV1::InitializeEmpty,
            &fixture.prepared,
        )?;
        let path = fixture.paths[0].with_file_name("original-process-writer");
        let original = writer(&path)?;
        let original_weak = Arc::downgrade(&original);
        let bootstrap = bootstrap.with_process_writer(Arc::clone(&original))?;
        drop(original);
        let before = fixture.owner_bytes()?;
        let (owner, writer_slot) = bootstrap.native_lifetime_resources();
        drop(writer_slot);
        let native = ObservedChild::start(
            owner
                .upgrade()
                .ok_or_else(|| io::Error::other("original runtime owner absent"))?,
        )?;
        if reject_replacement {
            let replacement = writer(&path.with_file_name("other-process-writer"))?;
            assert!(bootstrap.with_process_writer(replacement).is_err());
        } else {
            drop(bootstrap);
        }
        drop(handle);
        let same_owner = owner.upgrade().is_some();
        let same_file = original_weak.upgrade().is_some();
        let writer_locked = locked(&path);
        let journal_locked = locked(&fixture.paths[0]);
        let control_locked = locked(&fixture.paths[2]);
        native.finish()?;
        let until = Instant::now() + WATCHDOG;
        while original_weak.upgrade().is_some() && Instant::now() < until {
            thread::park_timeout(Duration::from_millis(/*millis*/ 2));
        }
        assert!(same_owner);
        assert!(same_file);
        assert!(writer_locked?);
        assert!(journal_locked?);
        assert!(control_locked?);
        assert!(owner.upgrade().is_none());
        assert!(original_weak.upgrade().is_none());
        assert!(!locked(&path)?);
        assert!(!locked(&fixture.paths[0])?);
        assert!(!locked(&fixture.paths[2])?);
        assert_eq!(fixture.owner_bytes()?, before);
    }
    Ok(())
}
