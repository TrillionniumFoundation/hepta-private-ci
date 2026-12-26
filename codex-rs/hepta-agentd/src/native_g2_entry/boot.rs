//! Read kernel discovery without treating copied bytes as an authority grant.

use codex_hepta_hos2_io::Hos2ProcessFile;
use std::fs::OpenOptions;
use std::io;
use std::os::fd::AsRawFd;
use std::os::unix::fs::OpenOptionsExt;

const AUX_HEPTA_BOOT: libc::c_ulong = 240;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Role {
    Root,
    Manager,
    Workload,
    Recovery,
}

pub(super) struct Boot {
    pub(super) page: [u8; 4096],
    pub(super) role: Role,
    pub(super) pids: [u32; 3],
    _initial_image: NativeInitialImage,
}

// Private construction records the caller's explicit unsafe initial-image
// premise. Neither copied discovery bytes nor a successful query proves it.
struct NativeInitialImage;

/// A native device acquired under both the HOS2 pointer ABI and the original
/// bounded launcher-query ABI. There is no safe arbitrary-File constructor.
pub(super) struct NativeControl {
    process: Hos2ProcessFile,
}

impl NativeControl {
    pub(super) fn into_process_file(self) -> Hos2ProcessFile {
        self.process
    }
}

impl AsRawFd for NativeControl {
    fn as_raw_fd(&self) -> std::os::fd::RawFd {
        self.process.as_raw_fd()
    }
}

impl Boot {
    /// Read discovery only after the original loader's memory premise is known.
    ///
    /// # Safety
    /// The caller must establish that a nonzero AT_HEPTA_BOOT value denotes the
    /// original loader's initialized, readable, immutable 4096-byte mapping for
    /// this initial process and remains valid for this read. Alignment, copied
    /// magic/version bytes, PID/UID and QueryAbi cannot establish memory safety.
    pub(super) unsafe fn read_from_native_loader() -> io::Result<Self> {
        // SAFETY: getauxval reads the current process's initial auxiliary vector.
        let address = unsafe { libc::getauxval(AUX_HEPTA_BOOT) } as usize;
        if address == 0
            || !address.is_multiple_of(4096)
            || address.checked_add(4096).is_none_or(|end| end > (1 << 47))
        {
            return Err(invalid("native sealed bootstrap page is absent"));
        }
        let mut page = [0_u8; 4096];
        // SAFETY: AT_HEPTA_BOOT is the original loader's read-only, page-aligned
        // 4096-byte mapping in this trusted initial image. No external address is
        // accepted. This is the caller's unsafe loader premise, independent of
        // the later protocol and process-role checks.
        page.copy_from_slice(unsafe { std::slice::from_raw_parts(address as *const u8, 4096) });
        if &page[..8] != b"HOS2BOOT"
            || word(&page, 8) != 3
            || word(&page, 24) != 200
            || word(&page, 192) != 1
            || page[200..].iter().any(|byte| *byte != 0)
            || word(&page, 168) != 50_000_000
            || word(&page, 176) != 100_000_000
            || word(&page, 184) != 300_000_000_000
        {
            return Err(invalid(
                "native initial bootstrap differs from original G2 profile",
            ));
        }
        let role = match word(&page, 16) {
            4 => Role::Root,
            1 => Role::Manager,
            2 => Role::Workload,
            3 => Role::Recovery,
            _ => return Err(invalid("unknown initial G2 role")),
        };
        let mut pids = [0_u32; 3];
        for (index, pid) in pids.iter_mut().enumerate() {
            *pid = u32::try_from(word(&page, 144 + index * 8))
                .map_err(|_| invalid("role PID out of range"))?;
            if *pid < 2 || *pid > i32::MAX as u32 {
                return Err(invalid("role PID out of range"));
            }
        }
        if pids[0] == pids[1] || pids[0] == pids[2] || pids[1] == pids[2] {
            return Err(invalid("native role PIDs alias"));
        }
        let expected = match role {
            Role::Root => 1,
            Role::Manager => pids[0],
            Role::Workload => pids[1],
            Role::Recovery => pids[2],
        };
        // SAFETY: these functions read actual process identity only.
        if std::process::id() != expected
            || (role != Role::Root && unsafe { libc::getppid() } != 1)
            || (role == Role::Workload && unsafe { libc::geteuid() } != 60002)
            || (role != Role::Workload && unsafe { libc::geteuid() } != 0)
        {
            return Err(invalid("bootstrap does not belong to this actual process"));
        }
        Ok(Self {
            page,
            role,
            pids,
            _initial_image: NativeInitialImage,
        })
    }

    /// Acquire the actual device before the original credential drop.
    ///
    /// # Safety
    /// The caller must independently establish that this fixed native device
    /// implements every memory-safety premise of Hos2ProcessFile's constructor.
    /// It must also implement opcode 0xc0804803 as a synchronous bounded access
    /// to the supplied initialized 128-byte launcher buffer, retaining no
    /// pointer after any return (including errors). The trusted device binding
    /// must remain valid for this open and descriptor lifetime. Bootstrap data,
    /// UID, path spelling and a query response are not evidence of these ABIs.
    pub(super) unsafe fn open_native_control(&self) -> io::Result<NativeControl> {
        if self.role == Role::Workload {
            return Err(invalid("workload cannot open management control"));
        }
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC)
            .open("/dev/hepta-control")?;
        // SAFETY: the caller established the exact native descriptor ABI above,
        // before any pointer-bearing query. This move keeps the same File.
        let process = unsafe { Hos2ProcessFile::from_native_process_file(file) };
        Ok(NativeControl { process })
    }

    pub(super) fn authenticate_root(&self, control: &NativeControl) -> io::Result<()> {
        if self.role != Role::Root || self.page[32..96].iter().any(|byte| *byte != 0) {
            return Err(invalid("Root has no native management/history slots"));
        }
        let mut query = [0_u8; 128];
        query[..8].copy_from_slice(b"HOS2LAUN");
        query[8..16].copy_from_slice(&1_u64.to_le_bytes());
        // SAFETY: the fixed original launcher ioctl synchronously reads and
        // writes this live 128-byte buffer under NativeControl's acquisition
        // contract. The kernel authenticates this exact
        // Root ProcessImageKey; copied bootstrap/UID/argv do not grant access.
        if unsafe {
            libc::ioctl(
                control.as_raw_fd(),
                0xc080_4803_u32 as _,
                query.as_mut_ptr(),
            )
        } != 0
        {
            return Err(io::Error::last_os_error());
        }
        let word = |offset| {
            let mut value = [0_u8; 8];
            value.copy_from_slice(&query[offset..offset + 8]);
            u64::from_le_bytes(value)
        };
        if &query[..8] != b"HOS2LRES"
            || word(8) != 1
            || word(16) != 1
            || word(24) != 0
            || word(32) != 1
            || word(40) != u64::from(self.pids[1])
            || word(48) != u64::from(self.pids[0])
            || word(56) != u64::from(self.pids[2])
            || word(64) != 0
            || word(72) != 0
            || query[80..96] != self.page[112..128]
            || query[96..112] != self.page[128..144]
            || query[112..].iter().any(|byte| *byte != 0)
        {
            return Err(invalid(
                "actual initial Root launcher receipt differs from native discovery",
            ));
        }
        Ok(())
    }
}

fn word(page: &[u8; 4096], offset: usize) -> u64 {
    let mut value = [0_u8; 8];
    value.copy_from_slice(&page[offset..offset + 8]);
    u64::from_le_bytes(value)
}

fn invalid(message: &str) -> io::Error {
    io::Error::other(message)
}
