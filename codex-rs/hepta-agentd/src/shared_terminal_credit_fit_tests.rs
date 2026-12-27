//! Keep the observed return fixed while allocating it to two distinct objects.
//! The owner, authenticated queue, freeze, ledger and fitted means are real.
//! The action labels, credit assignments and four principals are fixtures.

use codex_hepta_bellman_operator::ArtifactCreditCellV1;
use codex_hepta_bellman_operator::TerminalCellError as Error;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::fit_artifact_credit_cell_from_owner_v1;
use codex_hepta_bellman_operator::fit_terminal_cell_from_owner_v1;
use codex_hepta_bellman_operator::freeze_terminal_cell_from_owner_v1;
use codex_hepta_bellman_operator::predict_tabular_operator_indexed_v2;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::CreditAllocationV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1 as Role;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::finalize_credit_batch;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;

use super::support::Fixture;
use super::support::decision;
use super::support::digest;
use super::support::id;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

fn now() -> u64 {
    crate::authbus_ingress::now_ms().expect("clock")
}

async fn append(owner: &Fixture, request: Request) -> Digest32 {
    let Reply::Append(receipt) = owner.handle.call(request).await.expect("append") else {
        panic!("expected append receipt")
    };
    receipt.chain_digest
}

async fn observe(owner: &Fixture, head: Digest32, outcome: AuthenticatedOutcomeV1) -> Digest32 {
    let evidence = owner
        .signing
        .sign(Role::Observer, &outcome_signing_payload_v2(&outcome));
    append(
        owner,
        Request::Outcome {
            predecessor: head,
            outcome: Box::new(outcome),
            evidence: Box::new(evidence),
        },
    )
    .await
}

async fn episode(
    owner: &Fixture,
    previous: Digest32,
    action: &str,
) -> (Digest32, AuthenticatedOutcomeV1) {
    let mut request = decision(action);
    request.selected_candidate_id = id(action);
    let evidence = owner.signing.sign(
        Role::Generator,
        &decision_signing_payload_v2(&request).expect("decision"),
    );
    let head = append(
        owner,
        Request::Decision {
            predecessor: previous,
            decision: Box::new(request.clone()),
            evidence: Box::new(evidence),
        },
    )
    .await;
    let at = now();
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id(&format!("{action}.observed")),
        outcome_id: id(&format!("{action}.outcome")),
        episode_id: request.episode_id,
        observer: owner.signing.principals[1].clone(),
        observed_at: Some(at - 20),
        value: Some(FixedQ32::ONE),
        unit_profile_digest: digest("native-reward-units"),
        support_digest: digest("owner-outcome"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: at - 10,
            expected_delay_profile_digest: digest("owner-delay"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(at - 5),
        },
    };
    (observe(owner, head, outcome.clone()).await, outcome)
}

async fn assign(
    owner: &Fixture,
    head: Digest32,
    outcome: &AuthenticatedOutcomeV1,
    recipient: &str,
) -> Digest32 {
    let batch = CreditAllocationBatchV1 {
        batch_id: id(&format!("{}.credit", outcome.outcome_id)),
        episode_id: outcome.episode_id.clone(),
        outcome_id: outcome.outcome_id.clone(),
        allocator: owner.signing.principals[3].clone(),
        terminal_outcome: FixedQ32::ONE,
        allocations: ["item.a", "item.b"]
            .into_iter()
            .map(|name| CreditAllocationV1 {
                target_id: id(name),
                credit: if name == recipient {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                },
            })
            .collect(),
        conservation_residual: FixedQ32::ZERO,
        support_digest: digest("owner-attribution"),
        finalized: true,
    };
    let finalized = finalize_credit_batch(batch.clone(), now()).expect("conserved");
    let evidence = owner.signing.sign(
        Role::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, finalized.batch_digest),
    );
    append(
        owner,
        Request::Credit {
            predecessor: head,
            batch: Box::new(batch),
            evidence: Box::new(evidence),
        },
    )
    .await
}

async fn freeze(owner: &Fixture, name: &str) -> Box<DatasetSnapshotReceiptV3> {
    let Reply::Snapshot(snapshot) = owner
        .handle
        .call(Request::Snapshot)
        .await
        .expect("snapshot")
    else {
        panic!("expected snapshot")
    };
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id(name),
        objective_digest: digest("native-objective"),
        inclusion_policy_digest: digest("terminal-allocation"),
    };
    let evidence = owner.signing.sign(
        Role::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("dataset"),
    );
    let Reply::Dataset(dataset) = owner
        .handle
        .call(Request::Freeze {
            plan,
            evidence: Box::new(evidence),
        })
        .await
        .expect("freeze")
    else {
        panic!("expected dataset")
    };
    dataset
}

