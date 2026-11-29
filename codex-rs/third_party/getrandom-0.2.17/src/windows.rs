//! Implementation for Windows
use crate::Error;
use core::{ffi::c_void, mem::MaybeUninit};
#[cfg(target_vendor = "uwp")]
use core::{num::NonZeroU32, ptr};

#[cfg(target_vendor = "uwp")]
const BCRYPT_USE_SYSTEM_PREFERRED_RNG: u32 = 0x00000002;

#[cfg(target_vendor = "uwp")]
#[link(name = "bcrypt")]
extern "system" {
    fn BCryptGenRandom(
        hAlgorithm: *mut c_void,
        pBuffer: *mut u8,
        cbBuffer: u32,
        dwFlags: u32,
    ) -> i32;
}

#[cfg(target_vendor = "uwp")]
pub fn getrandom_inner(dest: &mut [MaybeUninit<u8>]) -> Result<(), Error> {
    // Prevent overflow of u32
    for chunk in dest.chunks_mut(u32::max_value() as usize) {
        // BCryptGenRandom was introduced in Windows Vista
        let ret = unsafe {
            BCryptGenRandom(
                ptr::null_mut(),
                chunk.as_mut_ptr() as *mut u8,
                chunk.len() as u32,
                BCRYPT_USE_SYSTEM_PREFERRED_RNG,
            )
        };
        let ret = ret as u32;
        // NTSTATUS codes use the two highest bits for severity status.
        if ret >> 30 == 0b11 {
            // We zeroize the highest bit, so the error code will reside
            // inside the range designated for OS codes.
            let code = ret ^ (1 << 31);
            // SAFETY: the second highest bit is always equal to one,
            // so it's impossible to get zero. Unfortunately the type
            // system does not have a way to express this yet.
            let code = unsafe { NonZeroU32::new_unchecked(code) };
            return Err(Error::from(code));
        }
    }
    Ok(())
}

// The desktop OS CSPRNG works with restricted tokens. Importing bcrypt.dll
// instead can prevent the file helper from starting before it enters Rust.
#[cfg(not(target_vendor = "uwp"))]
#[link(name = "advapi32")]
extern "system" {
    #[link_name = "SystemFunction036"]
    fn RtlGenRandom(random_buffer: *mut c_void, random_buffer_length: u32) -> u8;
}

#[cfg(not(target_vendor = "uwp"))]
pub fn getrandom_inner(dest: &mut [MaybeUninit<u8>]) -> Result<(), Error> {
    for chunk in dest.chunks_mut(u32::MAX as usize) {
        // SAFETY: chunk is writable for its entire length, which fits in u32.
        let filled = unsafe { RtlGenRandom(chunk.as_mut_ptr().cast(), chunk.len() as u32) };
        if filled == 0 {
            return Err(Error::WINDOWS_RTL_GEN_RANDOM);
        }
    }
    Ok(())
}
