use super::*;
use pretty_assertions::assert_eq;

fn reply_bytes(request: Request, command: u64, next: u64, value: u64) -> [u8; RESULT_BYTES] {
    let mut bytes = [0_u8; RESULT_BYTES];
    bytes[..SOURCE_BYTES].copy_from_slice(&request.encode());
    for (field, word) in bytes[SOURCE_BYTES..]
        .chunks_exact_mut(8)
        .zip([command, next, value, 0])
    {
        field.copy_from_slice(&word.to_le_bytes());
    }
    bytes
}

#[test]
fn reply_checks_the_full_return_before_any_effect() {
    let request = Request::new(Operation::FormatText);
    let output = reply_bytes(
        request, /*command*/ 1, /*next*/ 0, /*value*/ 0,
    );
    for returned in [
        0,
        95,
        97,
        u64::from(u32::MAX),
        u64::from(u32::MAX - 1),
        (1_u64 << 32) | 96,
        u64::MAX,
    ] {
        assert!(decode(request, &request.encode(), returned, &output).is_err());
    }
    for len in 0..RESULT_BYTES {
        assert!(
            decode(
                request,
                &request.encode(),
                /*returned*/ 96,
                &output[..len]
            )
            .is_err()
        );
    }
    assert_eq!(
        decode(request, &request.encode(), /*returned*/ 96, &output),
        Ok(Reply {
            action: Action::KeepText,
            next_state: 0
        })
    );
}

#[test]
fn crossed_replies_and_reserved_values_refuse_before_effects() {
    let request = Request {
        first: 12,
        second: 3,
        ..Request::new(Operation::FormatText)
    };
    let output = reply_bytes(
        request, /*command*/ 2, /*next*/ 0, /*value*/ 3,
    );
    for offset in 0..SOURCE_BYTES {
        let mut changed = output;
        changed[offset] ^= 1;
        assert!(decode(request, &request.encode(), /*returned*/ 96, &changed).is_err());
    }
    for offset in 88..RESULT_BYTES {
        let mut changed = output;
        changed[offset] ^= 1;
        assert!(decode(request, &request.encode(), /*returned*/ 96, &changed).is_err());
    }
    for command in [0, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, u64::MAX] {
        let changed = reply_bytes(request, command, /*next*/ 0, /*value*/ 0);
        assert!(decode(request, &request.encode(), /*returned*/ 96, &changed).is_err());
    }
}

#[test]
fn collection_counter_remains_full_width_and_checks_completion() {
    let append = Request {
        state: u64::MAX - 1,
        first: u64::MAX,
        ..Request::new(Operation::Append)
    };
    let output = reply_bytes(
        append,
        /*command*/ 10,
        /*next*/ u64::MAX,
        /*value*/ 0,
    );
    assert_eq!(
        decode(append, &append.encode(), /*returned*/ 96, &output),
        Ok(Reply {
            action: Action::Append,
            next_state: u64::MAX
        })
    );
    for next in [0, u64::from(u32::MAX), u64::MAX - 1] {
        let changed = reply_bytes(append, /*command*/ 10, next, /*value*/ 0);
        assert!(decode(append, &append.encode(), /*returned*/ 96, &changed).is_err());
    }
    let unfinished = Request {
        state: 1,
        first: 2,
        ..Request::new(Operation::CollectionFinish)
    };
    let output = reply_bytes(
        unfinished, /*command*/ 8, /*next*/ 1, /*value*/ 0,
    );
    assert!(
        decode(
            unfinished,
            &unfinished.encode(),
            /*returned*/ 96,
            &output
        )
        .is_err()
    );
}

#[test]
fn content_commands_bind_the_original_value_kind() {
    for (operation, selector, command) in [
        (Operation::CollectKind, 0, 7),
        (Operation::CollectKind, 1, 6),
        (Operation::CollectKind, 4, 7),
        (Operation::OutputKind, 0, 14),
        (Operation::OutputKind, 1, 13),
        (Operation::OutputKind, 4, 14),
    ] {
        let request = Request {
            selector,
            ..Request::new(operation)
        };
        let output = reply_bytes(request, command, /*next*/ 0, /*value*/ 0);
        assert!(decode(request, &request.encode(), /*returned*/ 96, &output).is_err());
    }
}
