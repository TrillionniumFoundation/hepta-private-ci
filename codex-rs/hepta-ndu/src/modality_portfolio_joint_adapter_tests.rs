//! Synthetic owner-adapter unit tests only; these do not run neural services.
//! Fixtures exercise the original acknowledgment API, not a production executor.

use std::cell::Cell;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::ActionV1;
use super::ActionValueV1;
use super::ConfigV1;
use super::ModalityV1;
use super::OwnerMenuEntryV1;
use super::PhaseV1;
use super::PolicyV1;
use super::PortfolioError;
use super::SessionV1;
use super::SnapshotV1;

fn digest(tag: u8) -> Digest32 {
    let domain: &[u8] = b"hepta.c1.adapter.unit-fixture.v1";
    Digest32::of_parts(&[domain, &[tag]])
}

fn session(policy: PolicyV1) -> SessionV1 {
    SessionV1::new(ConfigV1 {
        session_id: 7,
        q_index: 3,
        q_digest: digest(/*tag*/ 1),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: [
            digest(/*tag*/ 2),
            digest(/*tag*/ 3),
            digest(/*tag*/ 4),
            digest(/*tag*/ 5),
        ],
        policy,
    })
    .unwrap()
}

fn value_table(menu: &[OwnerMenuEntryV1; 5], values: [f64; 5]) -> [ActionValueV1; 5] {
    std::array::from_fn(|i| ActionValueV1 {
        action: menu[i].action,
        value: values[i],
        cost_macs: menu[i].cost_macs,
    })
}

fn assert_unchanged(owner: &SessionV1, before: SnapshotV1) {
    assert_eq!(owner.snapshot(), before);
    assert_eq!(owner.output_digests(), None);
}

#[derive(Debug, Eq, PartialEq)]
enum AdapterTestError {
    Owner(PortfolioError),
    EvaluatorStopped,
}

impl From<PortfolioError> for AdapterTestError {
    fn from(error: PortfolioError) -> Self {
        Self::Owner(error)
    }
}

#[test]
fn joint_evaluator_is_fn_once_and_returns_the_post_choice_snapshot() {
    let mut owner = session(PolicyV1::Adaptive);
    let before = owner.snapshot();
    let calls = Cell::new(/*value*/ 0);
    let one_shot = String::from("consumed by FnOnce");
    let result: Result<_, PortfolioError> =
        owner.choose_joint_v1(before, |config, snapshot, menu| {
            drop(one_shot);
            calls.set(calls.get() + 1);
            assert_eq!(config.q_index, 3);
            assert_eq!(config.q_digest, digest(/*tag*/ 1));
            assert_eq!(snapshot, before);
            assert_eq!(
                (*menu).map(|row| row.cost_macs),
                [330_240, 8_704, 8_704, 8_704, 8_704],
            );
            assert_eq!((*menu).map(|row| row.eligible), [true; 5]);
            Ok(value_table(menu, [0.0, 2.0, 0.0, 0.0, 0.0]))
        });
    let (selected, after) = result.unwrap();
    assert_eq!(calls.get(), 1);
    assert_eq!(selected.action, ActionV1::Refine(ModalityV1::Text));
    assert_eq!(after, owner.snapshot());
    assert_eq!(after.version, before.version + 1);
    assert_eq!(after.remaining_macs, 338_944);
    assert_eq!(after.counts, [1, 0, 0, 0]);
    assert_eq!(after.phase, PhaseV1::AwaitRefinement(ModalityV1::Text));
}

#[test]
fn evaluator_error_preserves_state_and_the_original_error_type() {
    let mut owner = session(PolicyV1::Adaptive);
    let before = owner.snapshot();
    let calls = Cell::new(/*value*/ 0);
    let result: Result<_, AdapterTestError> = owner.choose_joint_v1(before, |_, _, _| {
        calls.set(calls.get() + 1);
        Err(AdapterTestError::EvaluatorStopped)
    });
    assert_eq!(result, Err(AdapterTestError::EvaluatorStopped));
    assert_eq!(calls.get(), 1);
    assert_unchanged(&owner, before);
}

