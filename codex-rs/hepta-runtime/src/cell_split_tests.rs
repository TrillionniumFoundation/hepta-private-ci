use std::fs;

use super::*;
use codex_hepta_types::Generation;
use tempfile::tempdir;

#[derive(Debug)]
struct FixtureChild {
    id: String,
    fail: bool,
}

impl CellSplitChildMigrationV1 for FixtureChild {
    fn child_id(&self) -> &str {
        &self.id
    }

    fn migrate(
        &mut self,
        input: &CellSplitChildInputV1<'_>,
    ) -> Result<CellSplitChildStateV1, CellSplitMigrationError> {
        if self.fail {
            return Err(CellSplitMigrationError::ChildFailed {
                child_id: self.id.clone(),
            });
        }
        Ok(CellSplitChildStateV1 {
            child_id: self.id.clone(),
            candidate_weights: input.spec.candidate_weights,
            selected_weights: input.parent.selected_weights,
            recurrent_state: [input.parent.recurrent_state.as_slice(), self.id.as_bytes()].concat(),
            eligibility_state: input.parent.eligibility_state.clone(),
            optimizer_state: input.parent.optimizer_state.clone(),
            cache: input.parent.cache.clone(),
            cache_generation: input.candidate_generation,
            message_fence: input.parent.message_fence(),
        })
    }
}

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn parent() -> CellSplitParentStateV1 {
    CellSplitParentStateV1 {
        checkpoint: CellSplitCheckpointV1 {
            generation: 7,
            digest: digest("parent-checkpoint"),
            committed: true,
        },
        selected_weights: digest("selected-weights"),
        recurrent_state: b"recurrent".to_vec(),
        eligibility_state: b"eligibility".to_vec(),
        optimizer_state: b"optimizer".to_vec(),
        cache: b"cache".to_vec(),
        cache_generation: 7,
        in_flight: Vec::new(),
    }
}

fn plan(parent: &CellSplitParentStateV1) -> CellSplitPlanV1 {
    CellSplitPlanV1 {
        parent_generation: 7,
        candidate_generation: 8,
        predecessor_writer_fence: 7,
        successor_writer_fence: 8,
        selected_weights: parent.selected_weights,
        migration_digest: digest("migration"),
        rollback_digest: digest("rollback"),
        children: vec![
            CellSplitChildSpecV1 {
                child_id: "child-a".to_owned(),
                candidate_weights: digest("candidate-a"),
                transform_digest: digest("transform-a"),
            },
            CellSplitChildSpecV1 {
                child_id: "child-b".to_owned(),
                candidate_weights: digest("candidate-b"),
                transform_digest: digest("transform-b"),
            },
        ],
    }
}

fn children() -> Vec<Box<dyn CellSplitChildMigrationV1>> {
    vec![
        Box::new(FixtureChild {
            id: "child-a".to_owned(),
            fail: false,
        }),
        Box::new(FixtureChild {
            id: "child-b".to_owned(),
            fail: false,
        }),
    ]
}

fn generation(value: u64) -> Generation {
    Generation::new(value).expect("generation")
}

#[test]
fn split_migrates_all_state_domains_without_selecting_weights() {
    let parent = parent();
    let original = parent.clone();
    let plan = plan(&parent);
    let mut owner =
        CellSplitMigrationOwnerV1::new_in_memory(plan, digest("handoff"), parent, children())
            .expect("owner");

    let snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
    owner
        .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
        .expect("migration");

    assert_eq!(owner.phase(), CellSplitPhaseV1::Committed);
    assert_eq!(owner.state().parent, original);
    assert_eq!(owner.state().children.len(), 2);
    assert_eq!(
        owner.state().children[0].selected_weights,
        original.selected_weights
    );
    assert_eq!(owner.state().children[0].cache_generation, 8);
    assert!(owner.state().children.iter().all(|child| {
        child.selected_weights == original.selected_weights
            && child.message_fence == original.message_fence()
    }));
}

