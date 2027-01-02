//! Actual native queue and durable ledger; synthetic signing identities only.
//! These fixtures do not measure a provider, fee, quality or a net payoff.

use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::UnlearningLineageRequestV1;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_learning_ledger::unlearning_signing_payload_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use crate::OwnedScalarExportRequestV1;
use crate::OwnedScalarObservationV1 as Observation;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::support::Fixture;
use super::support::WitnessMode;
use super::support::decision;
use super::support::digest;
use super::support::id;

#[derive(Clone, Copy)]
enum FixtureObservation {
    Unknown,
    Pending,
    Censored,
    Observed(FixedQ32),
}

async fn append_episode(fixture: &Fixture, name: &str, state: FixtureObservation, unit: Digest32) {
    let request = decision(name);
    let episode_id = request.episode_id.clone();
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).expect("Decision payload"),
    );
    let predecessor = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("original owner")
        .expect("snapshot")
        .head_digest;
    let Reply::Append(appended) = fixture
        .handle
        .call(Request::Decision {
            predecessor,
            decision: Box::new(request),
            evidence: Box::new(evidence),
        })
        .await
        .expect("signed Decision")
    else {
        panic!("expected Decision append")
    };
    let now = fixture.signing.now;
    let (observed_at, value, terminality, censoring_reason, finalized_at) = match state {
        FixtureObservation::Unknown => return,
        FixtureObservation::Pending => (None, None, OutcomeTerminalityV1::Pending, None, None),
        FixtureObservation::Censored => (
            None,
            None,
            OutcomeTerminalityV1::Censored,
            Some(id("fixture-censored")),
            Some(now - 5),
        ),
        FixtureObservation::Observed(value) => (
            Some(now - 20),
            Some(value),
            OutcomeTerminalityV1::Terminal,
            None,
            Some(now - 5),
        ),
    };
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id(&format!("{name}.outcome-record")),
        outcome_id: id(&format!("{name}.outcome")),
        episode_id,
        observer: fixture.signing.principals[1].clone(),
        observed_at,
        value,
        unit_profile_digest: unit,
        support_digest: digest("native-observation-support"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10,
            expected_delay_profile_digest: digest("native-delay-profile"),
            terminality,
            censoring_reason,
            correction_predecessor: None,
            finalized_at,
        },
    };
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    assert!(matches!(
        fixture
            .handle
            .call(Request::Outcome {
                predecessor: appended.chain_digest,
                outcome: Box::new(outcome),
                evidence: Box::new(evidence),
            })
            .await,
        Ok(Reply::Append(_))
    ));
}

fn request(fixture: &Fixture, names: &[&str], unit: Digest32) -> OwnedScalarExportRequestV1 {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("scalar-export-dataset"),
        objective_digest: digest("native-objective"),
        inclusion_policy_digest: digest("complete-current-objective"),
    };
    let snapshot = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("original owner")
        .expect("snapshot");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("full freeze payload"),
    );
    OwnedScalarExportRequestV1 {
        plan,
        evidence,
        episode_ids: names
            .iter()
            .map(|name| id(&format!("{name}.episode")))
            .collect(),
        unit_profile_digest: unit,
    }
}

fn durable_bytes(fixture: &Fixture) -> (Vec<u8>, Vec<u8>) {
    fixture
        .learning
        .with_writer(codex_hepta_learning_ledger::LedgerWriter::durable_bytes_for_qualification)
        .expect("original owner")
        .expect("same-descriptor ledger and witness read")
}