fn profile() -> TerminalCellProfileV1 {
    TerminalCellProfileV1 {
        artifact_id: id("credit-fit"),
        producer_id: id("credit-estimator"),
        generation: Generation::new(1).expect("generation"),
        sensor_id: id("credit-state"),
        objective_digest: digest("native-objective"),
        run_snapshot_digest: digest("native-run-snapshot"),
        unit_profile_digest: digest("native-reward-units"),
        action_ids: vec![id("read"), id("abstain")],
        minimum_samples_per_action: 1,
    }
}

fn fit(
    owner: &Fixture,
    dataset: &DatasetSnapshotReceiptV3,
    item: &str,
) -> Result<ArtifactCreditCellV1, Error> {
    owner
        .learning
        .with_writer(|writer| {
            fit_artifact_credit_cell_from_owner_v1(writer, dataset, profile(), id(item), now())
        })
        .expect("same owner")
}

#[tokio::test]
async fn allocation_changes_fitted_means_with_identical_observed_returns() {
    let root = tempfile::tempdir().expect("temp");
    let path = root.path().join("learning");
    let epoch = now();
    let mut owner = Fixture::credit(&path, epoch, /*recover*/ false).await;
    owner.state.mark_app_server_ready().expect("ready");
    let task = owner.start();
    let (head, first) = episode(&owner, Digest32::ZERO, "read").await;
    let head = assign(&owner, head, &first, "item.a").await;
    let (head, second) = episode(&owner, head, "abstain").await;
    let early = freeze(&owner, "without-last-credit").await;
    assert!(matches!(
        fit(&owner, &early, "item.a"),
        Err(Error::Unsupported("missing credit episode"))
    ));
    let _head = assign(&owner, head, &second, "item.b").await;
    let dataset = freeze(&owner, "full-credit").await;
    assert_eq!(dataset.snapshot.source_record_digests.len(), 6);
    assert!(matches!(
        fit(&owner, &dataset, "item.c"),
        Err(Error::Unsupported("credit target absent"))
    ));
    let a = fit(&owner, &dataset, "item.a").expect("item a");
    let b = fit(&owner, &dataset, "item.b").expect("item b");
    owner
        .learning
        .with_writer(|writer| {
            let at = now();
            let frozen = freeze_terminal_cell_from_owner_v1(writer, &dataset, profile(), at)
                .expect("terminal freeze");
            let terminal =
                fit_terminal_cell_from_owner_v1(writer, frozen, at).expect("terminal fit");
            for (action, expected) in [
                ("read", [FixedQ32::ONE, FixedQ32::ZERO]),
                ("abstain", [FixedQ32::ZERO, FixedQ32::ONE]),
            ] {
                let x = a.estimate(writer, &id(action), at).expect("item a");
                let y = b.estimate(writer, &id(action), at).expect("item b");
                assert_eq!([x.value, y.value], expected);
                assert_eq!(x.authority, AuthorityPosture::DENY_ALL);
                assert_eq!(x.target_artifact_id, id("item.a"));
                assert_eq!(x.dataset_digest, dataset.snapshot.dataset_digest);
                assert_ne!(x.profile_digest, y.profile_digest);
                assert_ne!(x.profile_digest, terminal.training_profile_digest);
                let raw = predict_tabular_operator_indexed_v2(
                    &terminal,
                    &id("credit-state"),
                    &id(action),
                )
                .expect("terminal");
                assert_eq!(raw.value, FixedQ32::ONE);
                assert_ne!(raw.cell_evidence_digest, x.cell_evidence_digest);
            }
            assert!(a.estimate(writer, &id("read"), 0).is_err());
            assert!(a.estimate(writer, &id("unknown"), at).is_err());
        })
        .expect("owner");
    owner.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    drop(owner);
    let reopened = Fixture::credit(&path, epoch, /*recover*/ true).await;
    reopened
        .learning
        .with_writer(|writer| {
            let x = a
                .estimate(writer, &id("read"), now())
                .expect("recovered credit");
            let restored = fit_artifact_credit_cell_from_owner_v1(
                writer,
                &dataset,
                profile(),
                id("item.a"),
                now(),
            )
            .expect("recomputed");
            assert_eq!(
                restored
                    .estimate(writer, &id("read"), now())
                    .expect("recomputed estimate"),
                x
            );
        })
        .expect("recovered owner");
}

