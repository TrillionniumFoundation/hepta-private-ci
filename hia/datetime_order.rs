//! Borrowed-buffer transport for native UTC timestamp ordering.

use std::cmp::Ordering;

unsafe extern "C" {
    fn codex_hia_datetime_order(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

/// Compare validated UTC seconds and fractions, including leap seconds.
pub(crate) fn compare(
    left_seconds: i64,
    left_nanos: u32,
    right_seconds: i64,
    right_nanos: u32,
) -> Option<Ordering> {
    let words = [
        1,
        left_seconds as u64,
        u64::from(left_nanos),
        right_seconds as u64,
        u64::from(right_nanos),
        0,
    ];
    let mut source = [0_u8; 48];
    for (slot, word) in source.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; 24];
    // SAFETY: these are separate live buffers with the exact ABI sizes.
    // The admitted native object retains no pointers and needs no workspace.
    let status = unsafe {
        codex_hia_datetime_order(
            source.as_ptr(),
            source.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            std::ptr::null_mut(),
            /*workspace_len*/ 0,
        )
    };
    if status != 0 {
        return None;
    }
    let words: [u64; 3] = std::array::from_fn(|index| {
        let mut word = [0_u8; 8];
        word.copy_from_slice(&output[index * 8..(index + 1) * 8]);
        u64::from_le_bytes(word)
    });
    match words {
        [1, 1, u64::MAX] => Some(Ordering::Less),
        [1, 1, 0] => Some(Ordering::Equal),
        [1, 1, 1] => Some(Ordering::Greater),
        _ => None,
    }
}
