//! Synthetic functional qualification, not an observed encoder training result.
use super::*;
use crate::EpisodeWorkAccountV1;
use codex_hepta_bellman_operator::WorkControlV1;
use pretty_assertions::assert_eq;

#[path = "task_loss_training_fixture.rs"]
mod fixture;
use fixture::*;

#[test]
fn actual_loss_graph_credit_update_reload_and_heldout_share_one_private_account() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let original = head.manifest_sha256();
    let (training_model, training) =
        freeze(&account, &head, TaskLossSplitV1::Training, "train", 1.0);
    let (heldout_model, heldout) =
        freeze(&account, &head, TaskLossSplitV1::Heldout, "heldout", 0.5);
    let dataset_work = training.charged_work_units() + heldout.charged_work_units();
    let request = contract(&head, &training, &heldout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    must(owner.propose(
        &head,
        &training_model,
        &heldout_model,
        training,
        heldout,
        request,
    ));
    let out = owner.progress();
    assert!(out.completed() && out.first_error().is_none());
    assert_eq!(
        out.decision(),
        Some(TaskLossDecisionV1::EligibleShadowCandidate)
    );
    assert_eq!(out.training_losses().len(), 2);
    assert_eq!(out.pullbacks().len(), 2);
    assert_eq!(out.baseline_heldout_losses().len(), 2);
    assert_eq!(out.candidate_heldout_losses().len(), 2);
    let training_graph = out.training_graph().unwrap();
    assert_eq!(
        out.credit().graph_digest(),
        training_graph.progress().graph_digest()
    );
    for (pullback, assessed) in out.pullbacks().iter().zip(out.training_losses()) {
        assert!(pullback.completed());
        assert_eq!(
            pullback.graph_digest(),
            training_graph.progress().graph_digest()
        );
        assert_eq!(
            pullback.numeric_progress().native_prediction(),
            assessed.native_prediction()
        );
        assert_eq!(
            pullback.numeric_progress().binding().unwrap().authority,
            "DENY_ALL"
        );
    }
    let artifact = out.update().candidate().unwrap();
    let reloaded = must(artifact.load());
    assert_eq!(artifact.base_manifest_digest(), original);
    assert_ne!(reloaded.manifest_sha256(), original);
    assert_eq!(reloaded.feature_identity(), head.feature_identity());
    assert_eq!(head.manifest_sha256(), original);
    let compared = out.comparison().unwrap();
    assert_eq!(compared.row_count, 2);
    assert_eq!(
        (
            compared.baseline_class_errors,
            compared.candidate_class_errors
        ),
        (0, 0)
    );
    assert_eq!(
        (compared.baseline_accepted, compared.candidate_accepted),
        (2, 2)
    );
    assert!(compared.candidate.lower > compared.baseline.upper);
    let heldout_graph_work = out.baseline_heldout_graph().unwrap().local_spent_units()
        + out.candidate_heldout_graph().unwrap().local_spent_units();
    let expected_work = dataset_work
        + 1
        + out.local_work_units()
        + training_graph.local_spent_units()
        + heldout_graph_work;
    assert_eq!(account.snapshot().spent_units, expected_work);
    assert_eq!(owner.work_snapshot(), account.snapshot());
    assert_eq!(account.snapshot().issued_counters, 6);
    assert!(account.snapshot().spent_units < 200_000_000);
    assert!(account.snapshot().first_failure.is_none());
    println!(
        "task_loss_fixture_actual work={} counters={} train_rows=2 heldout_rows=2 changed_words={}",
        account.snapshot().spent_units,
        account.snapshot().issued_counters,
        artifact.changed_words().len(),
    );
}