#[test]
fn snapshot_rejections_do_not_invoke_the_evaluator_or_change_state() {
    let mut owner = session(PolicyV1::Adaptive);
    let before = owner.snapshot();
    let mut wrong_session = before;
    wrong_session.session_id += 1;
    let mut wrong_version = before;
    wrong_version.version += 1;
    let mut wrong_latents = before;
    wrong_latents.latent_digests[0] = digest(/*tag*/ 99);
    let mut wrong_balance = before;
    wrong_balance.remaining_macs -= 1;
    let calls = Cell::new(/*value*/ 0);
    for expected in [wrong_session, wrong_version, wrong_latents, wrong_balance] {
        let result: Result<_, PortfolioError> = owner.choose_joint_v1(expected, |_, _, menu| {
            calls.set(calls.get() + 1);
            Ok(value_table(menu, [0.0; 5]))
        });
        assert_eq!(result, Err(PortfolioError::SnapshotMismatch));
        assert_unchanged(&owner, before);
    }
    assert_eq!(calls.get(), 0);
}

#[test]
fn complete_table_errors_preserve_original_error_order_and_state() {
    let reference = session(PolicyV1::Adaptive);
    let base = value_table(&reference.ready_menu_v1().unwrap(), [0.0; 5]);
    let mut cost_before_nan = base;
    cost_before_nan[0].cost_macs = 0;
    cost_before_nan[1].value = f64::NAN;
    let mut nan_before_cost = base;
    nan_before_cost[1].value = f64::NAN;
    nan_before_cost[1].cost_macs += 1;
    let mut duplicate = base;
    duplicate[4] = base[0];
    let mut ineligible = base;
    ineligible[1].value = 1.0;
    let cases = [
        (
            PolicyV1::Adaptive,
            cost_before_nan,
            PortfolioError::CostMismatch,
        ),
        (
            PolicyV1::Adaptive,
            nan_before_cost,
            PortfolioError::NonFiniteValue,
        ),
        (PolicyV1::Adaptive, duplicate, PortfolioError::InvalidTable),
        (
            PolicyV1::Clean,
            ineligible,
            PortfolioError::NonZeroIneligible,
        ),
    ];
    for (policy, table, expected_error) in cases {
        let mut direct = session(policy.clone());
        let mut adapted = session(policy);
        let before = adapted.snapshot();
        let direct_result = direct.choose(
            before.session_id,
            before.version,
            before.joint_digest(),
            &table,
        );
        let calls = Cell::new(/*value*/ 0);
        let adapted_result: Result<_, PortfolioError> =
            adapted.choose_joint_v1(before, |_, _, _| {
                calls.set(calls.get() + 1);
                Ok(table)
            });
        assert_eq!(direct_result, Err(expected_error));
        assert_eq!(adapted_result, Err(expected_error));
        assert_eq!(calls.get(), 1);
        assert_unchanged(&direct, before);
        assert_unchanged(&adapted, before);
    }
}

#[test]
fn canonical_tie_and_near_tie_selection_still_comes_from_choose() {
    for (text_value, expected) in [
        (0.5e-12, ActionV1::Emit),
        (2.0e-12, ActionV1::Refine(ModalityV1::Text)),
    ] {
        let mut owner = session(PolicyV1::Adaptive);
        let before = owner.snapshot();
        let result: Result<_, PortfolioError> = owner.choose_joint_v1(before, |_, _, menu| {
            let mut table = value_table(menu, [0.0, text_value, -1.0, -1.0, -1.0]);
            table.swap(/*a*/ 0, /*b*/ 4);
            Ok(table)
        });
        assert_eq!(result.unwrap().0.action, expected);
    }
}

