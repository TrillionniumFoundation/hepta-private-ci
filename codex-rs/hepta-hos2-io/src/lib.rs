//! Explicit Linux HOS2 ABI ownership and fixed ReadUsage syscall boundary.
//!
//! Arbitrary files cannot enter this API through a safe constructor. The native
//! acquisition boundary must first establish the documented ABI premise. This
//! type grants no role, slot, authority, native qualification or terminal fact.

#![cfg(target_os = "linux")]
#![deny(unsafe_op_in_unsafe_fn)]

use std::fs::File;
use std::io;
use std::os::fd::AsRawFd;
use std::os::fd::RawFd;

#[cfg(target_env = "musl")]
const HOS2_IOCTL: libc::c_int = libc::c_int::from_ne_bytes(0xc020_4802_u32.to_ne_bytes());
#[cfg(not(target_env = "musl"))]
const HOS2_IOCTL: libc::c_ulong = 0xc020_4802;

/// Retains one process file whose HOS2 pointer ABI was established at the
/// trusted native acquisition boundary. The private field cannot be replaced
/// through safe code. Protocol, bootstrap, role and namespace checks remain
/// the caller's separate responsibility before using the device.
pub struct Hos2ProcessFile {
    file: File,
}

impl Hos2ProcessFile {
    /// Take ownership after establishing the native HOS2 ABI safety premise.
    ///
    /// This constructor performs no ioctl or automatic ABI detection. A path,
    /// bootstrap page or successful QueryAbi payload alone is not that proof.
    ///
    /// # Safety
    ///
    /// The caller must know from the trusted native acquisition contract that
    /// this exact open file implements request 0xc020_4802 as the synchronous
    /// HOS2 ABI for this process. It must interpret the initialized 32-byte
    /// descriptor as little-endian input/output u64 addresses at offsets 0/8,
    /// u32 byte lengths at 16/20 and zero reserved bytes at 24..32. It may only
    /// read the stated input range, must never write that range, and may only
    /// write the stated output range. It must complete all buffer accesses and
    /// retain no pointer before every return, including errors and EINTR.
    ///
    /// That memory-safety contract must hold for every call, including
    /// concurrent calls and duplicate handles, for the entire retained open
    /// file lifetime. No safe operation on this file may change that premise.
    /// Ordinary files, arbitrary descriptors and untrusted interface claims
    /// do not satisfy this precondition. QueryAbi uses the same pointer ABI
    /// and therefore cannot be used to establish it by probing an unknown fd.
    pub unsafe fn from_native_process_file(file: File) -> Self {
        Self { file }
    }

    /// Duplicate the retained handle without reopening or inferring a new ABI.
    /// The duplicate refers to the same underlying open file and carries the
    /// same acquisition premise. No ioctl or protocol observation occurs.
    pub fn try_clone(&self) -> io::Result<Self> {
        self.file.try_clone().map(|file| Self { file })
    }

    /// Perform exactly one fixed ReadUsage exchange on this retained file.
    ///
    /// No error, including EINTR, is retried. This call does not close, clone,
    /// reopen or transfer the file. The returned frame is untrusted data, not
    /// authority or a CPU-policy non-entry proof; the owner must validate it.
    /// No input frame, ioctl number or callback can be supplied by the caller.
    pub fn read_usage(&self, observe_slot: u64, observe_generation: u64) -> io::Result<[u8; 128]> {
        let mut input = [0_u8; 64];
        input[..4].copy_from_slice(b"HOS2");
        input[4..6].copy_from_slice(&2_u16.to_le_bytes());
        input[8..10].copy_from_slice(&2_u16.to_le_bytes());
        input[12..16].copy_from_slice(&64_u32.to_le_bytes());
        input[24..32].copy_from_slice(&u64::MAX.to_le_bytes());
        input[40..48].copy_from_slice(&observe_slot.to_le_bytes());
        input[48..56].copy_from_slice(&observe_generation.to_le_bytes());

        let mut output = [0_u8; 128];
        let mut descriptor = [0_u8; 32];
        descriptor[..8].copy_from_slice(&(input.as_ptr() as u64).to_le_bytes());
        descriptor[8..16].copy_from_slice(&(output.as_mut_ptr() as u64).to_le_bytes());
        descriptor[16..20].copy_from_slice(&64_u32.to_le_bytes());
        descriptor[20..24].copy_from_slice(&128_u32.to_le_bytes());
        // SAFETY: the unsafe constructor establishes this exact file's
        // synchronous bounded-pointer HOS2 ABI, including all error returns.
        // All three buffers are initialized and remain alive for the call.
        // The input is read-only; the distinct output is exclusively borrowed.
        // Only their actual addresses and fixed lengths enter the descriptor.
        // The retained File owns the descriptor throughout this single call.
        let result =
            unsafe { libc::ioctl(self.file.as_raw_fd(), HOS2_IOCTL, descriptor.as_mut_ptr()) };
        if result != 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(output)
    }
}

impl AsRawFd for Hos2ProcessFile {
    fn as_raw_fd(&self) -> RawFd {
        self.file.as_raw_fd()
    }
}