#[test]
fn changed_fixed_objective_rejects_before_any_head_forward() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let (tm, train) = freeze(&account, &head, TaskLossSplitV1::Training, "train", 1.0);
    let (hm, holdout) = freeze(&account, &head, TaskLossSplitV1::Heldout, "heldout", 0.5);
    let mut request = contract(&head, &train, &holdout);
    request.objective_digest = hash("another-goal");
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    assert_eq!(
        owner.propose(&head, &tm, &hm, train, holdout, request),
        Err(TaskLossTrainingErrorV1::Context)
    );
    assert!(owner.progress().training_losses().is_empty());
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn wrong_immutable_model_preserves_actual_forward_prefix_and_fences_account() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let (_tm, train) = freeze(&account, &head, TaskLossSplitV1::Training, "train", 1.0);
    let (hm, holdout) = freeze(&account, &head, TaskLossSplitV1::Heldout, "heldout", 0.5);
    let request = contract(&head, &train, &holdout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    assert!(matches!(
        owner.propose(&head, &hm, &hm, train, holdout, request),
        Err(TaskLossTrainingErrorV1::Graph(_)),
    ));
    assert_eq!(owner.progress().training_losses().len(), 2);
    assert!(
        owner
            .progress()
            .training_losses()
            .iter()
            .all(TaskHeadLossProgressV1::completed)
    );
    assert!(owner.progress().pullbacks().is_empty());
    assert!(!owner.progress().completed());
    assert!(account.snapshot().first_failure.is_some());
    let spent = account.snapshot().spent_units;
    assert!(TaskLossTrainingOwnerV1::new(&account).is_err());
    assert_eq!(account.snapshot().spent_units, spent);
}

#[test]
fn old_base_payload_cannot_be_substituted_under_a_frozen_contract() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let changed_head = fixture::head(/*slope*/ 0.25);
    let (tm, train) = freeze(&account, &head, TaskLossSplitV1::Training, "train", 1.0);
    let (hm, holdout) = freeze(&account, &head, TaskLossSplitV1::Heldout, "heldout", 0.5);
    let request = contract(&head, &train, &holdout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    assert_eq!(
        owner.propose(&changed_head, &tm, &hm, train, holdout, request),
        Err(TaskLossTrainingErrorV1::Payload),
    );
    assert!(owner.progress().training_losses().is_empty());
}

#[test]
fn roles_and_source_overlap_do_not_turn_heldout_rows_into_training() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let (tm, train) = freeze(&account, &head, TaskLossSplitV1::Heldout, "train", 1.0);
    let (hm, holdout) = freeze(&account, &head, TaskLossSplitV1::Training, "heldout", 0.5);
    let request = contract(&head, &train, &holdout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    assert_eq!(
        owner.propose(&head, &tm, &hm, train, holdout, request),
        Err(TaskLossTrainingErrorV1::Split),
    );
    assert!(owner.progress().training_losses().is_empty());

    let account = fixture::account();
    let (tm, train) = freeze(&account, &head, TaskLossSplitV1::Training, "same", 1.0);
    let (hm, holdout) = freeze(&account, &head, TaskLossSplitV1::Heldout, "same", 0.5);
    let request = contract(&head, &train, &holdout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    assert_eq!(
        owner.propose(&head, &tm, &hm, train, holdout, request),
        Err(TaskLossTrainingErrorV1::Split),
    );
    assert!(owner.progress().training_losses().is_empty());
}

#[test]
fn fixed_target_binding_catches_label_edit_before_training() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let (tm, graph, rows) = parts("train", /*feature_scale*/ 1.0);
    let before = must(FrozenTaskLossDatasetV1::new(
        &account,
        context(),
        TaskLossSplitV1::Training,
        head.feature_identity().clone(),
        graph.clone(),
        rows.clone(),
    ));
    let (hm, holdout) = freeze(&account, &head, TaskLossSplitV1::Heldout, "heldout", 0.5);
    let request = contract(&head, &before, &holdout);
    let mut changed = rows;
    changed[0].target_class = 1;
    let changed = must(FrozenTaskLossDatasetV1::new(
        &account,
        context(),
        TaskLossSplitV1::Training,
        head.feature_identity().clone(),
        graph,
        changed,
    ));
    assert_ne!(changed.binding_digest(), before.binding_digest());
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    assert_eq!(
        owner.propose(&head, &tm, &hm, changed, holdout, request),
        Err(TaskLossTrainingErrorV1::Dataset),
    );
    assert!(owner.progress().training_losses().is_empty());
}