#[test]
fn in_flight_messages_are_a_deterministic_fence() {
    let mut parent = parent();
    parent.in_flight.push(CellSplitInFlightMessageV1 {
        message_id: "message-1".to_owned(),
        source_generation: 7,
        payload: b"payload".to_vec(),
    });
    let result = CellSplitMigrationOwnerV1::new_in_memory(
        plan(&parent),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner")
    .snapshot(generation(/*value*/ 7));
    assert!(matches!(result, Err(OrganMigrationError::Callback(_))));
}

#[test]
fn child_failure_rolls_back_the_complete_split() {
    let parent = parent();
    let original = parent.clone();
    let mut callbacks = children();
    callbacks[1] = Box::new(FixtureChild {
        id: "child-b".to_owned(),
        fail: true,
    });
    let mut owner = CellSplitMigrationOwnerV1::new_in_memory(
        plan(&parent),
        digest("handoff"),
        parent,
        callbacks,
    )
    .expect("owner");
    let snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
    assert!(
        owner
            .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
            .is_err()
    );
    owner
        .rollback(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
        .expect("rollback");
    assert_eq!(owner.state().parent, original);
    assert!(owner.state().children.is_empty());
    assert_eq!(owner.phase(), CellSplitPhaseV1::RolledBack);
}

#[test]
fn committed_candidate_can_roll_back_when_predecessor_stop_fails() {
    let parent = parent();
    let original = parent.clone();
    let mut owner = CellSplitMigrationOwnerV1::new_in_memory(
        plan(&parent),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner");
    let snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
    owner
        .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
        .expect("migration");
    assert_eq!(owner.writer_fence(), 8);
    owner
        .rollback(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
        .expect("rollback");
    assert_eq!(owner.state().parent, original);
    assert!(owner.state().children.is_empty());
    assert_eq!(owner.writer_fence(), 7);
}

#[test]
fn rollback_failure_quarantines_after_partial_child() {
    let parent = parent();
    let mut owner = CellSplitMigrationOwnerV1::new_in_memory(
        plan(&parent),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner");
    let snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
    owner.set_failpoint(CellSplitFailPointV1::Child("child-b".to_owned()));
    assert!(
        owner
            .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
            .is_err()
    );
    owner.set_failpoint(CellSplitFailPointV1::Rollback);
    assert!(
        owner
            .rollback(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
            .is_err()
    );
    assert!(owner.is_quarantined());
}

#[test]
fn crash_after_prepare_reopens_quarantined() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("cell-split.journal");
    let parent = parent();
    let plan = plan(&parent);
    let mut owner = CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan.clone(),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner");
    let snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
    owner.set_failpoint(CellSplitFailPointV1::CrashAfterPrepare);
    assert!(
        owner
            .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
            .is_err()
    );
    drop(owner);

    let reopened =
        CellSplitMigrationOwnerV1::reopen_persistent(&path, plan, digest("handoff"), children())
            .expect("reopen");
    assert!(reopened.is_quarantined());
}

#[test]
fn committed_journal_reopens_with_children_and_witness() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("cell-split-committed.journal");
    let parent = parent();
    let plan = plan(&parent);
    let mut owner = CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan.clone(),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner");
    let snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
    owner
        .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
        .expect("migration");
    let head = owner.journal_head();
    drop(owner);

    let reopened =
        CellSplitMigrationOwnerV1::reopen_persistent(&path, plan, digest("handoff"), children())
            .expect("reopen");
    assert_eq!(reopened.phase(), CellSplitPhaseV1::Committed);
    assert_eq!(reopened.journal_head(), head);
    assert_eq!(reopened.state().children.len(), 2);
    assert_eq!(reopened.writer_fence(), 8);
}

#[cfg(unix)]
#[test]
fn persistent_journal_requires_an_ordinary_final_entry() {
    let directory = tempdir().expect("tempdir");
    let journal = directory.path().join("journal");
    let alias = directory.path().join("alias");
    let wrong_kind = directory.path().join("directory");
    let parent = parent();
    let plan = plan(&parent);
    let handoff = digest("handoff");
    let owner = CellSplitMigrationOwnerV1::create_persistent(
        &journal,
        plan.clone(),
        handoff,
        parent,
        children(),
    )
    .expect("valid journal");
    std::os::unix::fs::symlink(&journal, &alias).expect("create fixture alias");
    std::fs::create_dir(&wrong_kind).expect("create wrong-kind entry");

    for invalid in [&alias, &wrong_kind] {
        assert!(matches!(
            CellSplitMigrationOwnerV1::reopen_persistent(
                invalid,
                plan.clone(),
                handoff,
                children(),
            ),
            Err(CellSplitMigrationError::JournalIo),
        ));
    }

    let reopened =
        CellSplitMigrationOwnerV1::reopen_persistent(&journal, plan, handoff, children())
            .expect("regular journal remains readable");
    assert_eq!(reopened.journal_head(), owner.journal_head());
}

#[test]
fn rejected_migration_preserves_durable_state_in_every_phase() {
    for phase in [
        CellSplitPhaseV1::Committed,
        CellSplitPhaseV1::RolledBack,
        CellSplitPhaseV1::Empty,
        CellSplitPhaseV1::Prepared,
        CellSplitPhaseV1::Migrating,
        CellSplitPhaseV1::Quarantined,
    ] {
        let directory = tempdir().expect("tempdir");
        let path = directory.path().join("cell-split.journal");
        let parent = parent();
        let plan = plan(&parent);
        let mut owner = CellSplitMigrationOwnerV1::create_persistent(
            &path,
            plan.clone(),
            digest("handoff"),
            parent,
            children(),
        )
        .expect("owner");
        let snapshot = if phase == CellSplitPhaseV1::Empty {
            Vec::new()
        } else {
            owner.snapshot(generation(/*value*/ 7)).expect("snapshot")
        };
        match phase {
            CellSplitPhaseV1::Committed | CellSplitPhaseV1::RolledBack => {
                owner
                    .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
                    .expect("migration");
                if phase == CellSplitPhaseV1::RolledBack {
                    owner
                        .rollback(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
                        .expect("rollback");
                }
            }
            CellSplitPhaseV1::Migrating => {
                owner.set_failpoint(CellSplitFailPointV1::Child("child-b".to_owned()));
                assert!(
                    owner
                        .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
                        .is_err()
                );
            }
            CellSplitPhaseV1::Quarantined => {
                owner.set_failpoint(CellSplitFailPointV1::Rollback);
                assert!(
                    owner
                        .rollback(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
                        .is_err()
                );
            }
            CellSplitPhaseV1::Empty | CellSplitPhaseV1::Prepared => {}
        }
        assert_eq!(owner.phase(), phase);
        let before = (
            owner.state().clone(),
            owner.phase(),
            owner.writer_fence(),
            owner.journal_head(),
            fs::read(&path).expect("journal before rejection"),
        );
        let invalid_snapshot = [snapshot.as_slice(), b"unexpected"].concat();
        let mut rejected = vec![
            (
                invalid_snapshot.as_slice(),
                generation(/*value*/ 7),
                generation(/*value*/ 8),
            ),
            (
                snapshot.as_slice(),
                generation(/*value*/ 6),
                generation(/*value*/ 8),
            ),
            (
                snapshot.as_slice(),
                generation(/*value*/ 7),
                generation(/*value*/ 9),
            ),
        ];
        if phase != CellSplitPhaseV1::Prepared {
            rejected.push((
                snapshot.as_slice(),
                generation(/*value*/ 7),
                generation(/*value*/ 8),
            ));
        }
        for (snapshot, predecessor, candidate) in rejected {
            assert!(owner.migrate(snapshot, predecessor, candidate).is_err());
            assert_eq!(
                (
                    owner.state().clone(),
                    owner.phase(),
                    owner.writer_fence(),
                    owner.journal_head(),
                    fs::read(&path).expect("journal after rejection"),
                ),
                before,
                "rejected migration changed the {phase:?} owner or its durable journal"
            );
        }
        drop(owner);
        let reopened = CellSplitMigrationOwnerV1::reopen_persistent(
            &path,
            plan,
            digest("handoff"),
            children(),
        )
        .expect("reopen after rejected migration");
        let expected_phase = match phase {
            CellSplitPhaseV1::Prepared
            | CellSplitPhaseV1::Migrating
            | CellSplitPhaseV1::Quarantined => CellSplitPhaseV1::Quarantined,
            CellSplitPhaseV1::Empty
            | CellSplitPhaseV1::Committed
            | CellSplitPhaseV1::RolledBack => phase,
        };
        assert_eq!(
            (reopened.state(), reopened.phase(), reopened.journal_head()),
            (&before.0, expected_phase, before.3)
        );
        assert_eq!(fs::read(&path).expect("journal after reopen"), before.4);
    }
}

#[test]
fn stale_reopened_writer_loses_the_journal_cas() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("cell-split-cas.journal");
    let parent = parent();
    let plan = plan(&parent);
    let mut owner = CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan.clone(),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner");
    let mut stale =
        CellSplitMigrationOwnerV1::reopen_persistent(&path, plan, digest("handoff"), children())
            .expect("stale reopen");
    let _snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
    assert!(stale.snapshot(generation(/*value*/ 7)).is_err());
}

#[test]
fn concurrent_writers_cannot_replace_the_same_journal_head() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("cell-split-cas.journal");
    let initial = parent();
    let plan = plan(&initial);
    CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan.clone(),
        digest("handoff"),
        initial,
        children(),
    )
    .expect("owner");
    let barrier = std::sync::Barrier::new(2);
    std::thread::scope(|scope| {
        let write = || {
            let mut owner = CellSplitMigrationOwnerV1::reopen_persistent(
                &path,
                plan.clone(),
                digest("handoff"),
                children(),
            )
            .expect("reopen at the same head");
            barrier.wait();
            owner.snapshot(generation(/*value*/ 7)).is_ok()
        };
        let first = scope.spawn(write);
        let second = scope.spawn(write);
        assert_ne!(
            first.join().expect("first writer"),
            second.join().expect("second writer"),
        );
    });
}

#[test]
fn an_existing_writer_does_not_recreate_a_missing_journal() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("cell-split-missing.journal");
    let initial = parent();
    let mut owner = CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan(&initial),
        digest("handoff"),
        initial,
        children(),
    )
    .expect("owner");
    std::fs::remove_file(&path).expect("remove temporary fixture journal");
    assert!(owner.snapshot(generation(/*value*/ 7)).is_err());
    assert!(!path.exists());
}

#[test]
fn stale_writer_and_immutable_weight_bindings_are_rejected() {
    let parent = parent();
    let mut stale_plan = plan(&parent);
    stale_plan.predecessor_writer_fence = 6;
    assert!(matches!(
        CellSplitMigrationOwnerV1::new_in_memory(
            stale_plan,
            digest("handoff"),
            parent.clone(),
            children(),
        ),
        Err(CellSplitMigrationError::InvalidPlan("generation/fence"))
    ));

    let original_plan = plan(&parent);
    let mut changed = parent;
    changed.selected_weights = digest("other-weights");
    assert!(matches!(
        CellSplitMigrationOwnerV1::new_in_memory(
            original_plan,
            digest("handoff"),
            changed,
            children(),
        ),
        Err(CellSplitMigrationError::InvalidState("parent checkpoint"))
    ));
}

#[test]
fn missing_child_is_rejected_before_any_snapshot() {
    let parent = parent();
    let callbacks = vec![Box::new(FixtureChild {
        id: "child-a".to_owned(),
        fail: false,
    }) as Box<dyn CellSplitChildMigrationV1>];
    assert!(matches!(
        CellSplitMigrationOwnerV1::new_in_memory(
            plan(&parent),
            digest("handoff"),
            parent,
            callbacks,
        ),
        Err(CellSplitMigrationError::PartialChild { child_id }) if child_id == "child-b"
    ));
}

#[test]
fn stale_snapshot_is_rejected_without_mutating_the_parent() {
    let parent = parent();
    let original = parent.clone();
    let mut owner = CellSplitMigrationOwnerV1::new_in_memory(
        plan(&parent),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner");
    let snapshot = owner.snapshot(generation(/* value */ 7)).expect("snapshot");
    let mut stale = snapshot.clone();
    stale.push(/* value */ b' ');
    assert!(
        owner
            .migrate(&stale, generation(/* value */ 7), generation(/* value */ 8))
            .is_err()
    );
    assert_eq!(owner.state().parent, original);
    assert!(
        owner
            .rollback(
                &snapshot,
                generation(/* value */ 7),
                generation(/* value */ 8)
            )
            .is_ok()
    );
}

#[test]
fn retained_journal_rejects_changed_plan_or_handoff_before_and_after_commit() {
    type PlanMutation = fn(&mut CellSplitPlanV1);
    let changes: [(&str, PlanMutation); 5] = [
        ("migration", |value| {
            value.migration_digest = digest("other-migration")
        }),
        ("rollback", |value| {
            value.rollback_digest = digest("other-rollback")
        }),
        ("candidate", |value| {
            value.children[0].candidate_weights = digest("other-candidate");
        }),
        ("transform", |value| {
            value.children[0].transform_digest = digest("other-transform");
        }),
        ("child order", |value| value.children.reverse()),
    ];
    for committed in [false, true] {
        let directory = tempdir().expect("tempdir");
        let path = directory.path().join("bound-split.journal");
        let initial = parent();
        let original_plan = plan(&initial);
        let mut owner = CellSplitMigrationOwnerV1::create_persistent(
            &path,
            original_plan.clone(),
            digest("handoff"),
            initial,
            children(),
        )
        .expect("owner");
        if committed {
            let snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
            owner
                .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
                .expect("migration");
        }
        let expected_state = owner.state().clone();
        drop(owner);
        let original_bytes = std::fs::read(&path).expect("journal");
        for (name, change) in changes {
            let mut changed = original_plan.clone();
            change(&mut changed);
            assert_eq!(
                CellSplitMigrationOwnerV1::reopen_persistent(
                    &path,
                    changed,
                    digest("handoff"),
                    children(),
                )
                .map(|_| ()),
                Err(CellSplitMigrationError::JournalBinding),
                "changed {name}; committed={committed}",
            );
        }
        assert_eq!(
            CellSplitMigrationOwnerV1::reopen_persistent(
                &path,
                original_plan.clone(),
                digest("other-handoff"),
                children(),
            )
            .map(|_| ()),
            Err(CellSplitMigrationError::JournalBinding),
        );
        assert_eq!(
            std::fs::read(&path).expect("unchanged journal"),
            original_bytes
        );
        let mut reopened = CellSplitMigrationOwnerV1::reopen_persistent(
            &path,
            original_plan,
            digest("handoff"),
            children(),
        )
        .expect("original binding remains usable");
        assert_eq!(reopened.state(), &expected_state);
        if !committed {
            let snapshot = reopened
                .snapshot(generation(/*value*/ 7))
                .expect("cold snapshot");
            reopened
                .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
                .expect("cold migration");
            reopened
                .rollback(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
                .expect("cold rollback");
            assert_eq!(reopened.state(), &expected_state);
        }
    }
}

#[test]
fn writer_rechecks_handoff_binding_even_when_journal_head_is_unchanged() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("bound-cas.journal");
    let initial = parent();
    let mut owner = CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan(&initial),
        digest("handoff"),
        initial,
        children(),
    )
    .expect("owner");
    let mut changed: PersistedEnvelope =
        serde_json::from_slice(&std::fs::read(&path).expect("journal")).expect("envelope");
    changed.handoff_plan_digest = digest("other-handoff").to_string();
    changed.witness.clear();
    changed.witness =
        Digest32::of_bytes(&serde_json::to_vec(&changed).expect("unsigned")).to_string();
    let changed_bytes = serde_json::to_vec(&changed).expect("changed envelope");
    std::fs::write(&path, &changed_bytes).expect("replace fixture journal");
    assert!(owner.snapshot(generation(/*value*/ 7)).is_err());
    assert_eq!(
        std::fs::read(&path).expect("retained journal"),
        changed_bytes
    );
}

#[test]
fn legacy_journal_without_plan_identity_is_preserved_and_refused() {
    #[derive(serde::Serialize)]
    struct LegacyEnvelopeV1 {
        version: u64,
        sequence: u64,
        phase: String,
        writer_fence: u64,
        head: String,
        state: persistence::PersistedCommittedState,
        witness: String,
    }

    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("legacy.journal");
    let initial = parent();
    let original_plan = plan(&initial);
    let persisted = encode_state(
        &CellSplitCommittedStateV1 {
            parent: initial,
            children: Vec::new(),
        },
        /* parameter_bundle_owner */ None,
    )
    .expect("legacy state");
    let record = serde_json::to_vec(&(1_u64, "empty", &persisted)).expect("legacy record");
    let mut legacy = LegacyEnvelopeV1 {
        version: 1,
        sequence: 1,
        phase: "empty".to_owned(),
        writer_fence: 7,
        head: Digest32::of_parts(&[Digest32::ZERO.as_array(), &record]).to_string(),
        state: persisted,
        witness: String::new(),
    };
    legacy.witness =
        Digest32::of_bytes(&serde_json::to_vec(&legacy).expect("legacy unsigned")).to_string();
    let bytes = serde_json::to_vec(&legacy).expect("legacy bytes");
    std::fs::write(&path, &bytes).expect("legacy journal");
    assert_eq!(
        CellSplitMigrationOwnerV1::reopen_persistent(
            &path,
            original_plan,
            digest("handoff"),
            children(),
        )
        .map(|_| ()),
        Err(CellSplitMigrationError::UnsupportedJournalVersion { version: 1 }),
    );
    assert_eq!(std::fs::read(&path).expect("legacy retained"), bytes);
}

#[test]
fn generation_exhaustion_refuses_a_saturated_split() {
    let mut initial = parent();
    initial.checkpoint.generation = u64::MAX;
    initial.cache_generation = u64::MAX;
    let mut exhausted = plan(&initial);
    exhausted.parent_generation = u64::MAX;
    exhausted.candidate_generation = u64::MAX;
    exhausted.predecessor_writer_fence = u64::MAX;
    exhausted.successor_writer_fence = u64::MAX;
    assert_eq!(
        CellSplitMigrationOwnerV1::new_in_memory(
            exhausted,
            digest("handoff"),
            initial,
            children(),
        )
        .map(|_| ()),
        Err(CellSplitMigrationError::InvalidPlan("generation/fence")),
    );
}

#[test]
fn final_representable_generation_still_migrates_and_rolls_back() {
    let mut initial = parent();
    initial.checkpoint.generation = u64::MAX - 1;
    initial.cache_generation = u64::MAX - 1;
    let mut last = plan(&initial);
    last.parent_generation = u64::MAX - 1;
    last.candidate_generation = u64::MAX;
    last.predecessor_writer_fence = u64::MAX - 1;
    last.successor_writer_fence = u64::MAX;
    let mut owner =
        CellSplitMigrationOwnerV1::new_in_memory(last, digest("handoff"), initial, children())
            .expect("last successor");
    let original = owner.state().clone();
    let predecessor = generation(u64::MAX - 1);
    let candidate = generation(u64::MAX);
    let snapshot = owner.snapshot(predecessor).expect("snapshot");
    owner
        .migrate(&snapshot, predecessor, candidate)
        .expect("last migration");
    assert_eq!(owner.writer_fence(), u64::MAX);
    owner
        .rollback(&snapshot, predecessor, candidate)
        .expect("rollback");
    assert_eq!(owner.state(), &original);
}

#[test]
fn persistent_split_creates_nested_directories_and_reopens_committed() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("new/owner/cell-split.journal");
    let parent = parent();
    let plan = plan(&parent);
    let mut owner = CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan.clone(),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner in new directories");
    let snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
    owner
        .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
        .expect("migration");
    let bytes = fs::read(&path).expect("committed bytes");
    let reopened =
        CellSplitMigrationOwnerV1::reopen_persistent(&path, plan, digest("handoff"), children())
            .expect("reopen");
    assert_eq!(reopened.state(), owner.state());
    assert_eq!(reopened.phase(), CellSplitPhaseV1::Committed);
    assert_eq!(reopened.journal_head(), owner.journal_head());
    assert_eq!(fs::read(&path).expect("unchanged journal"), bytes);
}

