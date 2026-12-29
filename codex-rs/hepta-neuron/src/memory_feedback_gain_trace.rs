//! Test-only observations of actual entries/returns; no replacement arithmetic.
use serde_json::json;
use std::cell::RefCell;

struct State {
    control: &'static str,
    sequence: u64,
    counts: [[u64; 4]; 4],
}
thread_local! {
    static ACTIVE: RefCell<Option<State>> = const { RefCell::new(None) };
}
pub(super) fn start(control: &'static str) {
    ACTIVE.with_borrow_mut(|state| {
        assert!(state.is_none());
        *state = Some(State {
            control,
            sequence: 0,
            counts: [[0; 4]; 4],
        });
    });
}
pub(super) fn event(method: &'static str, phase: &'static str, accepted: Option<bool>) {
    ACTIVE.with_borrow_mut(|slot| {
        let Some(state) = slot else { return };
        let index = ["decode", "derive", "profile", "check"]
            .iter()
            .position(|value| *value == method)
            .expect("known observed method");
        let outcome = match (phase, accepted) {
            ("enter", None) => {
                state.counts[index][0] += 1;
                "pending"
            }
            ("return", Some(value)) => {
                state.counts[index][1] += 1;
                state.counts[index][if value { 2 } else { 3 }] += 1;
                if value { "accepted" } else { "refused" }
            }
            _ => panic!("invalid observation"),
        };
        eprintln!(
            "HEPTA_FEEDBACK_GAIN_CALL_V1 {}",
            json!({
                "control":state.control,"sequence":state.sequence,
                "method":method,"phase":phase,"outcome":outcome
            })
        );
        state.sequence += 1;
    });
}
pub(super) fn finish(expected: [[u64; 4]; 4]) {
    let state = ACTIVE.with_borrow_mut(|slot| slot.take().expect("active control"));
    assert_eq!(state.counts, expected);
    let counts = state.counts.map(|v| {
        json!({
            "entered":v[0],"returned":v[1],"accepted":v[2],"refused":v[3]
        })
    });
    println!(
        "HEPTA_FEEDBACK_GAIN_CONTROL_V1 {}",
        json!({
            "control":state.control,"call_records":state.sequence,
            "decode":counts[0],"derive":counts[1],"profile":counts[2],"check":counts[3]
        })
    );
}
