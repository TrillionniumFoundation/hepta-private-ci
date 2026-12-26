use super::MAX_EPHEMERAL_TERMINAL_BYTES;
use super::MAX_EPHEMERAL_TERMINAL_TURNS;
use super::ThreadState;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::Turn;
use codex_app_server_protocol::TurnStatus;
use codex_app_server_protocol::UserInput;
use codex_protocol::protocol::AgentMessageEvent;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::TurnCompleteEvent;
use codex_protocol::protocol::TurnStartedEvent;
use codex_protocol::protocol::UserMessageEvent;
use pretty_assertions::assert_eq;

fn start_input(state: &mut ThreadState, turn_id: &str, message: &str) {
    state.track_current_turn_event(
        turn_id,
        &EventMsg::TurnStarted(TurnStartedEvent {
            turn_id: turn_id.to_string(),
            trace_id: None,
            started_at: None,
            model_context_window: None,
            collaboration_mode_kind: Default::default(),
        }),
    );
    state.track_current_turn_event(
        turn_id,
        &EventMsg::UserMessage(UserMessageEvent {
            client_id: Some(format!("client:{turn_id}")),
            message: message.to_string(),
            ..Default::default()
        }),
    );
}

fn complete_turn(state: &mut ThreadState, turn_id: &str) {
    state.track_current_turn_event(
        turn_id,
        &EventMsg::TurnComplete(TurnCompleteEvent {
            turn_id: turn_id.to_string(),
            started_at: None,
            last_agent_message: None,
            error: None,
            completed_at: None,
            duration_ms: None,
            time_to_first_token_ms: None,
        }),
    );
}

#[test]
fn terminal_observations_wait_for_completion_and_preserve_exact_input() {
    let mut state = ThreadState {
        ephemeral_terminal_turns: Some(Vec::new()),
        ..Default::default()
    };
    start_input(&mut state, "turn:original", "same submitted input");
    state.track_current_turn_event(
        "turn:original",
        &EventMsg::AgentMessage(AgentMessageEvent {
            message: "the actual answer".to_string(),
            phase: None,
            memory_citation: None,
            delivery: None,
        }),
    );
    assert!(state.ephemeral_turn_active);
    assert_eq!(state.ephemeral_terminal_turns, Some(Vec::new()));
    complete_turn(&mut state, "turn:original");
    assert!(!state.ephemeral_turn_active);
    assert_eq!(state.active_turn_snapshot(), None);
    let retained = state
        .ephemeral_terminal_turns
        .as_ref()
        .expect("complete observations");
    assert_eq!(retained.len(), 1);
    let turn: Turn = serde_json::from_slice(&retained[0]).expect("real serialized turn");
    assert_eq!(turn.id, "turn:original");
    assert_eq!(turn.status, TurnStatus::Completed);
    assert!(turn.items.iter().any(|item| matches!(
        item,
        ThreadItem::UserMessage { client_id: Some(client_id), content, .. }
            if client_id == "client:turn:original"
                && content == &vec![UserInput::Text {
                    text: "same submitted input".to_string(),
                    text_elements: Vec::new(),
                }]
    )));
    assert!(turn.items.iter().any(|item| matches!(
        item,
        ThreadItem::AgentMessage { text, .. } if text == "the actual answer"
    )));
    let first = retained[0].clone();
    start_input(&mut state, "turn:next", "another input");
    complete_turn(&mut state, "turn:next");
    let retained = state
        .ephemeral_terminal_turns
        .as_ref()
        .expect("both turns retained");
    assert_eq!(retained.len(), 2);
    assert_eq!(retained[0], first);
}

