//! Borrowed numeric storage for the three checked Q12 kernel phases.
use crate::MAX_BUFFER_BYTES;
use crate::NativeAbiError;
use crate::NativeBuffer;
use crate::borrowed;

#[cfg(not(all(target_os = "linux", target_arch = "x86_64", target_endian = "little")))]
compile_error!("Q12 numeric views require the locked Linux x86-64 little-endian target");

unsafe extern "C" {
    fn codex_hia_memory_cell_q12_dot(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
    fn codex_hia_memory_cell_q12_clip(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
    fn codex_hia_memory_cell_q12_logits(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

fn i16_bytes(values: &mut [i16]) -> Result<&mut [u8], NativeAbiError> {
    let actual = std::mem::size_of_val(values);
    if actual > MAX_BUFFER_BYTES {
        return Err(NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Workspace,
            actual,
        });
    }
    // SAFETY: An exclusive initialized i16 slice owns exactly `actual` bytes.
    // Every i16 bit pattern is valid. This byte loan neither outlives nor overlaps
    // another borrow of the values; the locked target is little endian.
    Ok(unsafe { std::slice::from_raw_parts_mut(values.as_mut_ptr().cast::<u8>(), actual) })
}

fn i64_bytes(values: &mut [i64], buffer: NativeBuffer) -> Result<&mut [u8], NativeAbiError> {
    let actual = std::mem::size_of_val(values);
    if actual > MAX_BUFFER_BYTES {
        return Err(NativeAbiError::BufferTooLarge { buffer, actual });
    }
    // SAFETY: The original exclusive slice stays borrowed for this byte view.
    // Initialized i64 storage has no invalid bit patterns or padding, and the
    // checked byte count fits the locked target's ABI bound.
    Ok(unsafe { std::slice::from_raw_parts_mut(values.as_mut_ptr().cast::<u8>(), actual) })
}

/// Borrow packed first-layer weights and the caller's unique feature array.
pub fn memory_cell_q12_dot(
    source: &[u8],
    hidden: &mut [i64],
    features: &mut [i16],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_memory_cell_q12_dot,
        source,
        i64_bytes(hidden, NativeBuffer::Output)?,
        i16_bytes(features)?,
    )
}

/// Add packed biases, round and clip the existing hidden array in place.
pub fn memory_cell_q12_clip(source: &[u8], hidden: &mut [i64]) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_memory_cell_q12_clip,
        source,
        i64_bytes(hidden, NativeBuffer::Output)?,
        &mut [],
    )
}

/// Write the final logits directly; only the hidden tail becomes output bits.
pub fn memory_cell_q12_logits(
    source: &[u8],
    logits: &mut [i64],
    hidden: &mut [i64],
) -> Result<u32, NativeAbiError> {
    borrowed::invoke(
        codex_hia_memory_cell_q12_logits,
        source,
        i64_bytes(logits, NativeBuffer::Output)?,
        i64_bytes(hidden, NativeBuffer::Workspace)?,
    )
}
