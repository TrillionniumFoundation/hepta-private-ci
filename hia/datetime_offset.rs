//! Transport for the qualified native duration and UTC arithmetic objects.
//! The original callers retain their UTC clock, DateTime type, and comparisons.

unsafe extern "C" {
    fn codex_hia_duration_units(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
    fn codex_hia_datetime_arithmetic(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

type Entry = unsafe extern "C" fn(*const u8, u64, *mut u8, u64, *mut u8, u64) -> u64;

fn transfer<const N: usize>(entry: Entry, words: [u64; 8], output: &mut [u8; N]) {
    let mut source = [0_u8; 64];
    for (slot, word) in source.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    // SAFETY: both private call sites use the qualified entry and its exact
    // output size. Live source and output buffers are disjoint; empty workspace
    // is never dereferenced, and neither object retains pointers.
    let status = unsafe {
        entry(
            source.as_ptr(),
            source.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            std::ptr::null_mut(),
            /*workspace_len*/ 0,
        )
    };
    assert_eq!(status, 0, "native date offset rejected its frame");
}

fn words<const N: usize>(bytes: &[u8]) -> [u64; N] {
    assert_eq!(bytes.len(), N * 8, "native date offset output length");
    std::array::from_fn(|index| {
        let mut word = [0_u8; 8];
        word.copy_from_slice(&bytes[index * 8..(index + 1) * 8]);
        u64::from_le_bytes(word)
    })
}

/// Transport the original day/minute constructor and checked date operation.
/// Unit and operation are the exact opcodes in the two frozen native contracts.
pub(crate) fn offset(
    seconds: i64,
    nanos: u32,
    duration_unit: u64,
    amount: i64,
    arithmetic_operation: u64,
) -> Option<(i64, u32)> {
    assert!(
        matches!(duration_unit, 2 | 4),
        "native offset duration unit"
    );
    assert!(arithmetic_operation <= 1, "native offset date operation");
    let mut duration_output = [0_u8; 168];
    transfer(
        codex_hia_duration_units,
        [1, duration_unit, amount as u64, 0, 0, 0, 0, 0],
        &mut duration_output,
    );
    let duration = words::<21>(&duration_output);
    assert_eq!(duration[0], 1, "native duration result version");
    assert!(duration[1] <= 1, "native duration admission flag");
    if duration[1] == 0 {
        let message = if duration_unit == 2 {
            "TimeDelta::days out of bounds"
        } else {
            "TimeDelta::minutes out of bounds"
        };
        panic!("{message}");
    }
    let mut arithmetic_output = [0_u8; 64];
    transfer(
        codex_hia_datetime_arithmetic,
        [
            1,
            arithmetic_operation,
            seconds as u64,
            u64::from(nanos),
            duration[2],
            duration[3],
            0,
            0,
        ],
        &mut arithmetic_output,
    );
    let result = words::<8>(&arithmetic_output);
    assert_eq!(result[0], 1, "native arithmetic result version");
    assert!(
        result[1..3].iter().all(|word| *word <= 1),
        "native arithmetic result flags"
    );
    assert_eq!(&result[5..], &[0; 3], "native date offset reserved fields");
    if result[1] == 0 || result[2] == 0 {
        return None;
    }
    assert!(result[4] <= u64::from(u32::MAX), "native fraction fits u32");
    Some((result[3] as i64, result[4] as u32))
}
