use std::collections::BTreeSet;

use pretty_assertions::assert_eq;

use super::codec::Action;
use super::codec::Fact;
use super::codec::Machine;
use crate::CognitiveStoreError;
use crate::LocalLeaseOutboxError;
use crate::ProductionWriterError;

type TestResult<T> = Result<T, Box<dyn std::error::Error>>;

#[derive(Clone, Copy)]
enum Kind {
    Applied,
    NotApplied,
    Quarantined,
    Indeterminate,
    Unavailable,
}

struct Item {
    identity: String,
    kind: Kind,
}

/// Effect trace of the original for-loop, independent of the wire machine.
fn original_trace(limit: usize, items: &[Item]) -> (Vec<Action>, Option<usize>) {
    let mut trace = vec![Action::VerifyAuthority];
    if !(1..=256).contains(&limit) {
        trace.push(Action::InvalidLimit);
        return (trace, None);
    }
    trace.push(Action::BeginBatch);
    let mut observed = BTreeSet::new();
    let mut reconciled = 0;
    for ordinal in 0..limit {
        trace.push(Action::Reserve);
        if items.is_empty() {
            break;
        }
        let item = &items[ordinal % items.len()];
        trace.push(Action::RememberIdentity);
        if !observed.insert(item.identity.clone()) {
            break;
        }
        trace.push(Action::BuildRequest);
        trace.push(Action::Observe);
        match item.kind {
            Kind::Applied => {
                trace.push(Action::SettleApplied);
                reconciled += 1;
            }
            Kind::NotApplied => {
                trace.push(Action::SettleNotApplied);
                reconciled += 1;
            }
            Kind::Quarantined => {
                trace.push(Action::SettleQuarantined);
                reconciled += 1;
            }
            Kind::Indeterminate => {
                trace.push(Action::SettleIndeterminate);
                reconciled += 1;
            }
            Kind::Unavailable => {}
        }
        trace.push(Action::ReleaseIteration);
    }
    trace.push(Action::Done);
    (trace, Some(reconciled))
}

fn native_trace(limit: usize, items: &[Item]) -> TestResult<(Vec<Action>, Option<usize>)> {
    let mut machine = Machine::new(limit)?;
    let mut invoke = codex_utils_hia_native::production_reconciliation_batch;
    let mut fact = Fact::Succeeded;
    let mut trace = Vec::new();
    let mut observed = BTreeSet::new();
    let mut current = None;
    let mut next = 0;
    // This is only a test-failure guard, above the original 256-iteration trace.
    for _ in 0..(8 * 256 + 8) {
        let action = machine.advance(fact, &mut invoke)?;
        trace.push(action);
        match action {
            Action::VerifyAuthority | Action::BeginBatch => fact = Fact::Succeeded,
            Action::Reserve => {
                current = if items.is_empty() {
                    None
                } else {
                    let item = &items[next % items.len()];
                    next += 1;
                    Some(item)
                };
                fact = if current.is_some() {
                    Fact::Reserved
                } else {
                    Fact::NoReservation
                };
            }
            Action::RememberIdentity => {
                let item = current.ok_or_else(|| std::io::Error::other("missing test item"))?;
                fact = if observed.insert(item.identity.clone()) {
                    Fact::NewIdentity
                } else {
                    Fact::RepeatedIdentity
                };
            }
            Action::BuildRequest => fact = Fact::Succeeded,
            Action::Observe => {
                let item = current.ok_or_else(|| std::io::Error::other("missing test item"))?;
                fact = match item.kind {
                    Kind::Applied => Fact::Applied,
                    Kind::NotApplied => Fact::NotApplied,
                    Kind::Quarantined => Fact::Quarantined,
                    Kind::Indeterminate => Fact::Indeterminate,
                    Kind::Unavailable => Fact::Unavailable,
                };
            }
            Action::SettleApplied
            | Action::SettleNotApplied
            | Action::SettleQuarantined
            | Action::SettleIndeterminate => fact = Fact::Succeeded,
            Action::ReleaseIteration => {
                current = None;
                fact = Fact::Succeeded;
            }
            Action::Done => return Ok((trace, Some(machine.result()?))),
            Action::InvalidLimit => return Ok((trace, None)),
            Action::Start => {
                return Err(std::io::Error::other("native initial pseudo-effect").into());
            }
        }
    }
    Err(std::io::Error::other("native loop exceeded its original bounded trace").into())
}

