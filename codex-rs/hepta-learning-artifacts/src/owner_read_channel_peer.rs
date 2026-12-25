//! Physical role checks around the existing pidfd-pinned channel.
//! A peer's executable is not readable across arbitrary UIDs without ptrace
//! permission. Only the local image is inspected; no capability is added.

use std::fs::File;
use std::io::Read;
use std::os::fd::OwnedFd;
use std::os::unix::fs::MetadataExt;

use codex_hepta_types::Digest32;
use rustix::event::PollFd;
use rustix::event::PollFlags;
use rustix::event::Timespec;

use super::ArtifactOwnerReadErrorV1 as Error;
use super::ArtifactReadLocalProgramV1;
use super::ArtifactReadProcessV1;

const MAX_PROGRAM_BYTES: u64 = 1 << 30;
const MAX_STATUS_BYTES: u64 = 64 * 1024;

#[derive(Clone, Copy, Eq, PartialEq)]
struct ImageIdentity {
    device: u64,
    inode: u64,
    length: u64,
    uid: u32,
    gid: u32,
    mode: u32,
    modified: (i64, i64),
    changed: (i64, i64),
}
impl From<std::fs::Metadata> for ImageIdentity {
    fn from(value: std::fs::Metadata) -> Self {
        Self {
            device: value.dev(),
            inode: value.ino(),
            length: value.len(),
            uid: value.uid(),
            gid: value.gid(),
            mode: value.mode(),
            modified: (value.mtime(), value.mtime_nsec()),
            changed: (value.ctime(), value.ctime_nsec()),
        }
    }
}

struct LocalImage {
    program: ArtifactReadLocalProgramV1,
    file: File,
    identity: ImageIdentity,
}

pub(super) struct ProcessGuard {
    expected: ArtifactReadProcessV1,
    image: Option<LocalImage>,
    pidfd: Option<OwnedFd>,
}

impl ProcessGuard {
    pub(super) fn local(
        expected: ArtifactReadProcessV1,
        program: ArtifactReadLocalProgramV1,
    ) -> Result<Self, Error> {
        if expected.pid != std::process::id()
            || !program.program.is_absolute()
            || program.program_digest.is_zero()
            || program.program_bytes == 0
            || program.program_bytes > MAX_PROGRAM_BYTES
            || program.program.canonicalize()? != program.program
        {
            return Err(Error::PeerDenied);
        }
        require_status(&expected)?;
        let path = "/proc/self/exe";
        if std::fs::read_link(path)? != program.program {
            return Err(Error::PeerDenied);
        }
        let mut file = File::open(path)?;
        let before = file.metadata()?;
        if !before.is_file()
            || before.len() != program.program_bytes
            || before.uid() != 0
            || before.mode() & 0o022 != 0
        {
            return Err(Error::PeerDenied);
        }
        let identity = ImageIdentity::from(before);
        let digest = Digest32::of_reader(&mut file, program.program_bytes)?;
        if digest != program.program_digest || ImageIdentity::from(file.metadata()?) != identity {
            return Err(Error::PeerDenied);
        }
        let guard = Self {
            expected,
            image: Some(LocalImage {
                program,
                file,
                identity,
            }),
            pidfd: None,
        };
        guard.check()?;
        Ok(guard)
    }

    pub(super) fn peer(expected: ArtifactReadProcessV1, pidfd: OwnedFd) -> Result<Self, Error> {
        if expected.pid == 0 || expected.pid > i32::MAX as u32 {
            return Err(Error::PeerDenied);
        }
        let guard = Self {
            expected,
            image: None,
            pidfd: Some(pidfd),
        };
        guard.check()?;
        Ok(guard)
    }

    pub(super) fn check(&self) -> Result<(), Error> {
        if let Some(pidfd) = &self.pidfd {
            let mut descriptors = [PollFd::new(pidfd, PollFlags::IN)];
            match rustix::event::poll(&mut descriptors, Some(&Timespec::default())) {
                Ok(_) if descriptors[0].revents().is_empty() => {}
                Ok(_) | Err(_) => return Err(Error::PeerDenied),
            }
        }
        require_status(&self.expected)?;
        if let Some(image) = &self.image
            && (std::fs::read_link("/proc/self/exe")? != image.program.program
                || ImageIdentity::from(std::fs::metadata("/proc/self/exe")?) != image.identity
                || ImageIdentity::from(image.file.metadata()?) != image.identity)
        {
            return Err(Error::PeerDenied);
        }
        Ok(())
    }
}

fn require_status(expected: &ArtifactReadProcessV1) -> Result<(), Error> {
    let path = format!("/proc/{}/status", expected.pid);
    let mut status = String::new();
    File::open(path)?
        .take(MAX_STATUS_BYTES + 1)
        .read_to_string(&mut status)?;
    if status.len() as u64 > MAX_STATUS_BYTES {
        return Err(Error::Capacity);
    }
    let field = |label: &str| {
        let mut values = status.lines().filter_map(|line| line.strip_prefix(label));
        let value = values.next().ok_or(Error::PeerDenied)?;
        if values.next().is_some() {
            return Err(Error::PeerDenied);
        }
        Ok(value.trim())
    };
    for (label, expected) in [("Uid:", expected.uid), ("Gid:", expected.gid)] {
        let values = field(label)?
            .split_whitespace()
            .map(str::parse::<u32>)
            .collect::<Result<Vec<_>, _>>()
            .map_err(|_| Error::PeerDenied)?;
        if values != [expected; 4] {
            return Err(Error::PeerDenied);
        }
    }
    if field("NoNewPrivs:")? != "1"
        || u64::from_str_radix(field("CapEff:")?, /*radix*/ 16).map_err(|_| Error::PeerDenied)? != 0
        || u64::from_str_radix(field("CapPrm:")?, /*radix*/ 16).map_err(|_| Error::PeerDenied)? != 0
        || field("Groups:")?
            .split_whitespace()
            .any(|group| group.parse::<u32>() != Ok(expected.gid))
    {
        return Err(Error::PeerDenied);
    }
    Ok(())
}
