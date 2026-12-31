//! Actual provider output and original owner helpers shared by crash-cut tests.
use anyhow::Result;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use wiremock::MockServer;

use super::fixture::ColdLearningFixture;
use super::fixture::LearningFixture;
use super::observer::PhysicalOutput;
use super::*;
use crate::CanonicalProviderOutputCaptureAttemptV1;
use crate::CanonicalProviderOutputRecoveryV1 as Recovery;
use crate::PreparedCanonicalProviderOutputCaptureV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::SignedCanonicalProviderOutputOutcomeV1;

pub(super) async fn completed(
    server: &MockServer,
    pause: bool,
) -> Result<(LearningFixture, PhysicalOutput)> {
    let _response = mount_sse_once(
        server,
        sse(vec![
            ev_response_created(observer::RESPONSE_ID),
            ev_assistant_message(observer::MESSAGE_ID, observer::ANSWER),
            ev_completed(observer::RESPONSE_ID),
        ]),
    )
    .await;
    let mut fixture = LearningFixture::start_with_append_pause(server, pause).await?;
    let admitted = fixture
        .base
        .agentd
        .client
        .objective_start(fixture.base.agentd.request.clone())
        .await?;
    assert!(
        matches!(admitted, ObjectiveStartOutcome::Admitted { receipt }
        if receipt.disposition == "canonical_memory_turn_admitted" && !receipt.idempotent)
    );
    let turn = fixture.base.app.completed(fixture.base.thread).await?;
    let output = observer::read_output(&fixture, &turn).await?;
    assert_eq!(output.text, observer::ANSWER);
    assert_eq!(actual_posts(server).await.len(), 1);
    let completed_rankings = ranking_count(&fixture.generation);
    // Initial read, prediction refresh, contribution, final-use guard and body.
    assert_eq!(completed_rankings, 5);
    assert!(
        fixture
            .completed_rankings
            .replace(completed_rankings)
            .is_none(),
        "one ranking baseline from the actual completed provider request"
    );
    Ok((fixture, output))
}

pub(super) async fn history(
    handle: &SharedTerminalRuntimeHandleV1,
    run: &str,
    attempt: &str,
) -> Result<Recovery> {
    let Reply::CanonicalProviderOutputRecovery(value) = handle
        .call(Request::ReconcileCanonicalProviderOutput {
            run_id: StableId::new(run)?,
            host_attempt_id: attempt.into(),
        })
        .await?
    else {
        anyhow::bail!("original readonly recovery reply")
    };
    Ok(*value)
}

pub(super) async fn pending(
    fixture: &LearningFixture,
    output: &PhysicalOutput,
) -> Result<(
    Box<PreparedCanonicalProviderOutputCaptureV1>,
    SignedCanonicalProviderOutputOutcomeV1,
    CanonicalProviderOutputCaptureAttemptV1,
)> {
    let source = fixture.grant_original_memory().await?;
    let prepared = observer::prepare(fixture, &source, output).await?;
    let signed = observer::sign(fixture, &prepared, output)?;
    let retained = observer::intent(&prepared, &signed);
    let duplicate = SignedCanonicalProviderOutputOutcomeV1 {
        outcome: signed.outcome.clone(),
        outcome_evidence: signed.outcome_evidence.clone(),
        relation_evidence: signed.relation_evidence.clone(),
    };
    let Reply::CanonicalProviderOutputPrepared(prepared) = fixture
        .handle
        .call(Request::PersistCanonicalProviderOutput {
            prepared,
            signed: Box::new(duplicate),
        })
        .await?
    else {
        anyhow::bail!("original intent must precede the Ledger")
    };
    let Recovery::Pending(actual) = history(
        &fixture.handle,
        &fixture.base.agentd.request.body.run_id,
        &output.attempt_id,
    )
    .await?
    else {
        anyhow::bail!("pending physical original intent")
    };
    assert_eq!(actual.attempt, retained);
    assert_eq!(
        actual.ledger_binding_digest,
        prepared.ledger_binding_digest()
    );
    let Reply::Snapshot(before) = fixture.handle.call(Request::Snapshot).await? else {
        anyhow::bail!("original writer before CAS")
    };
    assert_eq!(before.records().len(), 1);
    Ok((prepared, signed, retained))
}

pub(super) fn ledger_bytes(path: &std::path::Path) -> Result<[Vec<u8>; 2]> {
    Ok([
        std::fs::read(path.join("ledger"))?,
        std::fs::read(path.join("witness"))?,
    ])
}

pub(super) async fn phase_a(fixture: &LearningFixture, output: &PhysicalOutput) -> Result<()> {
    let source = fixture.grant_original_memory().await?;
    assert!(observer::prepare(fixture, &source, output).await.is_err());
    assert!(matches!(
        history(
            &fixture.handle,
            &fixture.base.agentd.request.body.run_id,
            &output.attempt_id,
        )
        .await?,
        Recovery::MissingIntent { .. }
    ));
    let Reply::Snapshot(snapshot) = fixture.handle.call(Request::Snapshot).await? else {
        anyhow::bail!("Phase A real Ledger")
    };
    assert_eq!(
        snapshot.records().len(),
        1,
        "real disabled producer appends no Outcome"
    );
    Ok(())
}

pub(super) async fn cold_invariants(
    cold: &ColdLearningFixture,
    server: &MockServer,
    records: usize,
) -> Result<()> {
    let actual = cold
        .owners
        .learning
        .with_writer(|writer| writer.snapshot())??;
    assert_eq!(actual.records().len(), records);
    let current = cold
        .client
        .run_status(cold.run_id.clone())
        .await?
        .ok_or_else(|| anyhow::anyhow!("original recovered run"))?;
    assert_eq!(current.phase, AgentRunPhase::Indeterminate);
    assert!(
        !current.terminal_observed,
        "recovery is never Objective success"
    );
    assert_eq!(
        actual_posts(server).await.len(),
        1,
        "no second provider effect"
    );
    assert!(
        cold.fixture.state.cognitive_ranker.get().is_none(),
        "recovery never recreates the retired model or scores Memory again"
    );
    Ok(())
}
