//! Borrowed-buffer transport for the qualified native timestamp unit object.
//! Public DateTime storage and the callers' clocks remain separate boundaries.

unsafe extern "C" {
    fn codex_hia_datetime_units(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_len: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

pub(crate) enum Input {
    Parts { seconds: i64, nanoseconds: u32 },
    Seconds(i64),
    Milliseconds(i64),
}

pub(crate) struct Timestamp {
    pub(crate) seconds: i64,
    pub(crate) nanoseconds: u32,
    pub(crate) milliseconds: i64,
}

pub(crate) fn convert(input: Input) -> Option<Timestamp> {
    let (operation, argument, nanoseconds) = match input {
        Input::Parts {
            seconds,
            nanoseconds,
        } => (0, seconds, nanoseconds),
        Input::Seconds(value) => (1, value, 0),
        Input::Milliseconds(value) => (2, value, 0),
    };
    let words = [
        1,
        operation,
        argument as u64,
        u64::from(nanoseconds),
        0,
        0,
        0,
        0,
    ];
    let mut source = [0_u8; 64];
    for (slot, word) in source.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; 80];
    // SAFETY: both live buffers are disjoint and have the exact lengths in the
    // frozen datetime_units contract. Empty workspace is never accessed. The
    // admitted native object retains no pointers and has no mutable state.
    let status = unsafe {
        codex_hia_datetime_units(
            source.as_ptr(),
            source.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            std::ptr::null_mut(),
            /*workspace_len*/ 0,
        )
    };
    assert_eq!(status, 0, "native timestamp rejected its frame");
    let words: [u64; 10] = std::array::from_fn(|index| {
        let mut word = [0_u8; 8];
        word.copy_from_slice(&output[index * 8..(index + 1) * 8]);
        u64::from_le_bytes(word)
    });
    assert_eq!(words[0], 1, "native timestamp result version");
    assert!(words[1] <= 1, "native timestamp validity flag");
    if words[1] == 0 {
        assert_eq!(&words[2..], &[0; 8], "invalid timestamp result fields");
        return None;
    }
    assert!(words[6] <= 1, "native timestamp nanosecond validity flag");
    Some(Timestamp {
        seconds: words[2] as i64,
        nanoseconds: match u32::try_from(words[3]) {
            Ok(value) => value,
            Err(error) => panic!("native fraction fits u32: {error:?}"),
        },
        milliseconds: words[4] as i64,
    })
}
