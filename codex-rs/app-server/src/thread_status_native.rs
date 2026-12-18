use super::Event;
use super::RuntimeFacts;
use super::Transition;
use codex_app_server_protocol::ThreadActiveFlag;
use codex_app_server_protocol::ThreadStatus;
use codex_utils_hia_native::NativeAbiError;

const PROJECT: u64 = 0;
const RESOLVE: u64 = 13;

pub(super) fn transition(
    runtime: Option<&RuntimeFacts>,
    event: Event,
) -> Result<Transition, NativeAbiError> {
    let words = invoke(event as u64, runtime, /*resolve*/ None)?;
    let result = decode(&words)?;
    if result.runtime.is_some() != (event != Event::Remove) || words[8] != 0 {
        return Err(NativeAbiError::InvalidResult(words[2]));
    }
    Ok(result)
}

pub(super) fn project(runtime: &RuntimeFacts) -> Result<ThreadStatus, NativeAbiError> {
    let words = invoke(PROJECT, Some(runtime), /*resolve*/ None)?;
    let result = decode(&words)?;
    if result.runtime.as_ref() != Some(runtime) || result.emit_notification || words[8] != 0 {
        return Err(NativeAbiError::InvalidResult(words[2]));
    }
    Ok(result.status)
}

pub(super) fn should_promote(
    status: &ThreadStatus,
    has_in_progress_turn: bool,
) -> Result<bool, NativeAbiError> {
    let status_tag = match status {
        ThreadStatus::NotLoaded => 0,
        ThreadStatus::Idle => 1,
        ThreadStatus::SystemError => 2,
        ThreadStatus::Active { .. } => 3,
    };
    let words = invoke(
        RESOLVE,
        /*runtime*/ None,
        Some((status_tag, has_in_progress_turn)),
    )?;
    if words[2..5] != [0, 0, 0] || words[6] != 0 || words[7] != 0 {
        return Err(NativeAbiError::InvalidResult(words[2]));
    }
    Ok(words[8] == 1)
}

fn invoke(
    operation: u64,
    runtime: Option<&RuntimeFacts>,
    resolve: Option<(u64, bool)>,
) -> Result<[u64; 10], NativeAbiError> {
    let (bits, permission_count, user_input_count) = runtime.map_or((0, 0, 0), |runtime| {
        (
            1 | (u64::from(runtime.is_loaded) << 1)
                | (u64::from(runtime.running) << 2)
                | (u64::from(runtime.has_system_error) << 3),
            u64::from(runtime.pending_permission_requests),
            u64::from(runtime.pending_user_input_requests),
        )
    });
    let (status_tag, has_in_progress_turn) = resolve.unwrap_or((0, false));
    let request = [
        1,
        operation,
        bits,
        permission_count,
        user_input_count,
        status_tag,
        u64::from(has_in_progress_turn),
        0,
    ];
    let mut source = [0_u8; 64];
    for (bytes, word) in source.chunks_exact_mut(8).zip(request) {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; 80];
    let length = codex_utils_hia_native::app_thread_status(&source, &mut output, &mut [])?;
    if length != output.len() as u32 {
        return Err(NativeAbiError::InvalidResult(u64::from(length)));
    }
    let mut words = [0_u64; 10];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        *word = u64::from_le_bytes(bytes.try_into().expect("fixed native reply word"));
    }
    if words[0] != 1 || words[1] != operation || words[9] != 0 {
        return Err(NativeAbiError::InvalidResult(words[0]));
    }
    if words[2] > 15
        || words[3] > u64::from(u32::MAX)
        || words[4] > u64::from(u32::MAX)
        || words[5] > 3
        || words[6] > 3
        || words[7] > 1
        || words[8] > 1
        || (words[2] & 1 == 0 && words[2..5] != [0, 0, 0])
        || (words[5] != 3 && words[6] != 0)
    {
        return Err(NativeAbiError::InvalidResult(words[2]));
    }
    Ok(words)
}

fn decode(words: &[u64; 10]) -> Result<Transition, NativeAbiError> {
    let runtime = (words[2] & 1 != 0).then_some(RuntimeFacts {
        is_loaded: words[2] & 2 != 0,
        running: words[2] & 4 != 0,
        pending_permission_requests: words[3] as u32,
        pending_user_input_requests: words[4] as u32,
        has_system_error: words[2] & 8 != 0,
    });
    let status = match words[5] {
        0 => ThreadStatus::NotLoaded,
        1 => ThreadStatus::Idle,
        2 => ThreadStatus::SystemError,
        3 => {
            let mut active_flags = Vec::with_capacity(2);
            if words[6] & 1 != 0 {
                active_flags.push(ThreadActiveFlag::WaitingOnApproval);
            }
            if words[6] & 2 != 0 {
                active_flags.push(ThreadActiveFlag::WaitingOnUserInput);
            }
            ThreadStatus::Active { active_flags }
        }
        value => return Err(NativeAbiError::InvalidResult(value)),
    };
    Ok(Transition {
        runtime,
        status,
        emit_notification: words[7] == 1,
    })
}
