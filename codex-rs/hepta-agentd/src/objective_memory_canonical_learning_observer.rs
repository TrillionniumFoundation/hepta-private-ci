//! Independent Observer qualification reads the actual completed App Server turn.
//! Equality to an explicit fixture answer is a label, never Objective success.

use anyhow::Result;
use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ThreadReadParams;
use codex_hepta_contracts::ProviderInvocationIntent;
use codex_hepta_contracts::ProviderTerminal;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

use crate::CanonicalProviderOutputAppendIntentV1;
use crate::CanonicalProviderOutputCaptureAttemptV1;
use crate::PreparedCanonicalProviderOutputCaptureV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedCanonicalProviderOutputOutcomeV1;
use crate::canonical_provider_output_outcome_relation_payload_v1;

use super::fixture::LearningFixture;
use super::owner::original;

pub(super) const ANSWER: &str = "The quoted reference contains lemon.";
pub(super) const RESPONSE_ID: &str = "canonical-production-output";
pub(super) const MESSAGE_ID: &str = "canonical-production-answer";

pub(super) struct PhysicalOutput {
    pub(super) attempt_id: String,
    pub(super) turn_id: String,
    pub(super) text: String,
    pub(super) transcript_digest: Digest32,
}

pub(super) async fn read_output(
    fixture: &LearningFixture,
    turn_id: &str,
) -> Result<PhysicalOutput> {
    let base = &fixture.base;
    let raw = base
        .app
        .client
        .request(ClientRequest::ThreadRead {
            request_id: RequestId::Integer(91),
            params: ThreadReadParams {
                thread_id: base.thread.to_string(),
                include_turns: true,
            },
        })
        .await?
        .map_err(|error| anyhow::anyhow!("actual transcript read: {}", error.message))?;
    let turns = raw["thread"]["turns"]
        .as_array()
        .ok_or_else(|| anyhow::anyhow!("actual complete turns absent"))?;
    let selected: Vec<_> = turns.iter().filter(|turn| turn["id"] == turn_id).collect();
    anyhow::ensure!(selected.len() == 1, "one original physical turn");
    let turn = selected[0];
    assert_eq!(turn["status"], "completed");
    let items = turn["items"]
        .as_array()
        .ok_or_else(|| anyhow::anyhow!("actual turn items absent"))?;
    let messages: Vec<_> = items
        .iter()
        .filter(|item| item["type"] == "agentMessage")
        .collect();
    anyhow::ensure!(
        messages.len() == 1,
        "one complete original assistant message"
    );
    let text = messages[0]["text"]
        .as_str()
        .ok_or_else(|| anyhow::anyhow!("actual assistant text absent"))?
        .to_owned();
    let evidence = base
        .app
        .evidence
        .read_provider_turn_snapshot(&base.thread.to_string(), turn_id, 4)
        .await?;
    anyhow::ensure!(
        evidence.attempts.len() == 1,
        "one actual HTTP provider attempt"
    );
    let terminal = evidence.attempts[0]
        .receipt
        .as_ref()
        .ok_or_else(|| anyhow::anyhow!("original durable provider terminal absent"))?;
    anyhow::ensure!(
        matches!(
            &terminal.receipt.terminal,
            ProviderTerminal::Completed { .. }
        ),
        "only a real streaming completion"
    );
    let prompt = base
        .agentd
        ._fixture
        .state
        .prompt_pipeline_owner()
        .runtime_owner();
    let history = prompt.canonical_dispatched_runs()?;
    anyhow::ensure!(
        history.len() == 1 && history[0].dispatches().len() == 1,
        "one original Prompt checkpoint and dispatch"
    );
    assert_eq!(
        history[0].run_id()?.as_str(),
        base.agentd.request.body.run_id
    );
    let dispatch = &history[0].dispatches()[0];
    assert_eq!(dispatch.thread_id, base.thread.to_string());
    assert_eq!(dispatch.turn_id, turn_id);
    assert_eq!(
        ProviderInvocationIntent::for_host_attempt_id(
            &dispatch.attempt_id,
            terminal.receipt.intent.binding.clone(),
        ),
        terminal.receipt.intent,
        "different ID namespaces join through the original complete intent",
    );
    assert_eq!(evidence.attempts[0].intent.intent, terminal.receipt.intent);
    Ok(PhysicalOutput {
        attempt_id: dispatch.attempt_id.clone(),
        turn_id: turn_id.to_owned(),
        text,
        transcript_digest: Digest32::of_bytes(&serde_json::to_vec(turn)?),
    })
}

