use crate::SupervisorError;

#[derive(Clone, Debug)]
pub(super) struct LocalFleetIdentityV2 {
    pub host_id: String,
    pub failure_domain_id: String,
    pub boot_id: String,
}

impl LocalFleetIdentityV2 {
    #[cfg(target_os = "linux")]
    pub(super) fn discover(
        configured: Option<(String, String)>,
    ) -> Result<Option<Self>, SupervisorError> {
        use sha2::Digest;
        use sha2::Sha256;
        let boot_id = read_identity("/proc/sys/kernel/random/boot_id")?;
        if boot_id.len() != 36
            || boot_id.bytes().enumerate().any(|(index, byte)| {
                if [8, 13, 18, 23].contains(&index) {
                    byte != b'-'
                } else {
                    !byte.is_ascii_digit() && !(b'a'..=b'f').contains(&byte)
                }
            })
        {
            return Err(invalid("invalid actual host boot UUID"));
        }
        let (host_id, failure_domain_id) = match configured {
            Some(names) => names,
            None => {
                let machine = read_identity("/etc/machine-id")?;
                if machine.len() != 32
                    || !machine
                        .bytes()
                        .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
                {
                    return Err(invalid("invalid actual machine identity"));
                }
                let digest = format!("{:x}", Sha256::digest(machine.as_bytes()));
                (format!("host-{digest}"), format!("local-{digest}"))
            }
        };
        if !valid_identity(&host_id) || !valid_identity(&failure_domain_id) {
            return Err(invalid("invalid configured host or failure-domain name"));
        }
        Ok(Some(Self {
            host_id,
            failure_domain_id,
            boot_id,
        }))
    }

    #[cfg(not(target_os = "linux"))]
    pub(super) fn discover(
        configured: Option<(String, String)>,
    ) -> Result<Option<Self>, SupervisorError> {
        if configured.is_some() {
            return Err(invalid(
                "configured capacity observation requires the Linux host observer",
            ));
        }
        Ok(None)
    }
}

#[cfg(target_os = "linux")]
fn read_identity(path: &str) -> Result<String, SupervisorError> {
    use std::io::Read;
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::OpenOptionsExt;
    let mut file = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK | libc::O_CLOEXEC)
        .open(path)?;
    let opened = file.metadata()?;
    if !opened.is_file() || opened.len() > 4096 {
        return Err(invalid("host identity must be a bounded regular file"));
    }
    let mut bytes = Vec::new();
    file.by_ref().take(4097).read_to_end(&mut bytes)?;
    let named = std::fs::symlink_metadata(path)?;
    if bytes.is_empty()
        || bytes.len() > 4096
        || named.dev() != opened.dev()
        || named.ino() != opened.ino()
    {
        return Err(invalid("host identity changed during bounded read"));
    }
    String::from_utf8(bytes)
        .map(|value| value.trim().to_owned())
        .map_err(|_| invalid("host identity is not UTF-8"))
}

fn valid_identity(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 128
        && value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"_-.:".contains(&byte))
}
fn invalid(message: &str) -> SupervisorError {
    SupervisorError::Invalid(message.into())
}
