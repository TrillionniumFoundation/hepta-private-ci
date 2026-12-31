use super::Event;
use super::MAGIC;
use super::REQUEST_BYTES;
use super::RESPONSE_BYTES;
use super::State;
use super::admit;
use super::codex_hia_example_validation;
use pretty_assertions::assert_eq;
use std::panic::catch_unwind;

struct Reply {
    request: [u8; REQUEST_BYTES],
    response: [u8; RESPONSE_BYTES],
    written: u64,
}
fn frame(state: State, event: Event, arguments: [u64; 4]) -> [u8; REQUEST_BYTES] {
    let mut words = [0_u64; 24];
    words[0] = 1;
    words[1] = event as u64;
    words[2..18].copy_from_slice(&state.0);
    words[18..22].copy_from_slice(&arguments);
    let mut bytes = [0_u8; REQUEST_BYTES];
    for (destination, value) in bytes.chunks_exact_mut(8).zip(words) {
        destination.copy_from_slice(&value.to_le_bytes());
    }
    bytes
}
fn native(request: &[u8], response: &mut [u8], workspace: &mut [u8]) -> u64 {
    // SAFETY: all buffers are separate valid slices with their actual extents.
    // Invalid frames must be rejected before a write to any supplied buffer.
    unsafe {
        codex_hia_example_validation(
            request.as_ptr(),
            request.len() as u64,
            response.as_mut_ptr(),
            response.len() as u64,
            workspace.as_mut_ptr(),
            workspace.len() as u64,
        )
    }
}
fn actual(state: State, event: Event, arguments: [u64; 4]) -> Reply {
    let request = frame(state, event, arguments);
    let original = request;
    let mut response = [0xa5; RESPONSE_BYTES];
    let mut workspace = [0x5a; 17];
    let written = native(&request, &mut response, &mut workspace);
    assert_eq!(request, original);
    assert_eq!(workspace, [0x5a; 17]);
    Reply {
        request,
        response,
        written,
    }
}

#[test]
fn actual_reply_rejects_each_mutated_word_before_host_effects() {
    let state = State([MAGIC, 1, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    let arguments = [2, 1, 1, 0];
    let reply = actual(state, Event::GroupMetadata, arguments);
    let _ = admit(
        &reply.request,
        &reply.response,
        reply.written,
        state,
        Event::GroupMetadata,
        arguments,
    );
    for word in 0..44 {
        let mut changed = reply.response;
        changed[word * 8] ^= 1;
        assert!(
            catch_unwind(|| admit(
                &reply.request,
                &changed,
                reply.written,
                state,
                Event::GroupMetadata,
                arguments
            ))
            .is_err(),
            "word {word} was not bound"
        );
    }
}

#[test]
fn coordinated_progress_and_action_changes_are_rejected() {
    let state = State([MAGIC, 5, 2, 0, 1, 1, 0, 0, 4, 1, 0, 0, 0, 0, 0, 0]);
    let arguments = [1, 1, 0, 0];
    let reply = actual(state, Event::PositiveObserved, arguments);
    let _ = admit(
        &reply.request,
        &reply.response,
        reply.written,
        state,
        Event::PositiveObserved,
        arguments,
    );
    let mut changed = reply.response;
    changed[REQUEST_BYTES + 9 * 8..REQUEST_BYTES + 10 * 8].copy_from_slice(&3_u64.to_le_bytes());
    changed[336..344].copy_from_slice(&3_u64.to_le_bytes());
    assert!(
        catch_unwind(|| admit(
            &reply.request,
            &changed,
            reply.written,
            state,
            Event::PositiveObserved,
            arguments
        ))
        .is_err()
    );
}

#[test]
fn maximum_u64_counts_advance_without_an_aggregate_counter() {
    // These are scalar continuation states, not u64::MAX allocated collections.
    let maximum = u64::MAX;
    let states = [
        (
            State([
                MAGIC,
                2,
                maximum,
                maximum - 1,
                maximum,
                maximum - 1,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
            ]),
            Event::RuleInserted,
            [maximum - 1, 0, 0, 0],
            3,
        ),
        (
            State([
                MAGIC,
                4,
                maximum,
                maximum - 1,
                0,
                0,
                maximum,
                maximum - 1,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
                0,
            ]),
            Event::NegativeObserved,
            [maximum - 1, 0, 0, 0],
            11,
        ),
        (
            State([
                MAGIC,
                6,
                maximum,
                maximum - 1,
                0,
                0,
                0,
                0,
                maximum,
                maximum - 1,
                maximum - 1,
                0,
                0,
                0,
                0,
                0,
            ]),
            Event::MissRendered,
            [maximum - 1, maximum, 0, 0],
            7,
        ),
        (
            State([
                MAGIC,
                8,
                maximum,
                maximum - 1,
                maximum,
                maximum,
                0,
                0,
                maximum,
                maximum,
                maximum,
                maximum - 1,
                0,
                0,
                0,
                0,
            ]),
            Event::RuleDebugged,
            [maximum - 1, 0, 0, 0],
            10,
        ),
        (
            State([
                MAGIC,
                11,
                maximum,
                maximum - 1,
                maximum,
                maximum,
                maximum,
                maximum,
                maximum,
                maximum,
                0,
                0,
                0,
                0,
                0,
                0,
            ]),
            Event::GroupReleased,
            [maximum - 1, 0, 0, 0],
            12,
        ),
    ];
    for (before, event, arguments, phase) in states {
        let reply = actual(before, event, arguments);
        let (after, _) = admit(
            &reply.request,
            &reply.response,
            reply.written,
            before,
            event,
            arguments,
        );
        assert_eq!(after.0[1], phase);
    }
}

#[test]
fn invalid_and_short_frames_leave_output_and_workspace_unchanged() {
    let mut request = frame(State([0; 16]), Event::Begin, [1, 0, 0, 0]);
    request[176] = 1;
    let mut response = [0xa5; RESPONSE_BYTES];
    let mut workspace = [0x5a; 17];
    assert_eq!(
        native(&request, &mut response, &mut workspace),
        u64::from(u32::MAX)
    );
    assert_eq!(response, [0xa5; RESPONSE_BYTES]);
    assert_eq!(workspace, [0x5a; 17]);
    let request = frame(State([0; 16]), Event::Begin, [1, 0, 0, 0]);
    assert_eq!(
        native(
            &request,
            &mut response[..RESPONSE_BYTES - 1],
            &mut workspace
        ),
        u64::from(u32::MAX - 1)
    );
    assert_eq!(response, [0xa5; RESPONSE_BYTES]);
    assert_eq!(workspace, [0x5a; 17]);
    assert_eq!(
        native(&request[..REQUEST_BYTES - 1], &mut response, &mut workspace),
        u64::from(u32::MAX)
    );
    assert_eq!(response, [0xa5; RESPONSE_BYTES]);
    assert_eq!(workspace, [0x5a; 17]);
}

#[test]
fn terminal_state_cannot_be_resumed_as_a_new_group() {
    let before = State([MAGIC, 11, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
    let reply = actual(before, Event::GroupReleased, [0; 4]);
    let (after, _) = admit(
        &reply.request,
        &reply.response,
        reply.written,
        before,
        Event::GroupReleased,
        [0; 4],
    );
    let rejected = actual(after, Event::GroupMetadata, [1, 1, 1, 0]);
    assert_eq!(rejected.written, u64::from(u32::MAX));
    assert_eq!(rejected.response, [0xa5; RESPONSE_BYTES]);
}