#[cfg(target_os = "linux")]
fn directory_sync_fault(directory: &Path, phase: &str) -> PathBuf {
    let marker = directory.join(".hepta-cell-split-fsync-fault");
    fs::write(&marker, phase).expect("arm filesystem fault");
    marker
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires the qualification directory-fsync fault interposer"]
fn audit_directory_sync_error_refuses_create_and_reopen() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("cell-split.journal");
    let marker = directory_sync_fault(directory.path(), "empty");
    let parent = parent();
    let plan = plan(&parent);
    let result = CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan.clone(),
        digest("handoff"),
        parent,
        children(),
    );
    assert!(
        result.is_err(),
        "failed directory sync cannot acknowledge create"
    );
    let bytes = fs::read(&path).expect("rename completed before the failure");
    assert!(
        CellSplitMigrationOwnerV1::reopen_persistent(
            &path,
            plan.clone(),
            digest("handoff"),
            children(),
        )
        .is_err()
    );
    fs::remove_file(marker).expect("clear filesystem fault");
    let reopened =
        CellSplitMigrationOwnerV1::reopen_persistent(&path, plan, digest("handoff"), children())
            .expect("reconcile the same visible envelope");
    assert_eq!(reopened.phase(), CellSplitPhaseV1::Empty);
    assert_eq!(fs::read(&path).expect("unchanged journal"), bytes);
    assert!(
        directory
            .path()
            .join(".hepta-cell-split-fsync-observed")
            .exists()
    );
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires the qualification directory-fsync fault interposer"]
fn audit_directory_sync_error_quarantines_prepare() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("cell-split.journal");
    let parent = parent();
    let plan = plan(&parent);
    let mut owner = CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan.clone(),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner");
    let acknowledged_head = owner.journal_head();
    let marker = directory_sync_fault(directory.path(), "prepared");
    assert!(
        owner.snapshot(generation(/*value*/ 7)).is_err(),
        "failed directory sync cannot acknowledge prepare"
    );
    assert!(owner.is_quarantined());
    assert_eq!(owner.journal_head(), acknowledged_head);
    let bytes = fs::read(&path).expect("published prepared envelope");
    assert!(
        owner
            .migrate(&[], generation(/*value*/ 7), generation(/*value*/ 8))
            .is_err()
    );
    assert!(
        owner
            .rollback(&[], generation(/*value*/ 7), generation(/*value*/ 8))
            .is_err()
    );
    assert_eq!(
        fs::read(&path).expect("no retry from uncertain owner"),
        bytes
    );
    fs::remove_file(marker).expect("clear filesystem fault");
    let reopened =
        CellSplitMigrationOwnerV1::reopen_persistent(&path, plan, digest("handoff"), children())
            .expect("reopen prepared envelope");
    assert!(reopened.is_quarantined());
    assert_eq!(fs::read(&path).expect("unchanged journal"), bytes);
    assert!(
        directory
            .path()
            .join(".hepta-cell-split-fsync-observed")
            .exists()
    );
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires the qualification directory-fsync fault interposer"]
fn audit_directory_sync_error_quarantines_commit() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("cell-split.journal");
    let parent = parent();
    let plan = plan(&parent);
    let mut owner = CellSplitMigrationOwnerV1::create_persistent(
        &path,
        plan.clone(),
        digest("handoff"),
        parent,
        children(),
    )
    .expect("owner");
    let snapshot = owner.snapshot(generation(/*value*/ 7)).expect("snapshot");
    let marker = directory_sync_fault(directory.path(), "committed");
    assert!(
        owner
            .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
            .is_err(),
        "failed directory sync cannot acknowledge commit"
    );
    assert!(owner.is_quarantined());
    let bytes = fs::read(&path).expect("published committed envelope");
    let envelope: PersistedEnvelope = serde_json::from_slice(&bytes).expect("envelope");
    validate_envelope(&envelope).expect("complete renamed envelope");
    assert_eq!(
        decode_phase(&envelope.phase),
        Ok(CellSplitPhaseV1::Committed)
    );
    assert_eq!(
        decode_state(&envelope.state).expect("state").0,
        *owner.state()
    );
    assert!(
        owner
            .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
            .is_err()
    );
    assert!(
        owner
            .rollback(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
            .is_err()
    );
    assert_eq!(fs::read(&path).expect("no uncertain-owner rewrite"), bytes);
    assert!(
        CellSplitMigrationOwnerV1::reopen_persistent(
            &path,
            plan.clone(),
            digest("handoff"),
            children(),
        )
        .is_err()
    );
    fs::remove_file(marker).expect("clear filesystem fault");
    let reopened =
        CellSplitMigrationOwnerV1::reopen_persistent(&path, plan, digest("handoff"), children())
            .expect("reconcile committed envelope");
    assert_eq!(reopened.phase(), CellSplitPhaseV1::Committed);
    assert_eq!(reopened.state(), owner.state());
    assert_eq!(fs::read(&path).expect("unchanged journal"), bytes);
    assert!(
        directory
            .path()
            .join(".hepta-cell-split-fsync-observed")
            .exists()
    );
}