#[test]
fn refinement_and_emission_use_pending_versions_and_preserve_the_emit_reserve() {
    let mut owner = session(PolicyV1::Adaptive);
    for step in 0..2u8 {
        let before = owner.snapshot();
        assert_eq!(
            owner.ready_menu_v1().unwrap().map(|row| row.eligible),
            [true; 5]
        );
        let result: Result<_, PortfolioError> = owner.choose_joint_v1(before, |_, _, menu| {
            Ok(value_table(menu, [0.0, 1.0, 0.0, 0.0, 0.0]))
        });
        let (selected, pending) = result.unwrap();
        assert_eq!(selected.action, ActionV1::Refine(ModalityV1::Text));
        assert_eq!(pending.version, u64::from(step) + 1);
        assert_eq!(pending.counts[0], u16::from(step) + 1);
        assert_eq!(
            pending.remaining_macs,
            347_648 - 8_704 * (u64::from(step) + 1)
        );
        assert_eq!(owner.ready_menu_v1(), Err(PortfolioError::PendingExecution));
        let calls = Cell::new(/*value*/ 0);
        let blocked: Result<_, PortfolioError> = owner.choose_joint_v1(pending, |_, _, menu| {
            calls.set(calls.get() + 1);
            Ok(value_table(menu, [0.0; 5]))
        });
        assert_eq!(blocked, Err(PortfolioError::PendingExecution));
        assert_eq!(calls.get(), 0);
        assert_unchanged(&owner, pending);
        let mut hashes = pending.latent_digests;
        hashes[0] = digest(10 + step);
        assert_eq!(
            owner.confirm_refinement(before.session_id, before.version, ModalityV1::Text, hashes),
            Err(PortfolioError::SnapshotMismatch),
        );
        assert_unchanged(&owner, pending);
        owner
            .confirm_refinement(
                pending.session_id,
                pending.version,
                ModalityV1::Text,
                hashes,
            )
            .unwrap();
        assert_eq!(owner.snapshot().version, pending.version);
        assert_eq!(owner.snapshot().phase, PhaseV1::Ready);
    }

    let before = owner.snapshot();
    let menu = owner.ready_menu_v1().unwrap();
    assert_eq!(
        menu.map(|row| row.eligible),
        [true, false, false, false, false]
    );
    let refused: Result<_, PortfolioError> = owner.choose_joint_v1(before, |_, _, rows| {
        Ok(value_table(rows, [0.0, 1.0, 0.0, 0.0, 0.0]))
    });
    assert_eq!(refused, Err(PortfolioError::NonZeroIneligible));
    assert_unchanged(&owner, before);

    let emitted: Result<_, PortfolioError> =
        owner.choose_joint_v1(before, |_, _, rows| Ok(value_table(rows, [0.0; 5])));
    let (selected, pending) = emitted.unwrap();
    assert_eq!(selected.action, ActionV1::Emit);
    assert_eq!(pending.version, 3);
    assert_eq!(pending.remaining_macs, 0);
    assert_eq!(pending.phase, PhaseV1::AwaitOutputs);
    assert_eq!(owner.ready_menu_v1(), Err(PortfolioError::PendingExecution));
    let outputs = [
        digest(/*tag*/ 30),
        digest(/*tag*/ 31),
        digest(/*tag*/ 32),
        digest(/*tag*/ 33),
    ];
    assert_eq!(
        owner.confirm_emission(
            before.session_id,
            before.version,
            pending.joint_digest(),
            outputs
        ),
        Err(PortfolioError::SnapshotMismatch),
    );
    assert_unchanged(&owner, pending);
    owner
        .confirm_emission(
            pending.session_id,
            pending.version,
            pending.joint_digest(),
            outputs,
        )
        .unwrap();
    let sealed = owner.snapshot();
    assert_eq!(sealed.phase, PhaseV1::Sealed);
    assert_eq!(owner.output_digests(), Some(outputs));
    assert_eq!(owner.ready_menu_v1(), Err(PortfolioError::Sealed));
    let calls = Cell::new(/*value*/ 0);
    let blocked: Result<_, PortfolioError> = owner.choose_joint_v1(sealed, |_, _, rows| {
        calls.set(calls.get() + 1);
        Ok(value_table(rows, [0.0; 5]))
    });
    assert_eq!(blocked, Err(PortfolioError::Sealed));
    assert_eq!(calls.get(), 0);
    assert_eq!(owner.snapshot(), sealed);
    assert_eq!(owner.output_digests(), Some(outputs));
}

