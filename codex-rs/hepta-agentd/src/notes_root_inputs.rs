//! Finite Notes selection over explicit inherited Root capabilities.
//! Ordinary arguments remain byte-for-byte intact when this profile is absent.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::ffi::OsString;
use std::os::fd::FromRawFd;
use std::os::fd::OwnedFd;
use std::os::unix::net::UnixDatagram;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;

use crate::AgentdError;

const FLAGS: [&str; 8] = [
    "--root-production-profile",
    "--root-production-handoff-fd",
    "--root-production-uid",
    "--root-production-gid",
    "--root-production-control-fd",
    "--notes-production-handoff-fd",
    "--notes-objective-profile-digest",
    "--root-production-lifetime-ms",
];

const RECOVERY_FLAGS: [&str; 2] = [
    "--evidence-recovery-frontier-file",
    "--evidence-recovery-frontier-trust-file",
];

const ADMISSION_FLAGS: [&str; 3] = [
    "--authbus-trust-file",
    "--authbus-checkpoint-file",
    "--objective-profile-file",
];

pub(super) struct LaunchInputs {
    pub(super) handoff: UnixDatagram,
    pub(super) uid: u32,
    pub(super) gid: u32,
    pub(super) control: OwnedFd,
    pub(super) notes: UnixDatagram,
    pub(super) profile_digest: Digest32,
    pub(super) deadline: Instant,
    pub(super) session_end: Instant,
}

/// All profile, role, timing and distinct-number checks precede FD adoption.
/// A partial selection never falls back to the ordinary Full daemon.
pub(super) fn parse(
    arguments: Vec<OsString>,
) -> Result<(Option<LaunchInputs>, Vec<OsString>), AgentdError> {
    if !arguments
        .iter()
        .step_by(2)
        .any(|flag| flag.to_str().is_some_and(|flag| FLAGS.contains(&flag)))
    {
        return Ok((None, arguments));
    }
    let mut selected = BTreeMap::new();
    let mut ordinary = Vec::new();
    let mut arguments = arguments.into_iter();
    while let Some(flag) = arguments.next() {
        let value = arguments
            .next()
            .ok_or_else(|| invalid("Agentd arguments require a value"))?;
        match flag.to_str().filter(|flag| FLAGS.contains(flag)) {
            Some(name) => {
                if selected.insert(name.to_string(), value).is_some() {
                    return Err(invalid("duplicate original Notes launch flag"));
                }
            }
            None => ordinary.extend([flag, value]),
        }
    }
    if selected
        .remove("--root-production-profile")
        .and_then(|value| value.into_string().ok())
        .as_deref()
        != Some("notes-organ-v1")
    {
        return Err(invalid(
            "finite Notes requires explicit --root-production-profile notes-organ-v1",
        ));
    }
    let mut admission = BTreeSet::new();
    for pair in ordinary.as_chunks::<2>().0 {
        let flag = pair[0]
            .to_str()
            .filter(|flag| ADMISSION_FLAGS.contains(flag) || RECOVERY_FLAGS.contains(flag))
            .ok_or_else(|| {
                invalid("finite Notes admits only its admission and recovery trust files")
            })?;
        if pair[1].is_empty() || !admission.insert(flag.to_owned()) {
            return Err(invalid(
                "finite Notes admission files must be present exactly once",
            ));
        }
    }
    if ADMISSION_FLAGS
        .iter()
        .any(|flag| !admission.contains(*flag))
    {
        return Err(invalid(
            "finite Notes requires AuthBus trust, external checkpoint and Objective profile",
        ));
    }
    if admission.contains(RECOVERY_FLAGS[0]) != admission.contains(RECOVERY_FLAGS[1]) {
        return Err(invalid(
            "finite Notes evidence recovery frontier and trust must be supplied together",
        ));
    }
    let mut take = |name: &str| {
        selected
            .remove(name)
            .ok_or_else(|| invalid(format!("missing {name} for finite Notes launch")))
    };
    let handoff = descriptor_number(take("--root-production-handoff-fd")?)?;
    let uid = number::<u32>(take("--root-production-uid")?, "original owner UID")?;
    let gid = number::<u32>(take("--root-production-gid")?, "original owner GID")?;
    if matches!(uid, 0 | u32::MAX) || matches!(gid, 0 | u32::MAX) {
        return Err(invalid(
            "finite Notes requires a dedicated non-Root UID/GID",
        ));
    }
    let control = descriptor_number(take("--root-production-control-fd")?)?;
    let notes = descriptor_number(take("--notes-production-handoff-fd")?)?;
    let profile_digest = take("--notes-objective-profile-digest")?
        .into_string()
        .map_err(|_| invalid("Notes profile digest must be UTF-8"))?
        .parse::<Digest32>()
        .map_err(|error| invalid(format!("invalid Notes profile digest: {error}")))?;
    if profile_digest.is_zero() {
        return Err(invalid("original Notes profile digest must be nonzero"));
    }
    let lifetime = selected
        .remove("--root-production-lifetime-ms")
        .map(|value| number::<u64>(value, "original Root lifetime"))
        .transpose()?
        .unwrap_or(300_000);
    if lifetime == 0 || lifetime > 300_000 {
        return Err(invalid("original Root lifetime exceeds its bound"));
    }
    if !selected.is_empty() {
        return Err(invalid("finite Notes contains incompatible launch inputs"));
    }
    let numbers = [handoff, control, notes];
    if numbers.into_iter().collect::<BTreeSet<_>>().len() != numbers.len() {
        return Err(invalid("original Notes descriptors must be distinct"));
    }
    let now = Instant::now();
    let deadline = now + Duration::from_secs(30);
    let session_end = now
        .checked_add(Duration::from_millis(lifetime))
        .ok_or_else(|| invalid("original Root session deadline overflow"))?;
    // Adoption happens before Config opens any file, while the caller still
    // has one thread. CLOEXEC excludes these rights from helper re-execs.
    let handoff = UnixDatagram::from(take_descriptor(handoff)?);
    let control = take_descriptor(control)?;
    let notes = UnixDatagram::from(take_descriptor(notes)?);
    Ok((
        Some(LaunchInputs {
            handoff,
            uid,
            gid,
            control,
            notes,
            profile_digest,
            deadline,
            session_end,
        }),
        ordinary,
    ))
}

