//! Actual process pins for in-process Unix issuer fixtures.
//!
//! Every caller serves its issuer listener in this test process. A child issuer
//! must instead bind that child's /proc identity, as final_use_process.rs does.

#[derive(serde::Serialize)]
pub(crate) struct ObservedIssuerProcessIdentity {
    pub executable_sha256: String,
    pub cgroup_sha256: String,
    pub boot_id_sha256: String,
}

#[cfg(target_os = "linux")]
pub(crate) fn current_issuer_identity() -> std::io::Result<Option<ObservedIssuerProcessIdentity>> {
    use sha2::Digest;
    use sha2::Sha256;
    use std::io::Read;

    const MAX_EXECUTABLE_BYTES: u64 = 512 * 1024 * 1024;
    let mut executable = std::fs::File::open("/proc/self/exe")?;
    let metadata = executable.metadata()?;
    if !metadata.is_file() || metadata.len() > MAX_EXECUTABLE_BYTES {
        return Err(std::io::Error::other(
            "fixture issuer executable exceeds the production bound",
        ));
    }
    let mut digest = Sha256::new();
    let mut total = 0_u64;
    let mut buffer = [0_u8; 64 * 1024];
    loop {
        let count = executable.read(&mut buffer)?;
        if count == 0 {
            break;
        }
        total = total
            .checked_add(u64::try_from(count).map_err(std::io::Error::other)?)
            .ok_or_else(|| std::io::Error::other("fixture issuer length overflow"))?;
        if total > MAX_EXECUTABLE_BYTES {
            return Err(std::io::Error::other(
                "fixture issuer executable exceeds the production bound",
            ));
        }
        digest.update(&buffer[..count]);
    }
    let cgroup = bounded_identity_text("/proc/self/cgroup", 64 * 1024)?;
    let boot_id = bounded_identity_text("/proc/sys/kernel/random/boot_id", 256)?;
    Ok(Some(ObservedIssuerProcessIdentity {
        executable_sha256: format!("{:x}", digest.finalize()),
        cgroup_sha256: format!("{:x}", Sha256::digest(cgroup.trim_ascii_end())),
        boot_id_sha256: format!("{:x}", Sha256::digest(boot_id.trim_ascii_end())),
    }))
}

#[cfg(target_os = "linux")]
fn bounded_identity_text(path: &str, maximum: u64) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    let mut bytes = Vec::new();
    std::fs::File::open(path)?
        .take(maximum + 1)
        .read_to_end(&mut bytes)?;
    if u64::try_from(bytes.len()).map_err(std::io::Error::other)? > maximum {
        return Err(std::io::Error::other(
            "fixture process identity exceeds the production bound",
        ));
    }
    Ok(bytes)
}

#[cfg(not(target_os = "linux"))]
pub(crate) fn current_issuer_identity() -> std::io::Result<Option<ObservedIssuerProcessIdentity>> {
    Ok(None)
}
