//! Relational admission for a reply to one completed host effect.
//!
//! These checks reject skipped/repeated effects and coordinated index changes.
//! Only the native reply is used as the next command; there is no host fallback.

use super::Event;
use super::MAGIC;
use super::State;

const PHASE: usize = 1;
const GROUPS: usize = 2;
const GROUP: usize = 3;
const RULES: usize = 4;
const RULE: usize = 5;
const NEGATIVES: usize = 6;
const NEGATIVE: usize = 7;
const POSITIVES: usize = 8;
const POSITIVE: usize = 9;
const MISSES: usize = 10;
const DEBUG: usize = 11;

pub(super) fn validate(before: State, event: Event, arguments: [u64; 4], after: State) {
    let a = before.0;
    let b = after.0;
    assert!(valid(after), "HIA example validation state is invalid");
    if matches!(event, Event::Begin) {
        assert_eq!(
            a, [0; 16],
            "HIA example validation began with retained state"
        );
        assert_eq!(
            &arguments[1..],
            &[0; 3],
            "HIA example validation begin arguments changed"
        );
        assert_eq!(
            b[GROUPS], arguments[0],
            "HIA example validation group count changed"
        );
        assert_eq!(
            b[GROUP], 0,
            "HIA example validation skipped the first group"
        );
        assert_eq!(
            &b[RULES..],
            &[0; 12],
            "HIA example validation began with group data"
        );
        assert_eq!(
            b[PHASE],
            if arguments[0] == 0 { 12 } else { 1 },
            "HIA example validation begin phase changed"
        );
        return;
    }
    assert!(
        valid(before),
        "HIA example validation prior state is invalid"
    );
    let expected_phase = match event {
        Event::Begin => unreachable!("begin was admitted above"),
        Event::GroupMetadata => 1,
        Event::RuleInserted => 2,
        Event::PolicyCreated => 3,
        Event::NegativeObserved => 4,
        Event::PositiveObserved => 5,
        Event::MissRendered => 6,
        Event::RuleDebugPrepared => 7,
        Event::RuleDebugged => 8,
        Event::GroupReleased => 11,
    };
    assert_eq!(
        a[PHASE], expected_phase,
        "HIA example validation acknowledged a different effect"
    );
    match event {
        Event::Begin => unreachable!("begin was admitted above"),
        Event::GroupMetadata => {
            unchanged(a, b, &[PHASE, RULES, NEGATIVES, POSITIVES]);
            assert_eq!(
                arguments[3], 0,
                "HIA example validation metadata reserved argument"
            );
            assert_eq!(
                [b[RULES], b[NEGATIVES], b[POSITIVES]],
                arguments[..3],
                "HIA example validation lengths changed"
            );
            assert_eq!(
                b[PHASE],
                if b[RULES] == 0 { 3 } else { 2 },
                "HIA example validation rule setup skipped"
            );
        }
        Event::RuleInserted => {
            unchanged(a, b, &[PHASE, RULE]);
            index_ack(arguments, a[RULE]);
            assert_eq!(
                Some(b[RULE]),
                a[RULE].checked_add(1),
                "HIA example validation rule progress changed"
            );
            assert_eq!(
                b[PHASE],
                if b[RULE] < b[RULES] { 2 } else { 3 },
                "HIA example validation rule setup phase changed"
            );
        }
        Event::PolicyCreated => {
            unchanged(a, b, &[PHASE]);
            zero_ack(arguments);
            assert_eq!(
                b[PHASE],
                if a[NEGATIVES] > 0 {
                    4
                } else if a[POSITIVES] > 0 {
                    5
                } else {
                    11
                },
                "HIA example validation negative-first phase changed"
            );
        }
        Event::NegativeObserved => {
            unchanged(a, b, &[PHASE, NEGATIVE]);
            observation(arguments, a[NEGATIVE]);
            if arguments[1] == 1 {
                assert_eq!(
                    b[NEGATIVE], a[NEGATIVE],
                    "HIA example validation changed the failing negative"
                );
                assert_eq!(
                    b[PHASE], 9,
                    "HIA example validation suppressed a negative error"
                );
            } else {
                assert_eq!(
                    Some(b[NEGATIVE]),
                    a[NEGATIVE].checked_add(1),
                    "HIA example validation negative progress changed"
                );
                assert_eq!(
                    b[PHASE],
                    if b[NEGATIVE] < b[NEGATIVES] {
                        4
                    } else if b[POSITIVES] > 0 {
                        5
                    } else {
                        11
                    },
                    "HIA example validation negative continuation changed"
                );
            }
        }
        Event::PositiveObserved => {
            unchanged(a, b, &[PHASE, POSITIVE]);
            observation(arguments, a[POSITIVE]);
            if arguments[1] == 0 {
                assert_eq!(
                    b[POSITIVE], a[POSITIVE],
                    "HIA example validation changed the unrendered miss"
                );
                assert_eq!(b[PHASE], 6, "HIA example validation skipped miss rendering");
            } else {
                assert_eq!(
                    Some(b[POSITIVE]),
                    a[POSITIVE].checked_add(1),
                    "HIA example validation positive progress changed"
                );
                positive_continuation(b);
            }
        }
        Event::MissRendered => {
            unchanged(a, b, &[PHASE, POSITIVE, MISSES]);
            assert_eq!(
                arguments[0], a[POSITIVE],
                "HIA example validation rendered a different example"
            );
            assert_eq!(
                &arguments[2..],
                &[0; 2],
                "HIA example validation render arguments changed"
            );
            assert_eq!(
                Some(arguments[1]),
                a[MISSES].checked_add(1),
                "HIA example validation actual rendered count changed"
            );
            assert_eq!(
                b[MISSES], arguments[1],
                "HIA example validation lost a rendered miss"
            );
            assert_eq!(
                Some(b[POSITIVE]),
                a[POSITIVE].checked_add(1),
                "HIA example validation render progress changed"
            );
            positive_continuation(b);
        }
        Event::RuleDebugPrepared => {
            unchanged(a, b, &[PHASE]);
            zero_ack(arguments);
            assert_eq!(
                b[PHASE],
                if b[RULES] > 0 { 8 } else { 10 },
                "HIA example validation rule Debug phase changed"
            );
        }
        Event::RuleDebugged => {
            unchanged(a, b, &[PHASE, DEBUG]);
            index_ack(arguments, a[DEBUG]);
            assert_eq!(
                Some(b[DEBUG]),
                a[DEBUG].checked_add(1),
                "HIA example validation rule Debug progress changed"
            );
            assert_eq!(
                b[PHASE],
                if b[DEBUG] < b[RULES] { 8 } else { 10 },
                "HIA example validation final error phase changed"
            );
        }
        Event::GroupReleased => {
            unchanged(
                a,
                b,
                &[
                    PHASE, GROUP, RULES, RULE, NEGATIVES, NEGATIVE, POSITIVES, POSITIVE, MISSES,
                    DEBUG,
                ],
            );
            index_ack(arguments, a[GROUP]);
            assert_eq!(
                Some(b[GROUP]),
                a[GROUP].checked_add(1),
                "HIA example validation group progress changed"
            );
            assert_eq!(
                &b[RULES..],
                &[0; 12],
                "HIA example validation retained group resources"
            );
            assert_eq!(
                b[PHASE],
                if b[GROUP] < b[GROUPS] { 1 } else { 12 },
                "HIA example validation completion changed"
            );
        }
    }
}