#[tokio::test]
async fn export_keeps_all_four_states_and_complete_original_records_without_appending() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let unit = digest("native-reward-units");
    for (name, state) in [
        ("a", FixtureObservation::Observed(FixedQ32::ONE)),
        ("b", FixtureObservation::Pending),
        ("c", FixtureObservation::Censored),
        ("d", FixtureObservation::Unknown),
    ] {
        append_episode(&fixture, name, state, unit).await;
    }
    let request = request(&fixture, &["a", "b", "c", "d"], unit);
    let before = durable_bytes(&fixture);
    let Reply::OwnedScalars(export) = fixture
        .handle
        .call(Request::ExportOwnedScalars {
            request: Box::new(request.clone()),
        })
        .await
        .expect("native read-only export")
    else {
        panic!("expected scalar export")
    };
    assert_eq!(export.request(), &request);
    assert_eq!(
        export
            .episodes()
            .iter()
            .map(|row| (row.episode_id().clone(), row.observation()))
            .collect::<Vec<_>>(),
        vec![
            (
                id("a.episode"),
                Observation::UnclassifiedObservedScalar {
                    value: FixedQ32::ONE,
                    unit_profile_digest: unit,
                },
            ),
            (id("b.episode"), Observation::Pending),
            (id("c.episode"), Observation::Censored),
            (id("d.episode"), Observation::Unknown),
        ]
    );
    let snapshot = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("owner")
        .expect("snapshot");
    assert_eq!(export.source_records(), snapshot.records());
    assert_eq!(export.dataset().snapshot.pending_outcomes, 2);
    assert_eq!(export.dataset().snapshot.censored_outcomes, 1);
    assert_eq!(export.agent_id(), &fixture.identity.agent_id);
    assert_eq!(export.spawn_generation(), fixture.identity.spawn_generation);
    for row in export.episodes() {
        let LedgerEvent::AuthenticatedDecisionV2(decision) =
            &export.source_records()[row.decision_record_index()].event
        else {
            panic!("index must refer to original Decision")
        };
        assert_eq!(&decision.episode_id, row.episode_id());
        if let Some(index) = row.outcome_record_index() {
            let LedgerEvent::AuthenticatedOutcomeV2(outcome) =
                &export.source_records()[index].event
            else {
                panic!("index must refer to original Outcome")
            };
            assert_eq!(&outcome.episode_id, row.episode_id());
        } else {
            assert_eq!(row.observation(), Observation::Unknown);
        }
    }
    assert_eq!(durable_bytes(&fixture), before);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn export_rejects_missing_and_duplicate_episode_ids_without_writes() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let unit = digest("native-reward-units");
    append_episode(
        &fixture,
        "a",
        FixtureObservation::Observed(FixedQ32::ONE),
        unit,
    )
    .await;
    append_episode(&fixture, "b", FixtureObservation::Unknown, unit).await;
    let original = request(&fixture, &["a", "b"], unit);
    let before = durable_bytes(&fixture);
    let mut missing = original.clone();
    missing.episode_ids.pop();
    assert!(matches!(
        fixture
            .handle
            .call(Request::ExportOwnedScalars {
                request: Box::new(missing),
            })
            .await,
        Err(Error::Binding("scalar export complete episode set"))
    ));
    let mut duplicate = original;
    duplicate.episode_ids = vec![id("a.episode"), id("a.episode")];
    assert!(matches!(
        fixture
            .handle
            .call(Request::ExportOwnedScalars {
                request: Box::new(duplicate),
            })
            .await,
        Err(Error::Binding("scalar export cohort or unit bounds"))
    ));
    assert_eq!(durable_bytes(&fixture), before);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn export_rejects_two_actually_signed_different_units_without_conversion() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let unit = digest("native-reward-units");
    append_episode(
        &fixture,
        "a",
        FixtureObservation::Observed(FixedQ32::ONE),
        unit,
    )
    .await;
    append_episode(
        &fixture,
        "b",
        FixtureObservation::Observed(FixedQ32::ONE),
        digest("different-unit"),
    )
    .await;
    let before = durable_bytes(&fixture);
    assert!(matches!(
        fixture
            .handle
            .call(Request::ExportOwnedScalars {
                request: Box::new(request(&fixture, &["a", "b"], unit)),
            })
            .await,
        Err(Error::Binding("scalar export outcome unit or time"))
    ));
    assert_eq!(durable_bytes(&fixture), before);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn signed_withdrawal_invalidates_old_freeze_and_fresh_export_keeps_unknown() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let now = fixture.signing.now;
    fixture
        .learning
        .with_writer(|writer| {
            fixture
                .signing
                .0
                .authorize_unlearning_for_qualification(writer, now)
        })
        .expect("original owner")
        .expect("test root authorizes withdrawal");
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let unit = digest("native-reward-units");
    for name in ["a", "b"] {
        append_episode(
            &fixture,
            name,
            FixtureObservation::Observed(FixedQ32::ONE),
            unit,
        )
        .await;
    }
    let original = request(&fixture, &["a", "b"], unit);
    let Reply::OwnedScalars(old) = fixture
        .handle
        .call(Request::ExportOwnedScalars {
            request: Box::new(original.clone()),
        })
        .await
        .expect("first export")
    else {
        panic!("expected export")
    };
    let withdrawal = UnlearningLineageRequestV1 {
        record_id: id("withdraw-a-record"),
        lineage_id: id("withdraw-a-lineage"),
        source_record_id: id("a.outcome-record"),
        dataset_snapshot_id: old.dataset().snapshot.snapshot_id.clone(),
        dataset_digest: old.dataset().snapshot.dataset_digest,
        artifact_id: id("fixture-lineage-only-no-artifact-created"),
        reason_digest: digest("fixture-observation-withdrawal"),
    };
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::UnlearningAuthority,
        &unlearning_signing_payload_v1(&withdrawal),
    );
    fixture
        .learning
        .with_writer(|writer| {
            let predecessor = writer.snapshot()?.head_digest;
            writer.append_unlearning(
                predecessor,
                withdrawal,
                old.dataset(),
                &evidence,
                crate::authbus_ingress::now_ms().expect("clock"),
            )
        })
        .expect("same writer")
        .expect("real signed withdrawal");
    let before = durable_bytes(&fixture);
    assert!(matches!(
        fixture
            .handle
            .call(Request::ExportOwnedScalars {
                request: Box::new(original),
            })
            .await,
        Err(Error::Ledger(ProductionLedgerError::Evidence(
            SignedEvidenceError::PayloadMismatch
        )))
    ));
    assert!(matches!(
        fixture
            .learning
            .with_writer(|writer| {
                writer
                    .read_dataset_records(old.dataset(), now)
                    .map(|rows| rows.len())
            })
            .expect("owner"),
        Err(ProductionLedgerError::Binding(
            "dataset source revoked, corrected or unavailable"
        ))
    ));
    let Reply::OwnedScalars(fresh) = fixture
        .handle
        .call(Request::ExportOwnedScalars {
            request: Box::new(request(&fixture, &["a", "b"], unit)),
        })
        .await
        .expect("fresh complete cohort")
    else {
        panic!("expected export")
    };
    assert_eq!(fresh.episodes()[0].observation(), Observation::Unknown);
    assert_eq!(fresh.episodes()[0].outcome_record_index(), None);
    assert_eq!(fresh.dataset().snapshot.pending_outcomes, 1);
    assert_ne!(
        fresh.dataset().revocation_cut_digest,
        old.dataset().revocation_cut_digest
    );
    assert!(
        fresh
            .source_records()
            .iter()
            .all(|record| record.event.record_id() != &id("a.outcome-record"))
    );
    assert!(matches!(
        old.episodes()[0].observation(),
        Observation::UnclassifiedObservedScalar { .. }
    ));
    assert_eq!(durable_bytes(&fixture), before);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
