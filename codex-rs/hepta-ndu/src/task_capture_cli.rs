//! Separate versioned command mode on the existing MP1 research executable.

use super::TaskCaptureRunErrorV1;
use super::TaskCaptureRunRequestV1;
use super::failed;
use super::run_task_loss_capture_v1;
use std::ffi::OsString;
use std::io;
use std::io::Write;
use std::path::PathBuf;

pub(super) fn parse(
    arguments: impl IntoIterator<Item = OsString>,
) -> Result<TaskCaptureRunRequestV1, TaskCaptureRunErrorV1> {
    let values: Vec<_> = arguments.into_iter().take(6).collect();
    if values.len() != 5
        || values.iter().any(|value| {
            value
                .to_str()
                .is_none_or(|text| text.is_empty() || text.len() > 4096)
        })
    {
        return Err(TaskCaptureRunErrorV1::Arguments);
    }
    let digest = |index: usize| {
        let text = values[index]
            .to_str()
            .ok_or(TaskCaptureRunErrorV1::Arguments)?;
        if text.len() != 64
            || text
                .bytes()
                .any(|b| !b.is_ascii_digit() && !(b'a'..=b'f').contains(&b))
        {
            return Err(TaskCaptureRunErrorV1::Arguments);
        }
        text.parse().map_err(|_| TaskCaptureRunErrorV1::Arguments)
    };
    Ok(TaskCaptureRunRequestV1 {
        training_json: PathBuf::from(&values[0]),
        training_sha256: digest(1)?,
        validation_json: PathBuf::from(&values[2]),
        validation_sha256: digest(3)?,
        output_directory: PathBuf::from(&values[4]),
    })
}

/// Five positional arguments: train JSON, train SHA256, validation JSON,
/// validation SHA256, create-only output directory. No data-dependent options.
pub fn run_task_loss_capture_cli_v1(
    arguments: impl IntoIterator<Item = OsString>,
    mut output: impl Write,
) -> io::Result<()> {
    let receipt = match parse(arguments) {
        Ok(request) => run_task_loss_capture_v1(request),
        Err(error) => failed(error, None),
    };
    let line = receipt.json_line();
    if line.len() > 4096 {
        return Err(io::Error::other("capture receipt exceeded its fixed bound"));
    }
    output.write_all(line.as_bytes())?;
    output.flush()?;
    if receipt.completed {
        Ok(())
    } else {
        Err(io::Error::other(format!(
            "captured task-loss run failed: {:?}",
            receipt.first_error
        )))
    }
}
