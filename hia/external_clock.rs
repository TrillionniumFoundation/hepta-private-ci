//! Mechanical transport for the qualified HIA duration and UTC date objects.
//! The caller keeps the original public DateTime and anyhow error identities.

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
    fn codex_hia_datetime_units(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

type Entry = unsafe extern "C" fn(*const u8, u64, *mut u8, u64, *mut u8, u64) -> u64;

// Chrono's public error has a private constructor. Evaluate its fixed error
// value at compile time so the original Error/downcast identity is retained.
// No runtime argument is passed through Chrono's duration conversion.
const DURATION_OUT_OF_RANGE: chrono::OutOfRangeError =
    match chrono::TimeDelta::from_std(std::time::Duration::MAX) {
        Err(error) => error,
        Ok(_) => panic!("the standard duration maximum must exceed Chrono's range"),
    };

fn transfer<const N: usize>(entry: Entry, words: [u64; 8], output: &mut [u8; N]) {
    let mut source = [0_u8; 64];
    for (slot, word) in source.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    // SAFETY: private call sites use the admitted entry with its exact frame
    // and output sizes. Both live buffers are disjoint. The frozen objects
    // require no workspace, retain no pointers and have no mutable state.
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
    assert_eq!(status, 0, "native external clock rejected its frame");
}

fn words<const N: usize>(bytes: &[u8]) -> [u64; N] {
    assert_eq!(bytes.len(), N * 8, "native external clock result length");
    std::array::from_fn(|index| {
        let mut word = [0_u8; 8];
        word.copy_from_slice(&bytes[index * 8..(index + 1) * 8]);
        u64::from_le_bytes(word)
    })
}

/// Preserve duration-conversion errors separately from checked date overflow.
pub(crate) fn deadline(
    seconds: i64,
    nanos: u32,
    duration: std::time::Duration,
) -> Result<Option<(i64, u32)>, chrono::OutOfRangeError> {
    let mut duration_output = [0_u8; 168];
    transfer(
        codex_hia_duration_units,
        [
            1,
            9,
            duration.as_secs(),
            u64::from(duration.subsec_nanos()),
            0,
            0,
            0,
            0,
        ],
        &mut duration_output,
    );
    let duration = words::<21>(&duration_output);
    assert_eq!(duration[0], 1, "native external duration version");
    assert!(duration[1] <= 1, "native external duration validity");
    if duration[1] == 0 {
        assert_eq!(&duration[2..], &[0; 19], "invalid external duration fields");
        return Err(DURATION_OUT_OF_RANGE);
    }
    let mut arithmetic_output = [0_u8; 64];
    transfer(
        codex_hia_datetime_arithmetic,
        [
            1,
            0,
            seconds as u64,
            u64::from(nanos),
            duration[2],
            duration[3],
            0,
            0,
        ],
        &mut arithmetic_output,
    );
    let arithmetic = words::<8>(&arithmetic_output);
    assert_eq!(arithmetic[0], 1, "native external deadline version");
    assert_eq!(
        arithmetic[1], 1,
        "typed external deadline operands are valid"
    );
    assert!(arithmetic[2] <= 1, "native external deadline validity");
    assert_eq!(
        &arithmetic[5..],
        &[0; 3],
        "native external deadline reserved fields"
    );
    if arithmetic[2] == 0 {
        assert_eq!(
            &arithmetic[3..5],
            &[0; 2],
            "absent external deadline fields"
        );
        return Ok(None);
    }
    // Validate the entire wire word before narrowing; a malformed native
    // result must never be treated as an ordinary date overflow.
    assert_eq!(
        arithmetic[4] >> u32::BITS,
        0,
        "native deadline fraction fits u32"
    );
    Ok(Some((arithmetic[3] as i64, arithmetic[4] as u32)))
}

/// Admit the original seconds-only client response through the native unit ABI.
pub(crate) fn response(seconds: i64) -> Option<(i64, u32)> {
    let mut output = [0_u8; 80];
    transfer(
        codex_hia_datetime_units,
        [1, 1, seconds as u64, 0, 0, 0, 0, 0],
        &mut output,
    );
    let result = words::<10>(&output);
    assert_eq!(result[0], 1, "native external response version");
    assert!(result[1] <= 1, "native external response validity");
    if result[1] == 0 {
        assert_eq!(&result[2..], &[0; 8], "invalid external response fields");
        return None;
    }
    assert_eq!(result[3], 0, "seconds-only external response fraction");
    Some((result[2] as i64, 0))
}
