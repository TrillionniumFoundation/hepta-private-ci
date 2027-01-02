//! Bounded descriptor reads and acknowledged atomic exit publication.
use super::DurableProcessExitWitness;
use super::PROCESS_EXIT_WITNESS_FILE;
use super::ProcessExitWitnessError;
use std::fs::Metadata;
use std::fs::OpenOptions;
use std::io::ErrorKind;
use std::io::Read;
use std::path::Path;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
const MAX_PROCESS_EXIT_WITNESS_BYTES: usize = 16_384;
static TEMP_SEQUENCE: AtomicU64 = AtomicU64::new(1);
pub(crate) fn read(
    run_root: &Path,
) -> Result<Option<DurableProcessExitWitness>, ProcessExitWitnessError> {
    let path = run_root.join(PROCESS_EXIT_WITNESS_FILE);
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC);
    }
    let mut file = match options.open(&path) {
        Ok(file) => file,
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error.into()),
    };
    let opened = file.metadata()?;
    validate_metadata(&opened)?;
    let named = std::fs::symlink_metadata(&path)?;
    validate_metadata(&named)?;
    same_file(&opened, &named)?;
    let mut bytes = Vec::new();
    (&mut file)
        .take((MAX_PROCESS_EXIT_WITNESS_BYTES + 1) as u64)
        .read_to_end(&mut bytes)?;
    if bytes.len() > MAX_PROCESS_EXIT_WITNESS_BYTES {
        return Err(ProcessExitWitnessError::Invalid(
            "process exit witness exceeds its file bound".to_string(),
        ));
    }
    let after = file.metadata()?;
    let named_after = std::fs::symlink_metadata(&path)?;
    validate_metadata(&after)?;
    validate_metadata(&named_after)?;
    same_file(&opened, &after)?;
    same_file(&opened, &named_after)?;
    if bytes.len() as u64 != after.len() {
        return Err(ProcessExitWitnessError::Invalid(
            "process exit witness changed while being read".to_string(),
        ));
    }
    let value: DurableProcessExitWitness = serde_json::from_slice(&bytes)?;
    value.validate()?;
    Ok(Some(value))
}

pub(super) fn write_record(
    run_root: &Path,
    value: &DurableProcessExitWitness,
) -> Result<(), ProcessExitWitnessError> {
    value.validate()?;
    let mut bytes = serde_json::to_vec(value)?;
    bytes.push(b'\n');
    if bytes.len() > MAX_PROCESS_EXIT_WITNESS_BYTES {
        return Err(ProcessExitWitnessError::Invalid(
            "process exit witness exceeds its file bound".to_string(),
        ));
    }
    std::fs::create_dir_all(run_root)?;
    let sequence = TEMP_SEQUENCE.fetch_add(1, Ordering::Relaxed);
    let staging = run_root.join(format!(
        ".{PROCESS_EXIT_WITNESS_FILE}.{}.{sequence}.tmp",
        std::process::id()
    ));
    // A visible record cannot acknowledge an earlier failed directory sync.
    crate::durable_publish::write_atomic(
        &staging,
        &run_root.join(PROCESS_EXIT_WITNESS_FILE),
        &bytes,
        "process_exit_witness",
    )?;
    Ok(())
}
fn validate_metadata(metadata: &Metadata) -> Result<(), ProcessExitWitnessError> {
    if !metadata.file_type().is_file()
        || metadata.file_type().is_symlink()
        || metadata.len() > MAX_PROCESS_EXIT_WITNESS_BYTES as u64
    {
        return Err(ProcessExitWitnessError::Invalid(
            "process exit witness is not a bounded regular file".to_string(),
        ));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        // SAFETY: geteuid has no arguments and no memory-safety preconditions.
        let owner = unsafe { libc::geteuid() };
        if metadata.uid() != owner || metadata.nlink() != 1 || metadata.mode() & 0o022 != 0 {
            return Err(ProcessExitWitnessError::Invalid(
                "process exit witness ownership, links, or permissions are unsafe".to_string(),
            ));
        }
    }
    Ok(())
}

fn same_file(before: &Metadata, after: &Metadata) -> Result<(), ProcessExitWitnessError> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if before.dev() != after.dev()
            || before.ino() != after.ino()
            || before.mtime() != after.mtime()
            || before.mtime_nsec() != after.mtime_nsec()
            || before.ctime() != after.ctime()
            || before.ctime_nsec() != after.ctime_nsec()
        {
            return Err(ProcessExitWitnessError::Invalid(
                "process exit witness identity changed during open/read".to_string(),
            ));
        }
    }
    if before.len() != after.len() || before.modified()? != after.modified()? {
        return Err(ProcessExitWitnessError::Invalid(
            "process exit witness changed during open/read".to_string(),
        ));
    }
    Ok(())
}
