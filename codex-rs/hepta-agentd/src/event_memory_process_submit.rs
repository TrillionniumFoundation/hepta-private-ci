//! Synchronous bounded input and completion under live owner scopes.
use super::*;
use crate::cell_semantic_process::read_bounded;
use std::io::ErrorKind;
use std::io::Write;
use std::time::Duration;

impl PreparedEventMemoryWorkerV1<'_> {
    /// Run only inside the actual synchronous owner/ModelUpdate callback.
    /// Source checks stay in the host. A refusal remains sticky even if the child exits 0.
    pub(crate) fn submit(
        mut self,
        request: &[u8],
        check_current: impl Fn() -> Result<()>,
    ) -> Result<CapturedEventMemoryUpdateV1> {
        check_current()?;
        self.config.check_original_package_profile(&self.directory, self.profile)?;
        self.profile.validate_request(self.config, request)?;
        let request_sha = Digest32::of_bytes(request);
        write_new(&self.directory.join("REQUEST.json"), request)?;
        File::open(&self.directory)?.sync_all()?;
        let mut packet = request_sha.to_string().into_bytes();
        packet.push(b'\n');
        packet.extend_from_slice(request);
        let mut sent = 0_usize;
        let mut refusal = None;
        while sent < packet.len() {
            if let Err(error) = check_current() {
                refusal = Some(format!("source-check:{error}"));
                break;
            }
            if self.started.elapsed() >= self.config.maximum_elapsed {
                refusal = Some("deadline".into());
                break;
            }
            if self.stdout.metadata()?.len() > self.profile.io_limit() as u64
                || self.stderr.metadata()?.len() > 64 * 1024
            {
                refusal = Some("output-limit".into());
                break;
            }
            if self
                .child
                .as_mut()
                .ok_or("child missing")?
                .try_wait()?
                .is_some()
            {
                refusal = Some("child-exited-before-input-complete".into());
                break;
            }
            match self
                .stdin
                .as_mut()
                .ok_or("child stdin missing")?
                .write(&packet[sent..])
            {
                Ok(0) => {
                    refusal = Some("stdin-closed".into());
                    break;
                }
                Ok(count) => sent += count,
                Err(error) if error.kind() == ErrorKind::WouldBlock => {
                    std::thread::sleep(Duration::from_millis(5))
                }
                Err(error) if error.kind() == ErrorKind::Interrupted => {}
                Err(error) => {
                    refusal = Some(format!("stdin:{error}"));
                    break;
                }
            }
        }
        // EOF is delivered only after the complete input or a sticky refusal.
        if refusal.is_some() {
            let _ = self.child.as_mut().ok_or("child missing")?.kill();
        }
        self.stdin.take();
        let status = loop {
            if let Some(status) = self.child.as_mut().ok_or("child missing")?.try_wait()? {
                break status;
            }
            if refusal.is_none() {
                if let Err(error) = check_current() {
                    refusal = Some(format!("source-check:{error}"));
                } else if self.started.elapsed() >= self.config.maximum_elapsed {
                    refusal = Some("deadline".into());
                } else if self.stdout.metadata()?.len() > self.profile.io_limit() as u64
                    || self.stderr.metadata()?.len() > 64 * 1024
                {
                    refusal = Some("output-limit".into());
                }
            }
            if refusal.is_some() {
                let child = self.child.as_mut().ok_or("child missing")?;
                let _ = child.kill();
                break child.wait()?;
            }
            std::thread::sleep(Duration::from_millis(5));
        };
        let pid = self.child.as_ref().ok_or("child missing")?.id();
        self.child.take();
        if refusal.is_none() {
            if self.started.elapsed() >= self.config.maximum_elapsed {
                refusal = Some("deadline-at-exit".into());
            } else if let Err(error) = check_current() {
                refusal = Some(format!("source-postcheck:{error}"));
            }
        }
        if refusal.is_none() {
            if let Err(error) = self.config.check_original_package_profile(&self.directory, self.profile) {
                refusal = Some(format!("private-source-postcheck:{error}"));
            }
        }
        if let Some(reason) = refusal.as_mut() {
            let bounded: String = reason.chars().take(1024).collect();
            *reason = bounded;
        }
        self.stdout.sync_all()?;
        self.stderr.sync_all()?;
        use std::os::unix::process::ExitStatusExt;
        let terminal=EventMemoryProcessTerminalV1 {
            schema:self.profile.schemas()[1].into(),
            preparation_sha256:Digest32::of_bytes(&self.preparation).to_string(),
            request_sha256:request_sha.to_string(),request_bytes:request.len() as u64,input_bytes_sent:sent as u64,
            child_pid:pid,
            stdout_sha256:Digest32::of_reader(File::open(self.directory.join("stdout.json"))?,512*1024*1024)?.to_string(),
            stderr_sha256:Digest32::of_reader(File::open(self.directory.join("stderr.log"))?,512*1024*1024)?.to_string(),
            exit_code:status.code(),signal:status.signal(),refusal,
            process_elapsed_nanos:self.started.elapsed().as_nanos(),
            timing_boundary:"after acknowledged child exit and output hashes; before terminal serialization and readback".into(),
        };
        let terminal = serde_json::to_vec(&terminal)?;
        write_new(&self.directory.join("TERMINAL.json"), &terminal)?;
        File::open(&self.directory)?.sync_all()?;
        Ok(CapturedEventMemoryUpdateV1 {
            request: request.to_vec(),
            stdout: read_bounded(&self.directory.join("stdout.json"), u64::try_from(self.profile.io_limit())?)?,
            stderr: read_bounded(&self.directory.join("stderr.log"), 64 * 1024)?,
            terminal,
            preparation: self.preparation.clone(),
        })
    }
}