fn descriptor_number(value: OsString) -> Result<i32, AgentdError> {
    let value = number::<i32>(value, "original descriptor")?;
    if value < 3 {
        return Err(invalid("standard streams are not Notes capabilities"));
    }
    Ok(value)
}

fn number<T: std::str::FromStr>(value: OsString, label: &str) -> Result<T, AgentdError> {
    value
        .to_str()
        .and_then(|value| value.parse().ok())
        .ok_or_else(|| invalid(format!("invalid {label}")))
}

fn take_descriptor(number: i32) -> Result<OwnedFd, AgentdError> {
    // SAFETY: the sole-threaded trusted launch transfers each distinct live
    // inherited FD once. F_GETFD/F_SETFD inspect and narrow inheritance only.
    let flags = unsafe { libc::fcntl(number, libc::F_GETFD) };
    if flags < 0 {
        return Err(std::io::Error::last_os_error().into());
    }
    // SAFETY: the same inherited descriptor remains held before adoption.
    if unsafe { libc::fcntl(number, libc::F_SETFD, flags | libc::FD_CLOEXEC) } != 0 {
        return Err(std::io::Error::last_os_error().into());
    }
    // SAFETY: duplicate numbers and standard streams were rejected first.
    Ok(unsafe { OwnedFd::from_raw_fd(number) })
}

fn invalid(message: impl Into<String>) -> AgentdError {
    AgentdError::Invalid(message.into())
}

#[cfg(test)]
#[path = "notes_root_inputs_tests.rs"]
mod tests;
