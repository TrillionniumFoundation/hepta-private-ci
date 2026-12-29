//! Single-link file admission and create-only output with fixed, prepaid bounds.
//! Cooperative checkpoints do not make an individual filesystem call interruptible.

use super::MAX_FILE_BYTES;
use super::OutputPin;
use super::Run;
use super::TaskCaptureRunErrorV1;
use super::TaskCaptureRunRequestV1;
use codex_hepta_types::Digest32;
use std::fs;
use std::fs::File;
use std::fs::Metadata;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;

fn failure(stage: &'static str, error: std::io::Error) -> TaskCaptureRunErrorV1 {
    TaskCaptureRunErrorV1::Io(stage, error.kind())
}

#[cfg(unix)]
fn identity(value: &Metadata) -> (u64, u64, u64, u32, u64, i64, i64, i64, i64) {
    use std::os::unix::fs::MetadataExt;
    (
        value.dev(),
        value.ino(),
        value.nlink(),
        value.mode(),
        value.len(),
        value.mtime(),
        value.mtime_nsec(),
        value.ctime(),
        value.ctime_nsec(),
    )
}
#[cfg(unix)]
fn regular(value: &Metadata) -> bool {
    use std::os::unix::fs::MetadataExt;
    value.is_file() && value.nlink() == 1
}
#[cfg(not(unix))]
fn regular(_: &Metadata) -> bool {
    false
}
#[cfg(not(unix))]
fn identity(_: &Metadata) -> () {}

pub(super) fn create_output(
    run: &mut Run,
    request: &TaskCaptureRunRequestV1,
) -> Result<(), TaskCaptureRunErrorV1> {
    if !cfg!(unix) {
        return Err(TaskCaptureRunErrorV1::Platform);
    }
    run.checkpoint()?;
    fs::create_dir(&request.output_directory)
        .map_err(|error| failure("create-output-directory", error))?;
    run.output_ready = true;
    run.checkpoint()
}

pub(super) fn read_input(
    run: &mut Run,
    path: &Path,
    expected: Digest32,
) -> Result<Vec<u8>, TaskCaptureRunErrorV1> {
    use TaskCaptureRunErrorV1 as Failure;
    run.charge(1024)?;
    let before = fs::symlink_metadata(path).map_err(|error| failure("input-metadata", error))?;
    if !regular(&before) || before.len() == 0 || before.len() > MAX_FILE_BYTES as u64 {
        return Err(Failure::Bounds);
    }
    let length = before.len() as usize;
    run.charge(32 * length as u64)?;
    let mut file = File::open(path).map_err(|error| failure("open-input", error))?;
    let opened = file
        .metadata()
        .map_err(|error| failure("opened-input-metadata", error))?;
    if identity(&before) != identity(&opened) {
        return Err(Failure::Binding);
    }
    let mut bytes = vec![0_u8; length];
    let mut offset = 0;
    while offset < length {
        run.checkpoint()?;
        let end = length.min(offset + 8192);
        let count = file
            .read(&mut bytes[offset..end])
            .map_err(|error| failure("read-input", error))?;
        run.input_bytes_read += count as u64;
        if count == 0 {
            return Err(Failure::Binding);
        }
        offset += count;
    }
    let mut extra = [0_u8; 1];
    let count = file
        .read(&mut extra)
        .map_err(|error| failure("input-eof", error))?;
    run.input_bytes_read += count as u64;
    if count != 0 {
        return Err(Failure::Binding);
    }
    let after = file
        .metadata()
        .map_err(|error| failure("final-input-metadata", error))?;
    let named =
        fs::symlink_metadata(path).map_err(|error| failure("named-input-metadata", error))?;
    if identity(&before) != identity(&after)
        || identity(&before) != identity(&named)
        || !regular(&named)
        || Digest32::of_bytes(&bytes) != expected
    {
        return Err(Failure::Binding);
    }
    run.checkpoint()?;
    Ok(bytes)
}

/// This is finalization of work paid before input. It may retain a failure
/// report after the account has rejected later scientific admissions.
pub(super) fn write_output(
    run: &mut Run,
    request: &TaskCaptureRunRequestV1,
    name: &'static str,
    bytes: &[u8],
) -> Result<Digest32, TaskCaptureRunErrorV1> {
    use TaskCaptureRunErrorV1 as Failure;
    if !run.output_ready
        || !run.output_reserved
        || bytes.len() > MAX_FILE_BYTES
        || name.is_empty()
        || name.contains('/')
        || name.contains('\\')
        || name == ".."
    {
        return Err(Failure::Bounds);
    }
    let total = run
        .output_total
        .checked_add(bytes.len())
        .ok_or(Failure::Bounds)?;
    // Leave a bounded 4 KiB allowance for the final stdout receipt.
    if total > MAX_FILE_BYTES - 4096 {
        return Err(Failure::Bounds);
    }
    run.output_total = total;
    let digest = Digest32::of_bytes(bytes);
    let index = run.outputs.len();
    run.outputs.push(OutputPin {
        name,
        bytes: bytes.len(),
        digest,
        written: 0,
        completed: false,
    });
    let path = request.output_directory.join(name);
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&path)
        .map_err(|error| failure("create-output-file", error))?;
    let initial = file
        .metadata()
        .map_err(|error| failure("output-metadata", error))?;
    if !regular(&initial) {
        return Err(Failure::Binding);
    }
    let mut offset = 0;
    while offset < bytes.len() {
        let end = bytes.len().min(offset + 8192);
        let count = file
            .write(&bytes[offset..end])
            .map_err(|error| failure("write-output", error))?;
        run.output_bytes_written += count as u64;
        run.outputs[index].written += count;
        if count == 0 {
            return Err(Failure::Io(
                "write-output-zero",
                std::io::ErrorKind::WriteZero,
            ));
        }
        offset += count;
    }
    file.flush()
        .map_err(|error| failure("flush-output", error))?;
    file.sync_all()
        .map_err(|error| failure("sync-output", error))?;
    let before_readback = file
        .metadata()
        .map_err(|error| failure("output-readback-metadata", error))?;
    if before_readback.len() != bytes.len() as u64 {
        return Err(Failure::Binding);
    }
    file.seek(SeekFrom::Start(0))
        .map_err(|error| failure("rewind-output", error))?;
    let mut readback = vec![0_u8; bytes.len()];
    file.read_exact(&mut readback)
        .map_err(|error| failure("readback-output", error))?;
    let mut extra = [0_u8; 1];
    if file
        .read(&mut extra)
        .map_err(|error| failure("output-eof", error))?
        != 0
    {
        return Err(Failure::Binding);
    }
    let after = file
        .metadata()
        .map_err(|error| failure("final-output-metadata", error))?;
    let named =
        fs::symlink_metadata(&path).map_err(|error| failure("named-output-metadata", error))?;
    if identity(&before_readback) != identity(&after)
        || identity(&after) != identity(&named)
        || !regular(&named)
        || readback != bytes
        || Digest32::of_bytes(&readback) != digest
    {
        return Err(Failure::Binding);
    }
    run.outputs[index].completed = true;
    Ok(digest)
}
