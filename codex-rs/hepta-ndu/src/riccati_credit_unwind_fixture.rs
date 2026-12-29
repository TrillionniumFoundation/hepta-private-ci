//! Test-only, thread-local failure injection AFTER a real successful checkpoint.
//! No state/progress is forged, and no production account or callback API changes.

use crate::EpisodeRiccatiGraphV1;
use crate::EpisodeWorkAccountV1;
use crate::RiccatiGraphActionV1;
use crate::RiccatiGraphEdgeV1;
use crate::RiccatiGraphNodeKindV1;
use crate::RiccatiGraphNodeV1;
use crate::RiccatiGraphV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_bellman_operator::predict_joint_transition;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use std::cell::Cell;

pub(super) const Q: i64 = 1_i64 << 32;
pub(super) const PANIC_MESSAGE: &str = "injected after successful credit checkpoint";
std::thread_local! {
    static ARMED: Cell<Option<(usize, usize)>> = const { Cell::new(None) };
}
pub(super) struct ArmedCheckpoint;
impl Drop for ArmedCheckpoint {
    fn drop(&mut self) {
        ARMED.with(|slot| slot.set(None));
    }
}
pub(super) fn arm(panic_at: usize) -> ArmedCheckpoint {
    assert!(panic_at > 0);
    ARMED.with(|slot| {
        assert!(slot.get().is_none(), "nested checkpoint injection");
        slot.set(Some((panic_at, 0)));
    });
    ArmedCheckpoint
}
pub(super) fn calls() -> usize {
    ARMED.with(|slot| slot.get().map_or(0, |(_, calls)| calls))
}
pub(super) fn after_checkpoint() {
    ARMED.with(|slot| {
        if let Some((target, calls)) = slot.get() {
            let next = calls + 1;
            slot.set(Some((target, next)));
            if next == target {
                std::panic::panic_any(PANIC_MESSAGE);
            }
        }
    });
}
pub(super) fn must<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("credit unwind fixture: {error:?}"),
    }
}
pub(super) fn id(text: &str) -> StableId {
    must(StableId::new(text))
}
fn hash(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
pub(super) fn fresh() -> (EpisodeWorkAccountV1, EpisodeRiccatiGraphV1) {
    let control = must(WorkControlV1::new(10_000, 200_000_000)).0;
    let account = EpisodeWorkAccountV1::new(control);
    let handle = must(EpisodeRiccatiGraphV1::new(&account));
    (account, handle)
}
pub(super) fn complete() -> (EpisodeWorkAccountV1, EpisodeRiccatiGraphV1) {
    let samples = ["a", "b"]
        .into_iter()
        .enumerate()
        .map(|(index, name)| WorldModelSampleV1 {
            sample_id: id(&format!("credit-sample-{index}")),
            state_id: id("root"),
            action_id: id("wait"),
            next_state_id: id(name),
            outcome: FixedQ32::ZERO,
            evidence_digest: hash(&format!("credit-evidence-{index}")),
        })
        .collect();
    let dataset = hash("synthetic-credit-unwind-dataset");
    let model = must(fit_joint_transition_model(
        id("credit-model"),
        dataset,
        samples,
    ));
    let prediction = must(predict_joint_transition(&model, &id("root"), &id("wait")));
    let nodes = ["root", "a", "b"]
        .into_iter()
        .enumerate()
        .map(|(index, name)| RiccatiGraphNodeV1 {
            state_id: id(name),
            public_information_digest: hash(&format!("public:{name}")),
            pending_digest: hash("no-pending"),
            eligibility_digest: hash("complete-singleton-menu"),
            preference_digest: hash("same-held-P"),
            preference_axes_q32: [FixedQ32::ZERO; 2],
            clock: 0,
            accumulated_cost_q32: FixedQ32::ZERO,
            kind: if index == 0 {
                RiccatiGraphNodeKindV1::Decision {
                    legal_catalog: vec![id("wait")],
                    actions: vec![RiccatiGraphActionV1 {
                        action_id: id("wait"),
                        conditional_law_digest: prediction.estimate_digest,
                        sample_count: 2,
                        duration: 0,
                        terminal_fee_q32: FixedQ32::ZERO,
                        children: vec![
                            RiccatiGraphEdgeV1 {
                                child: 1,
                                outcome: FixedQ32::ZERO,
                            },
                            RiccatiGraphEdgeV1 {
                                child: 2,
                                outcome: FixedQ32::ZERO,
                            },
                        ],
                    }],
                }
            } else {
                RiccatiGraphNodeKindV1::Terminal {
                    gross_assessment_q32: FixedQ32::from_raw(if index == 1 { -Q } else { -3 * Q }),
                    evidence_digest: hash(&format!("terminal-evidence:{name}")),
                }
            },
        })
        .collect();
    let graph = RiccatiGraphV1 {
        model_id: id("credit-model"),
        dataset_digest: dataset,
        model_digest: prediction.model_digest,
        objective_digest: hash("registered-terminal-gross-minus-C"),
        units_digest: hash("Q32-clock-cost"),
        query_digest: hash("credit-unwind-fixture-query"),
        information_contract_digest: hash("declared-public-event-sufficiency"),
        deadline: 11,
        nodes,
    };
    let (account, mut handle) = fresh();
    must(handle.solve(&model, &graph));
    (account, handle)
}