#[test]
fn complete_loop_traces_match_original_limits_duplicates_and_all_observations() -> TestResult<()> {
    let kinds = [
        Kind::Applied,
        Kind::NotApplied,
        Kind::Quarantined,
        Kind::Indeterminate,
        Kind::Unavailable,
    ];
    let limits = [0, 1, 2, 3, 255, 256, 257, usize::MAX];
    for limit in limits {
        assert_eq!(native_trace(limit, &[])?, original_trace(limit, &[]));
        for kind in kinds {
            let one = [Item {
                identity: "one full operation identity".to_string(),
                kind,
            }];
            assert_eq!(native_trace(limit, &one)?, original_trace(limit, &one));
        }
        let prefix = "長い共通接頭辞".repeat(/*n*/ 512);
        let mixed = kinds
            .into_iter()
            .enumerate()
            .map(|(ordinal, kind)| Item {
                identity: format!("{prefix}:{ordinal}"),
                kind,
            })
            .collect::<Vec<_>>();
        assert_eq!(native_trace(limit, &mixed)?, original_trace(limit, &mixed));
        let same = [
            Item {
                identity: prefix.clone(),
                kind: Kind::Applied,
            },
            Item {
                identity: prefix,
                kind: Kind::NotApplied,
            },
        ];
        assert_eq!(native_trace(limit, &same)?, original_trace(limit, &same));
    }
    let full = (0..256)
        .map(|ordinal| Item {
            identity: format!("operation:full:{ordinal}"),
            kind: kinds[ordinal % kinds.len()],
        })
        .collect::<Vec<_>>();
    assert_eq!(
        native_trace(/*limit*/ 256, &full)?,
        original_trace(/*limit*/ 256, &full)
    );
    Ok(())
}

fn machine_after(prefix: &[Fact]) -> TestResult<Machine> {
    let mut machine = Machine::new(/*limit*/ 2)?;
    let mut invoke = codex_utils_hia_native::production_reconciliation_batch;
    for fact in prefix {
        machine.advance(*fact, &mut invoke)?;
    }
    Ok(machine)
}

#[test]
fn reply_permissions_reject_skips_wrong_settlement_and_early_completion() -> TestResult<()> {
    let succeeded = Fact::Succeeded;
    let reserved = Fact::Reserved;
    let new_identity = Fact::NewIdentity;
    let cases = [
        (vec![], succeeded, Action::Done),
        (vec![succeeded], succeeded, Action::Done),
        (vec![succeeded, succeeded], succeeded, Action::Done),
        (
            vec![succeeded, succeeded, succeeded],
            reserved,
            Action::BuildRequest,
        ),
        (
            vec![succeeded, succeeded, succeeded, reserved],
            new_identity,
            Action::Reserve,
        ),
        (
            vec![succeeded, succeeded, succeeded, reserved, new_identity],
            succeeded,
            Action::SettleApplied,
        ),
        (
            vec![
                succeeded,
                succeeded,
                succeeded,
                reserved,
                new_identity,
                succeeded,
            ],
            Fact::Unavailable,
            Action::SettleApplied,
        ),
        (
            vec![
                succeeded,
                succeeded,
                succeeded,
                reserved,
                new_identity,
                succeeded,
                Fact::Applied,
            ],
            succeeded,
            Action::Reserve,
        ),
        (
            vec![
                succeeded,
                succeeded,
                succeeded,
                reserved,
                new_identity,
                succeeded,
                Fact::Unavailable,
            ],
            succeeded,
            Action::SettleApplied,
        ),
    ];
    for (prefix, fact, replacement) in cases {
        let mut machine = machine_after(&prefix)?;
        let mut bad = |source: &[u8], output: &mut [u8], workspace: &mut [u8]| {
            let returned =
                codex_utils_hia_native::production_reconciliation_batch(source, output, workspace)?;
            output[48..56].copy_from_slice(&(replacement as u64).to_le_bytes());
            Ok(returned)
        };
        let rejected = machine.advance(fact, &mut bad);
        assert!(matches!(
            rejected,
            Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
                CognitiveStoreError::NativeBoundary(_)
            )))
        ));
        // A rejected native reply must not consume or advance the private state.
        let mut original = machine_after(&prefix)?;
        let mut invoke = codex_utils_hia_native::production_reconciliation_batch;
        assert_eq!(
            machine.advance(fact, &mut invoke)?,
            original.advance(fact, &mut invoke)?
        );
    }
    Ok(())
}

