//! Compare explicit learned coverage against the same complete signed ledger.
use codex_hepta_bellman_operator::*;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_types::FixedQ32;

use super::support::Fixture;
use super::support::id;

pub(super) fn verify_profiles(
    fixture: &Fixture,
    dataset: &DatasetSnapshotReceiptV3,
    complete: &TerminalCellProfileV1,
) {
    fixture
        .learning
        .with_writer(|ledger| {
            let now = crate::authbus_ingress::now_ms().expect("native clock");
            let full = freeze_terminal_cell_from_owner_v1(ledger, dataset, complete.clone(), now)
                .expect("legacy complete coverage");
            assert_eq!(full.sample_count(), 2);
            assert_eq!(full.complete_action_ids(), full.trained_action_ids());
            let legacy = fit_terminal_cell_from_owner_v1(ledger, full, now).expect("legacy fit");
            let all = freeze_terminal_cell_subset_from_owner_v1(
                ledger,
                dataset,
                TerminalCellSubsetProfileV1 {
                    complete: complete.clone(),
                    trained_action_ids: complete.action_ids.clone(),
                },
                now,
            )
            .expect("explicit all-action coverage");
            let all = fit_terminal_cell_from_owner_v1(ledger, all, now).expect("all-action fit");
            assert_eq!(all.cells, legacy.cells);
            assert_ne!(all.training_profile_digest, legacy.training_profile_digest);
            for action in ["read", "abstain"] {
                let frozen = freeze_terminal_cell_subset_from_owner_v1(
                    ledger,
                    dataset,
                    TerminalCellSubsetProfileV1 {
                        complete: complete.clone(),
                        trained_action_ids: vec![id(action)],
                    },
                    now,
                )
                .expect("observed action subset");
                assert_eq!(frozen.complete_action_ids().len(), 2);
                assert_eq!(frozen.trained_action_ids(), &[id(action)]);
                assert_eq!(frozen.sample_count(), 1);
                let artifact =
                    fit_terminal_cell_from_owner_v1(ledger, frozen, now).expect("subset fit");
                assert_eq!(artifact.cells.len(), 1);
                assert_eq!(artifact.cells[0].action_id, id(action));
                assert_eq!(
                    artifact.cells[0].mean_target,
                    if action == "read" {
                        FixedQ32::ONE
                    } else {
                        FixedQ32::ZERO
                    }
                );
            }
            for invalid in [
                Vec::new(),
                vec![id("read"), id("read")],
                vec![id("outside")],
            ] {
                assert!(
                    freeze_terminal_cell_subset_from_owner_v1(
                        ledger,
                        dataset,
                        TerminalCellSubsetProfileV1 {
                            complete: complete.clone(),
                            trained_action_ids: invalid
                        },
                        now,
                    )
                    .is_err()
                );
            }
            let mut narrowed = complete.clone();
            narrowed.action_ids = vec![id("read")];
            assert!(
                freeze_terminal_cell_subset_from_owner_v1(
                    ledger,
                    dataset,
                    TerminalCellSubsetProfileV1 {
                        complete: narrowed,
                        trained_action_ids: vec![id("read")]
                    },
                    now,
                )
                .is_err(),
                "subset must not shrink the signed complete candidate set"
            );
        })
        .expect("sole owner");
}