#[test]
fn dataset_rejects_missing_terminal_or_preassessed_caller_value() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let (_, graph, mut rows) = parts("train", /*feature_scale*/ 1.0);
    rows.pop();
    assert!(matches!(
        FrozenTaskLossDatasetV1::new(
            &account,
            context(),
            TaskLossSplitV1::Training,
            head.feature_identity().clone(),
            graph,
            rows,
        ),
        Err(TaskLossTrainingErrorV1::Dataset),
    ));
    assert!(account.snapshot().spent_units > 0);
    assert!(account.snapshot().first_failure.is_some());

    let account = fixture::account();
    let (_, mut graph, rows) = parts("train", /*feature_scale*/ 1.0);
    graph.nodes[1].kind = crate::RiccatiGraphNodeKindV1::Terminal {
        gross_assessment_q32: codex_hepta_types::FixedQ32::from_raw(-Q),
        evidence_digest: task_loss_placeholder_digest_v1(),
    };
    assert!(matches!(
        FrozenTaskLossDatasetV1::new(
            &account,
            context(),
            TaskLossSplitV1::Training,
            head.feature_identity().clone(),
            graph,
            rows,
        ),
        Err(TaskLossTrainingErrorV1::Dataset),
    ));
}

#[test]
fn wrong_graph_context_and_foreign_account_cannot_supply_a_terminal_credit() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let (_, mut graph, rows) = parts("train", /*feature_scale*/ 1.0);
    graph.query_digest = hash("unrelated-query");
    assert!(matches!(
        FrozenTaskLossDatasetV1::new(
            &account,
            context(),
            TaskLossSplitV1::Training,
            head.feature_identity().clone(),
            graph,
            rows,
        ),
        Err(TaskLossTrainingErrorV1::Context),
    ));

    let owner_account = fixture::account();
    let foreign = fixture::account();
    let (tm, train) = freeze(&foreign, &head, TaskLossSplitV1::Training, "train", 1.0);
    let (hm, holdout) = freeze(
        &owner_account,
        &head,
        TaskLossSplitV1::Heldout,
        "heldout",
        0.5,
    );
    let request = contract(&head, &train, &holdout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&owner_account));
    assert_eq!(
        owner.propose(&head, &tm, &hm, train, holdout, request),
        Err(TaskLossTrainingErrorV1::Context),
    );
    assert!(owner.progress().training_losses().is_empty());
    assert!(foreign.snapshot().first_failure.is_none());
    assert!(owner_account.snapshot().first_failure.is_some());
}