#[test]
fn reply_echo_counters_and_return_length_are_bound_before_state_changes() -> TestResult<()> {
    for changed_offset in [0_usize, 8, 16, 24, 32, 40, 56, 64] {
        let mut machine = Machine::new(/*limit*/ 1)?;
        let mut corrupt = |source: &[u8], output: &mut [u8], workspace: &mut [u8]| {
            let returned =
                codex_utils_hia_native::production_reconciliation_batch(source, output, workspace)?;
            output[changed_offset] ^= 1;
            Ok(returned)
        };
        assert!(machine.advance(Fact::Succeeded, &mut corrupt).is_err());
        let mut invoke = codex_utils_hia_native::production_reconciliation_batch;
        assert_eq!(
            machine.advance(Fact::Succeeded, &mut invoke)?,
            Action::VerifyAuthority
        );
    }
    let mut machine = Machine::new(/*limit*/ 1)?;
    let mut short = |source: &[u8], output: &mut [u8], workspace: &mut [u8]| {
        codex_utils_hia_native::production_reconciliation_batch(source, output, workspace)?;
        Ok(/*value*/ 0)
    };
    assert!(machine.advance(Fact::Succeeded, &mut short).is_err());
    assert!(machine.result().is_err());
    Ok(())
}

#[test]
fn self_consistent_counter_replies_cannot_change_limit_or_end_the_loop_early() -> TestResult<()> {
    let succeeded = Fact::Succeeded;
    let unavailable_release = vec![
        succeeded,
        succeeded,
        succeeded,
        Fact::Reserved,
        Fact::NewIdentity,
        succeeded,
        Fact::Unavailable,
    ];
    let applied_release = vec![
        succeeded,
        succeeded,
        succeeded,
        Fact::Reserved,
        Fact::NewIdentity,
        succeeded,
        Fact::Applied,
        succeeded,
    ];
    let mut cases = vec![
        (
            2,
            unavailable_release.clone(),
            Action::Done,
            1_u64,
            0_u64,
            Action::Reserve,
        ),
        (1, unavailable_release, Action::Reserve, 2, 0, Action::Done),
        (1, applied_release, Action::Reserve, 2, 1, Action::Done),
    ];
    for limit in [0, 257, usize::MAX] {
        cases.push((
            limit,
            vec![succeeded],
            Action::BeginBatch,
            0,
            0,
            Action::InvalidLimit,
        ));
    }
    for limit in [1, 2, 256] {
        cases.push((
            limit,
            vec![succeeded],
            Action::InvalidLimit,
            0,
            0,
            Action::BeginBatch,
        ));
    }
    for (limit, prefix, forbidden, reservations, reconciled, actual) in cases {
        let mut machine = Machine::new(limit)?;
        let mut invoke = codex_utils_hia_native::production_reconciliation_batch;
        for fact in &prefix {
            machine.advance(*fact, &mut invoke)?;
        }
        let mut corrupt = |source: &[u8], output: &mut [u8], workspace: &mut [u8]| {
            let returned =
                codex_utils_hia_native::production_reconciliation_batch(source, output, workspace)?;
            output[48..56].copy_from_slice(&(forbidden as u64).to_le_bytes());
            output[56..64].copy_from_slice(&reservations.to_le_bytes());
            output[64..72].copy_from_slice(&reconciled.to_le_bytes());
            Ok(returned)
        };
        assert!(matches!(
            machine.advance(Fact::Succeeded, &mut corrupt),
            Err(ProductionWriterError::Local(LocalLeaseOutboxError::Store(
                CognitiveStoreError::NativeBoundary(_)
            )))
        ));
        assert_eq!(machine.advance(Fact::Succeeded, &mut invoke)?, actual);
    }
    Ok(())
}
