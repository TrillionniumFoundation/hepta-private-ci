//! The private process boundary for one pure Gaussian computation.

use codex_hepta_neuron::GAUSSIAN_PAIRWISE_FRAME_BYTES_V1;
use rustix::process::Pid;
use rustix::process::Signal;
use std::io;
use std::os::unix::process::ExitStatusExt;
use std::process::ExitStatus;
use std::process::Stdio;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::process::Child;

use super::*;

const STDERR_BYTES: usize = 4096;

pub(super) fn observation(
    request: &GaussianPairwiseRequestV1,
    purpose: GaussianPairwiseLocalPurposeV1,
    executable_digest: Digest32,
) -> GaussianPairwiseWorkerObservationV1 {
    GaussianPairwiseWorkerObservationV1 {
        purpose,
        executable_digest,
        request_digest: Digest32::of_bytes(request.as_bytes()),
        elapsed_nanos: 0,
        child_pid: None,
        exit_code: None,
        signal: None,
        reaped: false,
        cleanup_signal_sent: false,
        stdout_bytes: 0,
        stdout_digest: Digest32::of_bytes(&[]),
        stderr: Vec::new(),
    }
}

pub(super) fn command(prepared: &Prepared, purpose: GaussianPairwiseLocalPurposeV1) -> Command {
    let mut command = Command::new(&prepared.executable);
    command
        .args([
            "--profile",
            PROFILE,
            "--local-purpose",
            match purpose {
                GaussianPairwiseLocalPurposeV1::FreshTransition => "fresh-transition",
                GaussianPairwiseLocalPurposeV1::DeterministicReplay => "deterministic-replay",
            },
        ])
        .env_clear()
        .current_dir(prepared._directory.path())
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .process_group(0)
        .kill_on_drop(true);
    // Test parent only: production has no interposer field or environment path.
    #[cfg(test)]
    if let Some(library) = &prepared.failure_test_library {
        command.env("LD_PRELOAD", library);
    }
    command
}

pub(super) async fn collect(
    mut child: Child,
    request: &GaussianPairwiseRequestV1,
    purpose: GaussianPairwiseLocalPurposeV1,
    executable_digest: Digest32,
    deadline: Instant,
    cancellation: &CancellationToken,
) -> GaussianPairwiseWorkerAttemptV1 {
    use GaussianPairwiseWorkerErrorV1 as Error;
    let started = Instant::now();
    let mut facts = observation(request, purpose, executable_digest);
    facts.child_pid = child.id();
    let mut output = Vec::new();
    let mut stderr = Vec::new();
    let pipes = (child.stdin.take(), child.stdout.take(), child.stderr.take());
    let received = if let (Some(mut input), Some(stdout), Some(errors)) = pipes {
        let io = async {
            let (_, _, _, status) = tokio::try_join!(
                async move {
                    input.write_all(request.as_bytes()).await?;
                    input.shutdown().await?;
                    drop(input);
                    Ok::<(), io::Error>(())
                },
                async {
                    stdout
                        .take((GAUSSIAN_PAIRWISE_FRAME_BYTES_V1 + 1) as u64)
                        .read_to_end(&mut output)
                        .await?;
                    if output.len() > GAUSSIAN_PAIRWISE_FRAME_BYTES_V1 {
                        Err(io::Error::other("worker output exceeds frame"))
                    } else {
                        Ok(())
                    }
                },
                async {
                    errors
                        .take((STDERR_BYTES + 1) as u64)
                        .read_to_end(&mut stderr)
                        .await?;
                    if stderr.len() > STDERR_BYTES {
                        Err(io::Error::other("worker stderr exceeds limit"))
                    } else {
                        Ok(())
                    }
                },
                child.wait(),
            )?;
            Ok::<_, io::Error>(status)
        };
        tokio::select! {
            biased;
            _ = cancellation.cancelled() => Err(Error::Cancelled),
            _ = tokio::time::sleep_until(deadline.into()) => Err(Error::Deadline),
            result = io => result.map_err(|error| Error::Io(error.to_string())),
        }
    } else {
        Err(Error::Io("missing child pipes".into()))
    };
    let complete_io = received.is_ok();
    let normal_observed_at = complete_io.then(Instant::now);
    let mut failure = None;
    let status = match received {
        Ok(status) => Some(status),
        Err(error) => {
            failure = Some(error);
            match child.try_wait() {
                Ok(Some(status)) => Some(status),
                _ => {
                    if let Some(pid) = child
                        .id()
                        .and_then(|pid| i32::try_from(pid).ok())
                        .and_then(Pid::from_raw)
                    {
                        facts.cleanup_signal_sent =
                            rustix::process::kill_process_group(pid, Signal::KILL).is_ok();
                    }
                    let _ = child.start_kill();
                    tokio::time::timeout(CLEANUP_WALL, child.wait())
                        .await
                        .ok()
                        .and_then(Result::ok)
                }
            }
        }
    };
    if let Some(status) = status.as_ref() {
        facts.reaped = true;
        facts.exit_code = status.code();
        facts.signal = status.signal();
    }
    facts.stdout_bytes = output.len();
    facts.stdout_digest = Digest32::of_bytes(&output);
    facts.stderr = stderr;
    // A cancellation can win select after bytes were partially read. Only the
    // completed try_join proves EOF on both pipes, request write completion and
    // the original successful wait. Prefixes never become retained frames.
    let decoded_normal = if complete_io && status.as_ref().is_some_and(ExitStatus::success) {
        Some(request.decode_output(&output))
    } else {
        None
    };
    let normal_return = match (&decoded_normal, normal_observed_at) {
        (Some(Ok(frame)), Some(observed_at)) => Some(GaussianPairwiseWorkerNormalReturnV1 {
            frame: frame.clone(),
            observed_at,
        }),
        _ => None,
    };
    let result = if !facts.reaped {
        Err(Error::Unreaped)
    } else if cancellation.is_cancelled() {
        Err(Error::Cancelled)
    } else if Instant::now() >= deadline {
        Err(Error::Deadline)
    } else if let Some(error) = failure {
        Err(error)
    } else if !status.as_ref().is_some_and(ExitStatus::success) {
        Err(Error::ChildExit)
    } else {
        match decoded_normal {
            Some(decoded) => decoded.map_err(Error::Output),
            None => Err(Error::Io("normal IO was not completely observed".into())),
        }
    };
    facts.elapsed_nanos = started.elapsed().as_nanos();
    // Retain actual failure bytes, never reconstruct them from a digest.
    let failure_stdout_prefix = if normal_return.is_none() {
        output
    } else {
        Vec::new()
    };
    GaussianPairwiseWorkerAttemptV1 {
        observation: facts,
        result,
        normal_return,
        cell_binding: None,
        failure_stdout_prefix,
    }
}