pub(super) async fn prepare(
    fixture: &LearningFixture,
    source: &SharedExperienceUseV1,
    output: &PhysicalOutput,
) -> Result<Box<PreparedCanonicalProviderOutputCaptureV1>> {
    let decision = fixture
        .owners
        .original
        .get()
        .ok_or_else(|| anyhow::anyhow!("original policy preparation absent"))?;
    let Reply::CanonicalProviderOutputPrepared(prepared) = fixture
        .handle
        .call(Request::PrepareCanonicalProviderOutput {
            policy_id: source.policy_id().clone(),
            run_id: decision.decision.episode_id.clone(),
            host_attempt_id: output.attempt_id.clone(),
            decision: Box::new(decision.clone()),
        })
        .await?
    else {
        anyhow::bail!("actual owner did not return canonical preparation")
    };
    assert_eq!(prepared.binding().output.dispatch.turn_id, output.turn_id);
    assert_eq!(
        prepared.binding().output.dispatch.attempt_id,
        output.attempt_id
    );
    assert_eq!(
        prepared.binding().decision_record_id,
        decision.decision.record_id
    );
    assert_eq!(
        prepared.binding().decision_event_digest,
        prepared
            .binding()
            .output
            .original_policy
            .append
            .event_digest
    );
    assert_eq!(
        prepared.binding().decision_support_digest,
        decision.decision.support_digest
    );
    assert_ne!(
        prepared.binding().decision_support_digest,
        source
            .source_support_digest()
            .as_str()
            .parse::<Digest32>()?
    );
    assert!(
        prepared
            .binding()
            .output
            .terminal
            .completed_output
            .is_some()
    );
    Ok(prepared)
}

pub(super) fn sign(
    fixture: &LearningFixture,
    prepared: &PreparedCanonicalProviderOutputCaptureV1,
    output: &PhysicalOutput,
) -> Result<SignedCanonicalProviderOutputOutcomeV1> {
    let binding = prepared.binding();
    let now = crate::authbus_ingress::now_ms()?;
    let support = binding.outcome_support_digest()?;
    let mut identity = b"qualification.canonical-output.observer-record.v1\0".to_vec();
    identity.extend_from_slice(support.as_array());
    identity.extend_from_slice(output.transcript_digest.as_array());
    let record = Digest32::of_bytes(&identity);
    let mut units = b"qualification.exact-assistant-text-equality.v1\0".to_vec();
    units.extend_from_slice(ANSWER.as_bytes());
    // Independent explicit fixture criterion; the response hash itself never
    // supplies a reward or proves the Objective succeeded.
    let value = if output.text == ANSWER {
        FixedQ32::ONE
    } else {
        FixedQ32::ZERO
    };
    let outcome = AuthenticatedOutcomeV1 {
        record_id: StableId::new(format!("canonical-output-record:{record}"))?,
        outcome_id: StableId::new(format!("canonical-output-label:{record}"))?,
        episode_id: StableId::new(&binding.output.snapshot.run_id)?,
        observer: fixture.owners.signing.principals[1].clone(),
        observed_at: Some(now),
        value: Some(value),
        unit_profile_digest: Digest32::of_bytes(&units),
        support_digest: support,
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now,
            expected_delay_profile_digest: Digest32::of_bytes(
                b"qualification.completed-assistant-text-observation.v1",
            ),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(now),
        },
    };
    let outcome_evidence = original(fixture.owners.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    ))?;
    let relation_evidence = original(fixture.owners.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &canonical_provider_output_outcome_relation_payload_v1(binding, &outcome)?,
    ))?;
    assert_ne!(
        outcome_evidence.principal_id,
        fixture.owners.signing.principals[0].principal_id
    );
    Ok(SignedCanonicalProviderOutputOutcomeV1 {
        outcome,
        outcome_evidence,
        relation_evidence,
    })
}

pub(super) fn intent(
    prepared: &PreparedCanonicalProviderOutputCaptureV1,
    signed: &SignedCanonicalProviderOutputOutcomeV1,
) -> CanonicalProviderOutputCaptureAttemptV1 {
    CanonicalProviderOutputCaptureAttemptV1 {
        binding: prepared.binding().clone(),
        intent: CanonicalProviderOutputAppendIntentV1 {
            predecessor: prepared.expected_predecessor(),
            outcome: signed.outcome.clone(),
            evidence: signed.outcome_evidence.clone(),
        },
        relation_evidence: signed.relation_evidence.clone(),
    }
}