#[cfg(target_os = "linux")]
#[test]
#[ignore = "requires the qualification directory-fsync fault interposer"]
fn audit_directory_sync_error_checks_ancestry_on_create_and_reopen() {
    let directory = tempdir().expect("tempdir");
    let path = directory.path().join("new/owner/cell-split.journal");
    let parent = parent();
    let plan = plan(&parent);
    let marker = directory_sync_fault(directory.path(), "any");
    assert!(
        CellSplitMigrationOwnerV1::create_persistent(
            &path,
            plan.clone(),
            digest("handoff"),
            parent,
            children(),
        )
        .is_err(),
        "a new directory chain cannot be acknowledged before ancestor sync"
    );
    fs::remove_file(marker).expect("clear ancestor fault");
    let mut owner = CellSplitMigrationOwnerV1::reopen_persistent(
        &path,
        plan.clone(),
        digest("handoff"),
        children(),
    )
    .expect("reconcile and establish the existing directory chain");

    let marker = directory_sync_fault(directory.path(), "any");
    let snapshot = owner
        .snapshot(generation(/*value*/ 7))
        .expect("only the already established immediate parent changes");
    owner
        .migrate(&snapshot, generation(/*value*/ 7), generation(/*value*/ 8))
        .expect("candidate commit after immediate-parent synchronization");
    let state = owner.state().clone();
    let bytes = fs::read(&path).expect("committed envelope");
    drop(owner);
    assert!(
        CellSplitMigrationOwnerV1::reopen_persistent(
            &path,
            plan.clone(),
            digest("handoff"),
            children(),
        )
        .is_err(),
        "reopen must establish ancestry again instead of trusting sequence"
    );
    assert_eq!(fs::read(&path).expect("unchanged journal"), bytes);
    fs::remove_file(marker).expect("clear ancestor fault");
    let reopened =
        CellSplitMigrationOwnerV1::reopen_persistent(&path, plan, digest("handoff"), children())
            .expect("reconcile the same committed envelope");
    assert_eq!(reopened.state(), &state);
    assert_eq!(reopened.phase(), CellSplitPhaseV1::Committed);
    assert_eq!(fs::read(&path).expect("unchanged journal"), bytes);
    let observed = fs::read_to_string(directory.path().join(".hepta-cell-split-fsync-observed"))
        .expect("ancestor sync faults were reached");
    assert_eq!(observed.lines().count(), 2);
}