#[test]
fn cancellation_after_freeze_retains_work_and_prevents_all_forward_entry() {
    let (control, cancellation) = must(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ 200_000_000,
    ));
    let account = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(control);
    let head = head(/*slope*/ 0.125);
    let (tm, train) = freeze(&account, &head, TaskLossSplitV1::Training, "train", 1.0);
    let (hm, holdout) = freeze(&account, &head, TaskLossSplitV1::Heldout, "heldout", 0.5);
    let request = contract(&head, &train, &holdout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    let before = account.snapshot().spent_units;
    cancellation.cancel();
    assert!(matches!(
        owner.propose(&head, &tm, &hm, train, holdout, request),
        Err(TaskLossTrainingErrorV1::Work(_)),
    ));
    assert!(owner.progress().training_losses().is_empty());
    assert_eq!(account.snapshot().spent_units, before);
    assert_eq!(owner.progress().local_work_units(), 0);
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn shared_budget_refuses_forward_precharge_without_reset_or_refund() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let (tm, train) = freeze(&account, &head, TaskLossSplitV1::Training, "train", 1.0);
    let (hm, holdout) = freeze(&account, &head, TaskLossSplitV1::Heldout, "heldout", 0.5);
    let request = contract(&head, &train, &holdout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    // Real admission in another private scope of this SAME account; no report
    // import or modified counter manufactures the nearly exhausted episode.
    let mut earlier_work = must(account.counter());
    let remaining = account.snapshot().maximum_units - account.snapshot().spent_units;
    must(earlier_work.charge(remaining - 1024));
    let before = account.snapshot().spent_units;
    assert!(matches!(
        owner.propose(&head, &tm, &hm, train, holdout, request),
        Err(TaskLossTrainingErrorV1::Work(_)),
    ));
    assert_eq!(owner.progress().local_work_units(), 1024);
    assert!(owner.progress().training_losses().is_empty());
    assert_eq!(account.snapshot().spent_units, before + 1024);
    assert_eq!(account.snapshot().first_rejected_units, Some(2048));
    let failure = account.snapshot().first_failure;
    assert!(TaskLossTrainingOwnerV1::new(&account).is_err());
    assert_eq!(account.snapshot().first_failure, failure);
}

#[test]
fn heldout_target_error_retains_real_candidate_and_completed_training_prefix() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let (tm, train) = freeze(&account, &head, TaskLossSplitV1::Training, "train", 1.0);
    let (hm, graph, mut rows) = parts("heldout", /*feature_scale*/ 0.5);
    rows[0].target_class = 2; // Within dataset cap, outside this actual two-class Head.
    let holdout = must(FrozenTaskLossDatasetV1::new(
        &account,
        context(),
        TaskLossSplitV1::Heldout,
        head.feature_identity().clone(),
        graph,
        rows,
    ));
    let request = contract(&head, &train, &holdout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    assert_eq!(
        owner.propose(&head, &tm, &hm, train, holdout, request),
        Err(TaskLossTrainingErrorV1::HeadLoss(
            TaskHeadLossErrorV1::Target
        )),
    );
    let out = owner.progress();
    assert!(out.training_graph().unwrap().solution().is_some());
    assert!(out.credit().completed() && out.update().completed());
    assert!(out.update().candidate().is_some());
    must(out.update().candidate().unwrap().load());
    assert_eq!(out.baseline_heldout_losses().len(), 1);
    assert!(
        out.baseline_heldout_losses()[0]
            .native_prediction()
            .is_none()
    );
    assert!(out.candidate_heldout_losses().is_empty());
    assert!(!out.completed());
    assert!(out.decision().is_none() && out.comparison().is_none());
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn actual_heldout_loss_can_reject_a_completed_training_step() {
    let account = account();
    let head = head(/*slope*/ 0.125);
    let (tm, train) = freeze(&account, &head, TaskLossSplitV1::Training, "train", 1.0);
    let (hm, graph, mut rows) = parts("heldout", /*feature_scale*/ 0.5);
    rows[0].target_class = 1;
    rows[1].target_class = 0;
    let holdout = must(FrozenTaskLossDatasetV1::new(
        &account,
        context(),
        TaskLossSplitV1::Heldout,
        head.feature_identity().clone(),
        graph,
        rows,
    ));
    let request = contract(&head, &train, &holdout);
    let mut owner = must(TaskLossTrainingOwnerV1::new(&account));
    must(owner.propose(&head, &tm, &hm, train, holdout, request));
    let out = owner.progress();
    assert!(out.completed() && out.update().candidate().is_some());
    assert_eq!(out.decision(), Some(TaskLossDecisionV1::RetainIncumbent));
    let comparison = out.comparison().unwrap();
    assert!(comparison.candidate.upper < comparison.baseline.lower);
    assert_eq!(
        (
            comparison.baseline_class_errors,
            comparison.candidate_class_errors
        ),
        (2, 2)
    );
    assert!(account.snapshot().first_failure.is_none());
}
