//! Fixed transport for the complete example-validation continuation.
//!
//! Admission checks replies before host effects use their indices. It never
//! supplies a replacement result when the native boundary fails.

#[path = "hia_native_example_validation_admission.rs"]
mod admission;

#[cfg(test)]
#[path = "hia_native_example_validation_wire_tests.rs"]
mod tests;

pub(super) const MAGIC: u64 = 0x4558_5631;
const REQUEST_BYTES: usize = 192;
const RESPONSE_BYTES: usize = 352;

unsafe extern "C" {
    fn codex_hia_example_validation(
        source: *const u8,
        source_len: u64,
        output: *mut u8,
        output_capacity: u64,
        workspace: *mut u8,
        workspace_len: u64,
    ) -> u64;
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Action {
    Done,
    InspectGroup,
    InsertRule,
    CreatePolicy,
    MatchNegative,
    MatchPositive,
    RenderMiss,
    PrepareRuleDebug,
    DebugRule,
    RejectNegative,
    RejectPositive,
    ReleaseGroup,
}

impl Action {
    fn from_word(value: u64) -> Self {
        match value {
            0 => Self::Done,
            1 => Self::InspectGroup,
            2 => Self::InsertRule,
            3 => Self::CreatePolicy,
            4 => Self::MatchNegative,
            5 => Self::MatchPositive,
            6 => Self::RenderMiss,
            7 => Self::PrepareRuleDebug,
            8 => Self::DebugRule,
            9 => Self::RejectNegative,
            10 => Self::RejectPositive,
            11 => Self::ReleaseGroup,
            _ => panic!("HIA example validation returned an invalid action"),
        }
    }
}

#[derive(Clone, Copy, Debug)]
pub(super) enum Event {
    Begin = 0,
    GroupMetadata = 1,
    RuleInserted = 2,
    PolicyCreated = 3,
    NegativeObserved = 4,
    PositiveObserved = 5,
    MissRendered = 6,
    RuleDebugPrepared = 7,
    RuleDebugged = 8,
    GroupReleased = 11,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct State(pub(super) [u64; 16]);

#[derive(Clone, Copy, Debug)]
pub(super) struct Command {
    pub(super) action: Action,
    pub(super) group: usize,
    pub(super) index: usize,
}

pub(super) struct Session {
    state: State,
    command: Command,
}

impl Session {
    pub(super) fn begin(groups: usize) -> Self {
        let (state, command) = exchange(State([0; 16]), Event::Begin, [count(groups), 0, 0, 0]);
        Self { state, command }
    }

    pub(super) fn command(&self) -> Command {
        self.command
    }

    pub(super) fn acknowledge(&mut self, event: Event, arguments: [u64; 4]) {
        let (state, command) = exchange(self.state, event, arguments);
        self.state = state;
        self.command = command;
    }
}

pub(super) fn count(value: usize) -> u64 {
    u64::try_from(value).unwrap_or_else(|_| panic!("HIA example validation count does not fit u64"))
}

fn index(value: u64) -> usize {
    usize::try_from(value)
        .unwrap_or_else(|_| panic!("HIA example validation index does not fit usize"))
}

fn exchange(state: State, event: Event, arguments: [u64; 4]) -> (State, Command) {
    let mut words = [0_u64; 24];
    words[0] = 1;
    words[1] = event as u64;
    words[2..18].copy_from_slice(&state.0);
    words[18..22].copy_from_slice(&arguments);
    let mut request = [0_u8; REQUEST_BYTES];
    for (destination, value) in request.chunks_exact_mut(8).zip(words) {
        destination.copy_from_slice(&value.to_le_bytes());
    }
    let mut response = [0xff_u8; RESPONSE_BYTES];
    let mut workspace = [];
    // SAFETY: these distinct live buffers and exact lengths are borrowed only
    // for this synchronous fixed-symbol call. The kernel validates the entire
    // request before writing, does not write source/workspace, and retains no
    // pointers. Admission below precedes every following host effect.
    let written = unsafe {
        codex_hia_example_validation(
            request.as_ptr(),
            REQUEST_BYTES as u64,
            response.as_mut_ptr(),
            RESPONSE_BYTES as u64,
            workspace.as_mut_ptr(),
            0,
        )
    };
    admit(&request, &response, written, state, event, arguments)
}

fn admit(
    request: &[u8; REQUEST_BYTES],
    response: &[u8; RESPONSE_BYTES],
    written: u64,
    before: State,
    event: Event,
    arguments: [u64; 4],
) -> (State, Command) {
    assert_eq!(
        written, RESPONSE_BYTES as u64,
        "HIA example validation rejected the frame"
    );
    assert_eq!(
        &response[..REQUEST_BYTES],
        request,
        "HIA example validation request echo changed"
    );
    let mut words = [0_u64; 20];
    for (value, bytes) in words
        .iter_mut()
        .zip(response[REQUEST_BYTES..].chunks_exact(8))
    {
        let mut word = [0_u8; 8];
        word.copy_from_slice(bytes);
        *value = u64::from_le_bytes(word);
    }
    let mut state = State([0; 16]);
    state.0.copy_from_slice(&words[..16]);
    admission::validate(before, event, arguments, state);
    let phase = state.0[1];
    assert_eq!(
        words[16],
        if phase == 12 { 0 } else { phase },
        "HIA example validation action changed"
    );
    assert_eq!(
        words[17], state.0[3],
        "HIA example validation group changed"
    );
    let operand = match phase {
        2 => state.0[5],
        4 | 9 => state.0[7],
        5 | 6 => state.0[9],
        8 => state.0[11],
        _ => 0,
    };
    assert_eq!(words[18], operand, "HIA example validation operand changed");
    assert_eq!(words[19], 0, "HIA example validation reserved word changed");
    let command = Command {
        action: Action::from_word(words[16]),
        group: index(words[17]),
        index: index(words[18]),
    };
    (state, command)
}