#[test]
fn clean_and_committed_menus_follow_the_original_owner_policy() {
    let clean = session(PolicyV1::Clean);
    assert_eq!(
        clean.ready_menu_v1().unwrap().map(|row| row.eligible),
        [true, false, false, false, false],
    );
    let mut owner = session(PolicyV1::Committed(vec![ModalityV1::Video]));
    assert_eq!(
        owner.ready_menu_v1().unwrap().map(|row| row.eligible),
        [false, false, false, false, true],
    );
    let before = owner.snapshot();
    let result: Result<_, PortfolioError> =
        owner.choose_joint_v1(before, |_, _, menu| Ok(value_table(menu, [0.0; 5])));
    let (selected, pending) = result.unwrap();
    assert_eq!(selected.action, ActionV1::Refine(ModalityV1::Video));
    owner
        .confirm_refinement(
            pending.session_id,
            pending.version,
            ModalityV1::Video,
            pending.latent_digests,
        )
        .unwrap();
    assert_eq!(
        owner.ready_menu_v1().unwrap().map(|row| row.eligible),
        [true, false, false, false, false],
    );
}

fn assert_public_menu_projection(owner: &SessionV1) {
    let before = owner.snapshot();
    let outputs = owner.output_digests();
    let expected = owner.ready_menu_v1().map(|menu| {
        for row in &menu {
            assert_eq!(owner.action_cost(row.action), row.cost_macs);
        }
        menu.into_iter()
            .filter(|row| row.eligible)
            .map(|row| (row.action, row.cost_macs))
            .collect::<Vec<_>>()
    });
    assert_eq!(owner.eligible_actions(), expected);
    assert_eq!(owner.snapshot(), before);
    assert_eq!(owner.output_digests(), outputs);
}

#[test]
fn public_menu_projection_matches_the_joint_adapter_across_owner_phases() {
    for policy in [
        PolicyV1::Adaptive,
        PolicyV1::Clean,
        PolicyV1::Committed(vec![ModalityV1::Video, ModalityV1::Audio]),
    ] {
        let mut owner = session(policy);
        for turn in 0..=2u8 {
            assert_public_menu_projection(&owner);
            let eligible = owner.eligible_actions().unwrap();
            let action = eligible
                .iter()
                .find(|(action, _)| matches!(action, ActionV1::Refine(_)))
                .or_else(|| eligible.first())
                .unwrap()
                .0;
            let before = owner.snapshot();
            let result: Result<_, PortfolioError> = owner.choose_joint_v1(before, |_, _, menu| {
                assert_eq!(
                    menu.iter()
                        .filter(|row| row.eligible)
                        .map(|row| (row.action, row.cost_macs))
                        .collect::<Vec<_>>(),
                    eligible,
                );
                Ok(value_table(
                    menu,
                    menu.map(|row| if row.action == action { 1.0 } else { 0.0 }),
                ))
            });
            let (selected, pending) = result.unwrap();
            assert_eq!(selected.action, action);
            assert_eq!(
                owner.eligible_actions(),
                Err(PortfolioError::PendingExecution)
            );
            assert_public_menu_projection(&owner);
            match action {
                ActionV1::Refine(modality) => {
                    let mut hashes = pending.latent_digests;
                    hashes[modality as usize] = digest(70 + turn);
                    owner
                        .confirm_refinement(pending.session_id, pending.version, modality, hashes)
                        .unwrap();
                }
                ActionV1::Emit => {
                    owner
                        .confirm_emission(
                            pending.session_id,
                            pending.version,
                            pending.joint_digest(),
                            [
                                digest(/*tag*/ 90),
                                digest(/*tag*/ 91),
                                digest(/*tag*/ 92),
                                digest(/*tag*/ 93),
                            ],
                        )
                        .unwrap();
                    assert_eq!(owner.eligible_actions(), Err(PortfolioError::Sealed));
                    assert_public_menu_projection(&owner);
                    break;
                }
            }
        }
        assert_eq!(owner.snapshot().phase, PhaseV1::Sealed);
    }
}
