//! Synchronous exact-read and write-all consumers of the HIA inherited-descriptor state machine.
//! Progress, short transfers and EINTR transitions remain inside HIA.
use std::fs::File;
use std::io;
use std::os::fd::AsRawFd;

const INIT: u32 = 0;
const ADVANCE: u32 = 1;
const READ: u32 = 0;
const WRITE: u32 = 1;
const ACTIVE: u32 = 1;
const COMPLETE: u32 = 2;
const EOF: u32 = 3;
const AGAIN: u32 = 4;
const ERROR: u32 = 6;
const ZERO_WRITE: u32 = 8;
const STATE_MAGIC: u64 = u64::from_le_bytes(*b"HIAFDS01");

unsafe extern "C" {
    fn codex_hia_fd_transfer(
        state: *mut u64,
        action: u32,
        mode: u32,
        fd: i32,
        buffer: *const u8,
        length: u64,
    ) -> u32;
}

fn invalid_state() -> io::Error {
    io::Error::new(
        io::ErrorKind::InvalidData,
        "HIA descriptor transfer returned an invalid state",
    )
}

fn check_state(state: &[u64; 10], status: u32, mode: u32, fd: i32, data: &[u8]) -> io::Result<()> {
    let length = data.len() as u64;
    if state[..6]
        != [
            STATE_MAGIC,
            1,
            u64::from(mode),
            u64::from(fd as u32),
            data.as_ptr() as u64,
            length,
        ]
        || state[6] > length
        || state[7] != u64::from(status)
        || state[9] != 0
    {
        return Err(invalid_state());
    }
    match status {
        COMPLETE if state[6] == length && state[8] == 0 => Ok(()),
        ACTIVE if state[6] < length && state[8] == 0 => Ok(()),
        EOF if mode == READ && state[6] < length && state[8] == 0 => Ok(()),
        ZERO_WRITE if mode == WRITE && state[6] < length && state[8] == 0 => Ok(()),
        AGAIN if state[6] < length && state[8] == 11 => Ok(()),
        ERROR
            if state[6] < length
                && (1..=4095).contains(&state[8])
                && state[8] != 4
                && state[8] != 11 =>
        {
            Ok(())
        }
        _ => Err(invalid_state()),
    }
}

/// Writes the complete slice at the file's existing offset.
///
/// The file remains borrowed and open throughout the operation. An error can
/// leave a successfully written prefix, as with std::io::Write::write_all.
/// WouldBlock is returned to the caller; this function does not poll or replay.
pub fn write_all(file: &mut File, contents: &[u8]) -> io::Result<()> {
    let fd = file.as_raw_fd();
    let mut state = [0u64; 10];
    let mut action = INIT;
    loop {
        // SAFETY: state is exclusive, aligned and disjoint from the immutable
        // slice. Both regions and the borrowed file stay alive for this call
        // sequence. This call uses WRITE mode, so native code cannot mutate
        // contents. The selected archive is checked by the strict FD profile.
        let status = unsafe {
            codex_hia_fd_transfer(
                state.as_mut_ptr(),
                action,
                WRITE,
                fd,
                contents.as_ptr(),
                contents.len() as u64,
            )
        };
        check_state(&state, status, WRITE, fd, contents)?;
        match status {
            COMPLETE => return Ok(()),
            ACTIVE => action = ADVANCE,
            ERROR | AGAIN => return Err(io::Error::from_raw_os_error(state[8] as i32)),
            ZERO_WRITE => {
                return Err(io::Error::new(
                    io::ErrorKind::WriteZero,
                    "failed to write whole buffer",
                ));
            }
            _ => return Err(invalid_state()),
        }
    }
}

/// Read the first available prefix from the file's existing offset.
///
/// This uses the existing HIA exact-transfer state machine but returns after
/// its first positive transfer, rather than driving a short read to completion.
/// HIA owns EINTR and errno decisions. EOF returns zero, WouldBlock returns to
/// the caller, and an empty slice returns zero without a descriptor syscall.
/// The file and exclusive buffer remain borrowed until the native call ends.
pub fn read(file: &mut File, contents: &mut [u8]) -> io::Result<usize> {
    let fd = file.as_raw_fd();
    let mut state = [0u64; 10];
    let mut action = INIT;
    loop {
        // SAFETY: state is exclusive, aligned and disjoint from the exclusive
        // buffer. The borrowed file stays open at the same descriptor. The
        // admitted FD entry performs at most one syscall per ADVANCE; a return
        // with positive progress has no pending operation before state is dropped.
        let status = unsafe {
            codex_hia_fd_transfer(
                state.as_mut_ptr(),
                action,
                READ,
                fd,
                contents.as_mut_ptr().cast_const(),
                contents.len() as u64,
            )
        };
        check_state(&state, status, READ, fd, contents)?;
        match status {
            COMPLETE | EOF => return Ok(state[6] as usize),
            ACTIVE if state[6] > 0 => return Ok(state[6] as usize),
            ACTIVE => action = ADVANCE,
            ERROR | AGAIN if state[6] == 0 => {
                return Err(io::Error::from_raw_os_error(state[8] as i32));
            }
            _ => return Err(invalid_state()),
        }
    }
}

/// Fill the mutable slice from the borrowed file's existing offset.
///
/// HIA owns progress, short reads and EINTR. EOF returns UnexpectedEof and
/// WouldBlock returns to the caller. A failure can leave a consumed prefix;
/// the operation never seeks, repairs the file or resubmits that prefix.
pub fn read_exact(file: &mut File, contents: &mut [u8]) -> io::Result<()> {
    let fd = file.as_raw_fd();
    let mut state = [0u64; 10];
    let mut action = INIT;
    loop {
        // SAFETY: state is exclusive, aligned and disjoint from the exclusive
        // mutable slice. The borrowed file and both regions remain alive for
        // this call sequence. READ may modify only this slice. The native ABI
        // accepts the same pointer representation for READ and WRITE modes.
        let status = unsafe {
            codex_hia_fd_transfer(
                state.as_mut_ptr(),
                action,
                READ,
                fd,
                contents.as_mut_ptr().cast_const(),
                contents.len() as u64,
            )
        };
        check_state(&state, status, READ, fd, contents)?;
        match status {
            COMPLETE => return Ok(()),
            ACTIVE => action = ADVANCE,
            ERROR | AGAIN => return Err(io::Error::from_raw_os_error(state[8] as i32)),
            EOF => {
                return Err(io::Error::new(
                    io::ErrorKind::UnexpectedEof,
                    "failed to fill whole buffer",
                ));
            }
            _ => return Err(invalid_state()),
        }
    }
}

#[cfg(test)]
#[path = "fd_transfer_tests.rs"]
mod tests;