#[test]
fn terminal_byte_overflow_invalidates_the_complete_live_observation_set() {
    let mut state = ThreadState {
        ephemeral_terminal_turns: Some(Vec::new()),
        ..Default::default()
    };
    start_input(&mut state, "turn:small", "small input");
    complete_turn(&mut state, "turn:small");
    assert_eq!(
        state.ephemeral_terminal_turns.as_ref().map(Vec::len),
        Some(1)
    );
    start_input(
        &mut state,
        "turn:oversized",
        &"x".repeat(MAX_EPHEMERAL_TERMINAL_BYTES),
    );
    complete_turn(&mut state, "turn:oversized");
    assert_eq!(state.ephemeral_terminal_turns, None);
    assert_eq!(state.active_turn_snapshot(), None);
    start_input(&mut state, "turn:later", "small again");
    complete_turn(&mut state, "turn:later");
    assert_eq!(state.ephemeral_terminal_turns, None);
}

#[test]
fn terminal_count_overflow_does_not_hide_old_duplicate_client_messages() {
    let mut state = ThreadState {
        ephemeral_terminal_turns: Some(Vec::new()),
        ..Default::default()
    };
    for index in 0..MAX_EPHEMERAL_TERMINAL_TURNS {
        let turn_id = format!("turn:{index}");
        start_input(&mut state, &turn_id, "input");
        complete_turn(&mut state, &turn_id);
    }
    assert_eq!(
        state.ephemeral_terminal_turns.as_ref().map(Vec::len),
        Some(MAX_EPHEMERAL_TERMINAL_TURNS)
    );
    start_input(&mut state, "turn:overflow", "input");
    complete_turn(&mut state, "turn:overflow");
    assert_eq!(state.ephemeral_terminal_turns, None);
    start_input(&mut state, "turn:after-overflow", "input");
    complete_turn(&mut state, "turn:after-overflow");
    assert_eq!(state.ephemeral_terminal_turns, None);
}

#[test]
fn clearing_the_listener_drops_all_volatile_terminal_observations() {
    let mut state = ThreadState {
        ephemeral_terminal_turns: Some(Vec::new()),
        ..Default::default()
    };
    start_input(&mut state, "turn:complete", "input");
    complete_turn(&mut state, "turn:complete");
    start_input(&mut state, "turn:active", "input");
    assert!(state.ephemeral_turn_active);
    state.clear_listener();
    assert_eq!(state.ephemeral_terminal_turns, None);
    assert!(!state.ephemeral_turn_active);
    assert_eq!(state.active_turn_snapshot(), None);
    start_input(&mut state, "turn:late", "input");
    complete_turn(&mut state, "turn:late");
    assert_eq!(state.ephemeral_terminal_turns, None);
}

#[test]
fn a_rewritten_history_cannot_be_read_as_a_complete_append_only_observation() {
    let mut state = ThreadState {
        ephemeral_terminal_turns: Some(Vec::new()),
        ..Default::default()
    };
    start_input(&mut state, "turn:original", "input");
    complete_turn(&mut state, "turn:original");
    let rollback: EventMsg = serde_json::from_value(serde_json::json!({
        "type": "thread_rolled_back",
        "num_turns": 1
    }))
    .expect("actual rollback event");
    state.track_current_turn_event("turn:original", &rollback);
    assert_eq!(state.ephemeral_terminal_turns, None);
}

#[test]
fn ordinary_listener_state_does_not_start_retaining_terminal_history() {
    let mut state = ThreadState::default();
    start_input(&mut state, "turn:persistent", "input");
    complete_turn(&mut state, "turn:persistent");
    assert_eq!(state.ephemeral_terminal_turns, None);
    assert_eq!(state.active_turn_snapshot(), None);
}

#[test]
fn a_terminal_event_for_a_different_turn_invalidates_live_readback() {
    let mut state = ThreadState {
        ephemeral_terminal_turns: Some(Vec::new()),
        ..Default::default()
    };
    start_input(&mut state, "turn:actual", "input");
    let terminal = EventMsg::TurnComplete(TurnCompleteEvent {
        turn_id: "turn:actual".to_string(),
        started_at: None,
        last_agent_message: None,
        error: None,
        completed_at: None,
        duration_ms: None,
        time_to_first_token_ms: None,
    });
    state.track_current_turn_event("turn:other", &terminal);
    assert_eq!(state.ephemeral_terminal_turns, None);
}