#[tokio::test]
async fn same_value_correction_invalidates_the_previous_credit_estimator() {
    let root = tempfile::tempdir().expect("temp");
    let mut owner = Fixture::credit(&root.path().join("learning"), now(), /*recover*/ false).await;
    owner.state.mark_app_server_ready().expect("ready");
    let task = owner.start();
    let (head, mut first) = episode(&owner, Digest32::ZERO, "read").await;
    let head = assign(&owner, head, &first, "item.a").await;
    let (head, second) = episode(&owner, head, "abstain").await;
    let head = assign(&owner, head, &second, "item.b").await;
    let dataset = freeze(&owner, "prior").await;
    let old = fit(&owner, &dataset, "item.a").expect("fit");
    first.record_id = id("corrected.record");
    first.watermark.correction_predecessor = Some(first.outcome_id.clone());
    first.outcome_id = id("corrected.outcome");
    let _head = observe(&owner, head, first).await;
    owner
        .learning
        .with_writer(|writer| {
            assert!(matches!(
                old.estimate(writer, &id("read"), now()),
                Err(Error::Ledger(_))
            ));
        })
        .expect("owner");
    let updated = freeze(&owner, "corrected").await;
    assert!(matches!(
        fit(&owner, &updated, "item.a"),
        Err(Error::Unsupported(
            "missing credit episode" | "credit does not match current outcome"
        ))
    ));
    owner.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

// A parent harness waits for the writer to exit before launching the reader.
// Neither the fitted table nor the in-memory dataset crosses the process boundary.
#[tokio::test]
async fn credit_reconstruction_across_processes() {
    const CHILD: &str = "HEPTA_TEST_CREDIT_REBUILD";
    if let Some(mode) = std::env::var_os(CHILD) {
        let recover = mode == "reader";
        assert!(recover || mode == "writer");
        let dir = std::env::current_dir().expect("child directory");
        let epoch = std::fs::read_to_string(dir.join("epoch"))
            .expect("epoch")
            .parse::<u64>()
            .expect("time");
        let mut owner = Fixture::credit(&dir.join("learning"), epoch, recover).await;
        owner.state.mark_app_server_ready().expect("ready");
        let task = owner.start();
        if !recover {
            let (head, first) = episode(&owner, Digest32::ZERO, "read").await;
            let head = assign(&owner, head, &first, "item.a").await;
            let (head, second) = episode(&owner, head, "abstain").await;
            let _head = assign(&owner, head, &second, "item.b").await;
        }
        let dataset = freeze(&owner, "process-credit").await;
        assert_eq!(dataset.snapshot.source_record_digests.len(), 6);
        let mut result = Vec::new();
        result.extend_from_slice(dataset.snapshot.ledger_head_digest.as_array());
        result.extend_from_slice(dataset.snapshot.dataset_digest.as_array());
        for item in ["item.a", "item.b"] {
            let model = fit(&owner, &dataset, item).expect("fresh fit");
            owner
                .learning
                .with_writer(|writer| {
                    for action in ["read", "abstain"] {
                        let prediction = model
                            .estimate(writer, &id(action), now())
                            .expect("estimate");
                        let gets_one = (item == "item.a") == (action == "read");
                        let expected = if gets_one {
                            FixedQ32::ONE
                        } else {
                            FixedQ32::ZERO
                        };
                        assert_eq!(prediction.value, expected);
                        assert_eq!(prediction.authority, AuthorityPosture::DENY_ALL);
                        result.extend_from_slice(prediction.profile_digest.as_array());
                        result.extend_from_slice(prediction.cell_evidence_digest.as_array());
                        result.push(u8::from(prediction.value == FixedQ32::ONE));
                    }
                })
                .expect("owner");
        }
        owner.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
        std::fs::write(dir.join(mode), result).expect("record summary");
        return;
    }

    let dir = tempfile::tempdir().expect("process directory");
    std::fs::write(dir.path().join("epoch"), now().to_string()).expect("epoch");
    let mut results = Vec::new();
    for mode in ["writer", "reader"] {
        let child = std::process::Command::new(std::env::current_exe().expect("harness"))
            .current_dir(dir.path())
            .env(CHILD, mode)
            .args([
                "--exact",
                concat!(
                    "intuition_policy::shared_terminal_runtime_tests::credit_fit_tests::",
                    "credit_reconstruction_across_processes"
                ),
            ])
            .output()
            .expect("run owner");
        assert!(child.status.success(), "{child:?}");
        let summary = std::fs::read(dir.path().join(mode)).expect("completed child");
        assert_eq!(summary.len(), 2 * 32 + 4 * 65);
        results.push(summary);
    }
    assert_eq!(results[0], results[1]);
}