fn unchanged(before: [u64; 16], after: [u64; 16], changed: &[usize]) {
    for (index, (a, b)) in before.into_iter().zip(after).enumerate() {
        if !changed.contains(&index) {
            assert_eq!(a, b, "HIA example validation changed a bound state field");
        }
    }
}

fn index_ack(arguments: [u64; 4], index: u64) {
    assert_eq!(
        arguments,
        [index, 0, 0, 0],
        "HIA example validation index acknowledgement changed"
    );
}

fn zero_ack(arguments: [u64; 4]) {
    assert_eq!(
        arguments, [0; 4],
        "HIA example validation unexpected arguments"
    );
}

fn observation(arguments: [u64; 4], index: u64) {
    assert_eq!(
        arguments[0], index,
        "HIA example validation observed a different example"
    );
    assert!(
        arguments[1] <= 1,
        "HIA example validation observation is not boolean"
    );
    assert_eq!(
        &arguments[2..],
        &[0; 2],
        "HIA example validation observation arguments changed"
    );
}

fn positive_continuation(state: [u64; 16]) {
    assert_eq!(
        state[PHASE],
        if state[POSITIVE] < state[POSITIVES] {
            5
        } else if state[MISSES] > 0 {
            7
        } else {
            11
        },
        "HIA example validation positive completion changed"
    );
}

fn valid(State(s): State) -> bool {
    if s[0] != MAGIC || s[12..] != [0; 4] {
        return false;
    }
    if s[PHASE] == 12 {
        return s[GROUP] == s[GROUPS] && s[RULES..] == [0; 12];
    }
    if s[GROUP] >= s[GROUPS]
        || s[RULE] > s[RULES]
        || s[NEGATIVE] > s[NEGATIVES]
        || s[POSITIVE] > s[POSITIVES]
        || s[MISSES] > s[POSITIVE]
        || s[DEBUG] > s[RULES]
    {
        return false;
    }
    match s[PHASE] {
        1 => s[RULES..] == [0; 12],
        2 => s[RULE] < s[RULES] && [s[NEGATIVE], s[POSITIVE], s[MISSES], s[DEBUG]] == [0; 4],
        3 => s[RULE] == s[RULES] && [s[NEGATIVE], s[POSITIVE], s[MISSES], s[DEBUG]] == [0; 4],
        4 | 9 => {
            s[RULE] == s[RULES]
                && s[NEGATIVE] < s[NEGATIVES]
                && [s[POSITIVE], s[MISSES], s[DEBUG]] == [0; 3]
        }
        5 | 6 => {
            s[RULE] == s[RULES]
                && s[NEGATIVE] == s[NEGATIVES]
                && s[POSITIVE] < s[POSITIVES]
                && s[DEBUG] == 0
        }
        7 | 8 | 10 => {
            s[RULE] == s[RULES]
                && s[NEGATIVE] == s[NEGATIVES]
                && s[POSITIVE] == s[POSITIVES]
                && s[MISSES] > 0
                && match s[PHASE] {
                    7 => s[DEBUG] == 0,
                    8 => s[DEBUG] < s[RULES],
                    10 => s[DEBUG] == s[RULES],
                    _ => false,
                }
        }
        11 => {
            s[RULE] == s[RULES]
                && s[NEGATIVE] == s[NEGATIVES]
                && s[POSITIVE] == s[POSITIVES]
                && s[MISSES] == 0
                && s[DEBUG] == 0
        }
        _ => false,
    }
}
