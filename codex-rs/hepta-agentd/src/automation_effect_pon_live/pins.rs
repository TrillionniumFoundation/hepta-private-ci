//! Bounded startup pinning for the executable and existing private client key.
//! Key bytes are read only for public-identity checking and are never journaled.

use std::fs;
use std::io;
use std::io::Read;
use std::os::fd::AsRawFd;
use std::os::unix::fs::FileExt;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;

use codex_hepta_contracts::Sha256Digest;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

use super::invalid;
use crate::AgentdError;
use crate::automation_effect_pon::hex;

const MAX_EXECUTABLE_BYTES: u64 = 512 * 1024 * 1024;

#[derive(Clone, Copy, Debug, Serialize)]
pub(super) struct FileIdentity {
    device: u64,
    inode: u64,
}

#[derive(Debug)]
pub(super) struct FilePin {
    path: PathBuf,
    file: fs::File,
    metadata: fs::Metadata,
}

impl FilePin {
    fn open(path: &Path) -> Result<Self, AgentdError> {
        canonical(path)?;
        let file = rustix::fs::open(
            path,
            OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map(fs::File::from)
        .map_err(io::Error::from)?;
        let metadata = file.metadata()?;
        if !metadata.is_file() || metadata.nlink() != 1 {
            return Err(invalid(
                "native live pins require regular files with one link",
            ));
        }
        Ok(Self {
            path: path.to_path_buf(),
            file,
            metadata,
        })
    }

    pub(super) fn executable(path: &Path, expected: &Sha256Digest) -> Result<Self, AgentdError> {
        let mut pin = Self::open(path)?;
        if pin.metadata.mode() & 0o022 != 0
            || pin.metadata.mode() & 0o111 == 0
            || !(4..=MAX_EXECUTABLE_BYTES).contains(&pin.metadata.len())
        {
            return Err(invalid(
                "native live executable must be a pinned ELF without shared writes",
            ));
        }
        let mut prefix = [0; 4];
        pin.file.read_exact(&mut prefix)?;
        if prefix != *b"\x7fELF" {
            return Err(invalid("native live executable must be a real ELF"));
        }
        let mut hash = Sha256::new();
        hash.update(prefix);
        let mut buffer = [0; 65_536];
        let mut observed = 4_u64;
        loop {
            let count = pin.file.read(&mut buffer)?;
            if count == 0 {
                break;
            }
            observed += count as u64;
            if observed > MAX_EXECUTABLE_BYTES {
                return Err(invalid("native live executable exceeded its startup bound"));
            }
            hash.update(&buffer[..count]);
        }
        if observed != pin.metadata.len() || hex(&hash.finalize()) != expected.as_str() {
            return Err(invalid("native live executable differs from its exact pin"));
        }
        pin.check()?;
        Ok(pin)
    }

    pub(super) fn client_key(path: &Path, expected_public: &str) -> Result<Self, AgentdError> {
        let pin = Self::open(path)?;
        if pin.metadata.mode() & 0o077 != 0 || !(64..=65).contains(&pin.metadata.len()) {
            return Err(invalid(
                "native live client key must be a private bounded hex file",
            ));
        }
        let mut encoded = [0; 65];
        let count = pin.file.read_at(&mut encoded, 0)?;
        if count as u64 != pin.metadata.len() || (count == 65 && encoded[64] != b'\n') {
            return Err(invalid(
                "native live client key read changed or was incomplete",
            ));
        }
        let text = std::str::from_utf8(&encoded[..64])
            .map_err(|_| invalid("native live client key is not canonical hex"))?;
        let mut secret =
            hex32(text).ok_or_else(|| invalid("native live client key is not canonical hex"))?;
        let key = ed25519_dalek::SigningKey::from_bytes(&secret);
        let matches = hex(&key.verifying_key().to_bytes()) == expected_public;
        secret.fill(0);
        encoded.fill(0);
        if !matches {
            return Err(invalid(
                "native live client key differs from its public identity pin",
            ));
        }
        pin.check()?;
        Ok(pin)
    }

    pub(super) fn check(&self) -> Result<(), AgentdError> {
        canonical(&self.path)?;
        for current in [self.file.metadata()?, fs::symlink_metadata(&self.path)?] {
            let original = &self.metadata;
            if !current.is_file()
                || original.dev() != current.dev()
                || original.ino() != current.ino()
                || original.mode() != current.mode()
                || original.nlink() != current.nlink()
                || original.len() != current.len()
                || original.ctime() != current.ctime()
                || original.ctime_nsec() != current.ctime_nsec()
                || original.mtime() != current.mtime()
                || original.mtime_nsec() != current.mtime_nsec()
            {
                return Err(invalid("native live pinned file identity changed"));
            }
        }
        Ok(())
    }

    pub(super) fn identity(&self) -> FileIdentity {
        FileIdentity {
            device: self.metadata.dev(),
            inode: self.metadata.ino(),
        }
    }

    pub(super) fn command(&self) -> Command {
        Command::new(format!("/proc/self/fd/{}", self.file.as_raw_fd()))
    }
}

fn canonical(path: &Path) -> Result<(), AgentdError> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(invalid(
            "native live pin paths must be absolute, canonical and symlink-free",
        ));
    }
    Ok(())
}

pub(super) fn hex32(value: &str) -> Option<[u8; 32]> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return None;
    }
    let mut out = [0; 32];
    for (slot, pair) in out.iter_mut().zip(value.as_bytes().chunks_exact(2)) {
        let nibble = |byte: u8| {
            if byte <= b'9' {
                byte - b'0'
            } else {
                byte - b'a' + 10
            }
        };
        *slot = nibble(pair[0]) * 16 + nibble(pair[1]);
    }
    Some(out)
}
