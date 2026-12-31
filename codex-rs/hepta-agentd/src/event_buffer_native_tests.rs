use codex_hepta_fleet::AgentLifecycle;
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdEvent;
use crate::AgentdEventKind;

fn fixture(cursors: &[u64], counter: u64) -> EventBuffer {
    EventBuffer {
        capacity: cursors.len().max(1),
        next_cursor: counter,
        events: cursors
            .iter()
            .enumerate()
            .map(|(index, cursor)| AgentdEvent {
                cursor: *cursor,
                kind: AgentdEventKind::Lifecycle {
                    lifecycle: AgentLifecycle::Running,
                    generation: index as u64,
                },
            })
            .collect(),
    }
}

#[test]
fn checked_batch_matches_the_original_complete_payload_and_order() {
    let cases = [
        (Vec::new(), 1),
        (vec![1], 2),
        (vec![2, 3], 4),
        (vec![9, 2, 9, 1, u64::MAX, u64::MAX], u64::MAX),
        (vec![u64::MAX; 3], u64::MAX),
        ((1..=4_096).collect(), 4_097),
    ];
    for (cursors, counter) in cases {
        let buffer = fixture(&cursors, counter);
        let before = serde_json::to_value(&buffer.events).expect("original events");
        for after in [0, 1, 2, 3, 99, u64::MAX - 2, u64::MAX - 1, u64::MAX] {
            for limit in [0, 1, 2, 256, 4_096, usize::MAX] {
                let expected = buffer.batch(after, limit);
                let actual = buffer
                    .batch_checked(after, limit)
                    .expect("native event batch");
                assert_eq!(
                    serde_json::to_value(actual).expect("native payload"),
                    serde_json::to_value(expected).expect("original payload"),
                    "counter={counter}, after={after}, limit={limit}"
                );
                assert_eq!(
                    serde_json::to_value(&buffer.events).expect("retained events"),
                    before
                );
            }
        }
    }
}

#[test]
fn malformed_native_reply_rejects_without_changing_the_buffer() {
    let buffer = fixture(&[2, 3, 4], /*counter*/ 5);
    let before = serde_json::to_value(&buffer.events).expect("original events");
    buffer
        .batch_checked(/*after_cursor*/ 0, /*limit*/ 2)
        .expect("valid native baseline");
    for fault in 0..10 {
        let result = batch_with(
            &buffer,
            /*after_cursor*/ 0,
            /*limit*/ 2,
            |input, output, workspace| {
                let written = codex_utils_hia_native::event_buffer_batch(input, output, workspace)?;
                match fault {
                    0 => output[0..8].copy_from_slice(&2_u64.to_le_bytes()),
                    1 => output[8..16].copy_from_slice(&2_u64.to_le_bytes()),
                    2 => output[40..48].copy_from_slice(&u64::MAX.to_le_bytes()),
                    3 => output[48] = 1,
                    4 => output[64..72].copy_from_slice(&99_u64.to_le_bytes()),
                    5 => output[72..80].copy_from_slice(&0_u64.to_le_bytes()),
                    6 => output[written as usize - 1] ^= 1,
                    7 => output[written as usize] ^= 1,
                    8 => return Ok(written - 1),
                    9 => return Err(codex_utils_hia_native::NativeAbiError::InvalidRequest),
                    _ => unreachable!(),
                }
                Ok(written)
            },
        );
        assert!(
            matches!(result, Err(AgentdError::Protocol(_))),
            "fault {fault}"
        );
        assert_eq!(
            serde_json::to_value(&buffer.events).expect("unchanged events"),
            before
        );
        assert_eq!(buffer.next_cursor, 5);
    }
}

#[test]
fn raw_abi_rejects_before_writing_and_preserves_the_complete_tail() {
    let words = [1_u64, u64::MAX, u64::MAX - 2, 2, 3, 0, 0, 0];
    let input: Vec<_> = words
        .into_iter()
        .chain([u64::MAX; 3])
        .flat_map(u64::to_le_bytes)
        .collect();
    let original = input.clone();
    let mut expected = vec![0xa5; 201];
    let written = codex_utils_hia_native::event_buffer_batch(&input, &mut expected, &mut [])
        .expect("valid saturated batch");
    assert_eq!(written, 168);
    for capacity in [0, 1, 63, 127, 167] {
        let mut output = vec![0x6d; capacity];
        assert_eq!(
            codex_utils_hia_native::event_buffer_batch(&input, &mut output, &mut []),
            Err(codex_utils_hia_native::NativeAbiError::InsufficientBuffer)
        );
        assert_eq!(output, vec![0x6d; capacity]);
    }
    for fault in 0..5 {
        let mut raw = input.clone();
        let mut workspace = Vec::new();
        match fault {
            0 => raw.truncate(63),
            1 => raw[0] = 2,
            2 => raw[32..40].copy_from_slice(&4_097_u64.to_le_bytes()),
            3 => raw[56] = 1,
            4 => workspace.push(0x57),
            _ => unreachable!(),
        }
        let before = raw.clone();
        let workspace_before = workspace.clone();
        let mut output = vec![0x6d; 3];
        assert_eq!(
            codex_utils_hia_native::event_buffer_batch(&raw, &mut output, &mut workspace),
            Err(codex_utils_hia_native::NativeAbiError::InvalidRequest)
        );
        assert_eq!(
            (raw, output, workspace),
            (before, vec![0x6d; 3], workspace_before)
        );
    }
    assert_eq!(&expected[written as usize..], &[0xa5; 33]);
    assert_eq!(input, original);
}

#[test]
fn incomplete_but_well_framed_selections_are_rejected() {
    let cases = [
        (vec![2, 3, 4], 5, 0, 3, vec![]),
        (vec![2, 3, 4], 5, 0, 3, vec![1, 2]),
        (vec![2, 3, 4], 5, 0, 3, vec![0, 2]),
        (vec![2, 3, 4], 5, 0, 3, vec![0, 1]),
        (vec![2, 3, 4], 5, 0, 2, vec![0]),
        (vec![u64::MAX; 3], u64::MAX, u64::MAX - 2, 2, vec![1, 2]),
        (
            vec![u64::MAX; 3],
            u64::MAX,
            u64::MAX - 1,
            usize::MAX,
            vec![0, 1],
        ),
    ];
    for (cursors, counter, after, limit, indices) in cases {
        let buffer = fixture(&cursors, counter);
        let before = serde_json::to_value(&buffer.events).expect("original events");
        buffer
            .batch_checked(after, limit)
            .expect("valid native baseline");
        let result = batch_with(&buffer, after, limit, |input, output, workspace| {
            codex_utils_hia_native::event_buffer_batch(input, output, workspace)?;
            let mut header = output[..HEADER_BYTES].to_vec();
            let floor = u64::from_le_bytes(header[16..24].try_into().expect("floor word"));
            let next = indices.last().map_or(floor, |index| cursors[*index]);
            header[24..32].copy_from_slice(&next.to_le_bytes());
            header[40..48].copy_from_slice(&(indices.len() as u64).to_le_bytes());
            output.fill(GUARD);
            output[..HEADER_BYTES].copy_from_slice(&header);
            let mut at = HEADER_BYTES;
            for index in &indices {
                output[at..at + 8].copy_from_slice(&(*index as u64).to_le_bytes());
                at += 8;
            }
            output[at..at + input.len()].copy_from_slice(input);
            Ok((at + input.len()) as u32)
        });
        assert!(matches!(result, Err(AgentdError::Protocol(_))));
        assert_eq!(
            serde_json::to_value(&buffer.events).expect("unchanged events"),
            before
        );
    }
}
