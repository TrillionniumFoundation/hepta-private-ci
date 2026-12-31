//! Actual configured product host -> Core output -> two independent Observer
//! signatures -> the same Ledger -> a new supported Cell and artifact consumer.
//! Phase A and Phase B execute their real compile-time producer behavior.

use std::sync::atomic::Ordering;

use anyhow::Result;
use codex_hepta_codex_adapter::PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::FixedQ32;
use core_test_support::responses::ev_assistant_message;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_once;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use pretty_assertions::assert_eq;

use crate::AgentRunPhase;
use crate::ObjectiveStartOutcome;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intuition_policy::shared_terminal_runtime_tests::support::owners;

use super::super::super::Fixture;
use super::super::super::FullFixture;
use super::super::super::InputFixture;
use super::super::super::Observed;
use super::super::super::actual_posts;
use super::super::super::attach;
use super::super::super::profile_json;
use super::super::super::run;
use super::super::super::runtime::Runtime;
use super::super::generation_fixture::GenerationFixture;
use super::super::ranking_count;
use super::super::replay_is_readonly;
use super::GenerationProvider;
use super::GenerationState;

#[path = "objective_memory_canonical_learning_artifact.rs"]
mod artifact;
#[path = "objective_memory_canonical_learning_fixture.rs"]
mod fixture;
#[path = "objective_memory_canonical_learning_negative.rs"]
mod negative;
#[path = "objective_memory_canonical_learning_observer.rs"]
mod observer;
#[path = "objective_memory_canonical_learning_owner.rs"]
mod owner;
#[path = "objective_memory_canonical_learning_policy.rs"]
mod policy;
#[path = "objective_memory_canonical_learning_provider.rs"]
mod provider;
#[path = "objective_memory_canonical_learning_recovery_failures.rs"]
mod recovery_failures;
#[path = "objective_memory_canonical_learning_recovery_support.rs"]
mod recovery_support;
#[path = "objective_memory_canonical_learning_recovery_tests.rs"]
mod recovery_tests;

#[test]
fn canonical_production_output_observer_dataset_candidate_obeys_actual_rollout() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let _response = mount_sse_once(
            &server,
            sse(vec![
                ev_response_created(observer::RESPONSE_ID),
                ev_assistant_message(observer::MESSAGE_ID, observer::ANSWER),
                ev_completed(observer::RESPONSE_ID),
            ]),
        )
        .await;
        let mut fixture = fixture::LearningFixture::start(&server).await?;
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
        let physical = observer::read_output(&fixture, &turn).await?;
        assert_eq!(physical.text, observer::ANSWER);
        assert_eq!(actual_posts(&server).await.len(), 1);
        // Initial read, prediction refresh, contribution, final-use guard and body.
        assert_eq!(ranking_count(&fixture.generation), 5);
        let original = fixture
            .owners
            .original
            .get()
            .ok_or_else(|| anyhow::anyhow!("actual product preparation missing"))?
            .clone();
        let Reply::HistoricalAppend(Some(history)) = fixture
            .handle
            .call(Request::HistoricalDecision {
                predecessor: original.predecessor,
                decision: Box::new(original.decision.clone()),
                evidence: Box::new(original.evidence.clone()),
            })
            .await?
        else {
            anyhow::bail!("the original canonical admission did not append Decision")
        };
        assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
        let Reply::Snapshot(before) = fixture.handle.call(Request::Snapshot).await? else {
            anyhow::bail!("actual pre-learning snapshot")
        };
        assert_eq!(before.records().len(), 1);
        assert!(matches!(
            &before.records()[0].event,
            LedgerEvent::AuthenticatedDecisionV2(_)
        ));
        assert_eq!(
            before.records()[0].event_digest,
            history.append.event_digest
        );
        let source = fixture.grant_original_memory().await?;
        let prompt = fixture
            .base
            .agentd
            ._fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner();
        let terminal = prompt
            .terminal_record(&physical.attempt_id)?
            .ok_or_else(|| anyhow::anyhow!("same original Prompt terminal"))?;
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
            assert!(
                terminal.completed_output.is_none(),
                "Phase A does not emit new output"
            );
            assert!(
                observer::prepare(&fixture, &source, &physical)
                    .await
                    .is_err(),
                "Phase A cannot manufacture the disabled original ACK/output producer"
            );
            let Reply::Snapshot(after) = fixture.handle.call(Request::Snapshot).await? else {
                anyhow::bail!("Phase A original Ledger snapshot")
            };
            assert_eq!(after.head_digest, before.head_digest);
            assert_eq!(after.records().len(), 1, "Phase A appends no Outcome");
        } else {
            assert!(
                terminal.completed_output.is_some(),
                "Phase B retains actual Core output"
            );
            negative::reject_without_append(&fixture, &source, &physical).await?;
            let prepared = observer::prepare(&fixture, &source, &physical).await?;
            let ack = &prepared.binding().output.original_policy.append;
            assert_eq!(ack.sequence, history.append.sequence);
            assert_eq!(ack.event_digest, history.append.event_digest);
            assert_eq!(ack.chain_digest, history.append.chain_digest);
            let signed = observer::sign(&fixture, &prepared, &physical)?;
            assert_eq!(signed.outcome.value, Some(FixedQ32::ONE));
            let retained = observer::intent(&prepared, &signed);
            let Reply::Append(append) = fixture
                .handle
                .call(Request::CommitCanonicalProviderOutput {
                    prepared,
                    signed: Box::new(signed),
                })
                .await?
            else {
                anyhow::bail!("actual original writer Outcome receipt")
            };
            let Reply::HistoricalAppend(Some(recovered)) = fixture
                .handle
                .call(Request::HistoricalOutcome {
                    predecessor: retained.intent.predecessor,
                    outcome: Box::new(retained.intent.outcome.clone()),
                    evidence: Box::new(retained.intent.evidence.clone()),
                })
                .await?
            else {
                anyhow::bail!("original readonly Outcome reconciliation")
            };
            assert_eq!(
                recovered.state,
                HistoricalAppendStateV1::WitnessAcknowledged
            );
            assert_eq!(recovered.append.sequence, append.sequence);
            assert_eq!(recovered.append.event_digest, append.event_digest);
            assert_eq!(recovered.append.chain_digest, append.chain_digest);
            artifact::exercise(&fixture, &source, &retained, &append).await?;
        }
        let current = fixture
            .base
            .agentd
            .client
            .run_status(fixture.base.agentd.request.body.run_id.clone())
            .await?
            .ok_or_else(|| anyhow::anyhow!("original Objective owner"))?;
        assert_eq!(current.phase, AgentRunPhase::Dispatched);
        assert!(
            !current.terminal_observed,
            "model output/learning is not Objective success"
        );
        replay_is_readonly(&fixture.base, &fixture.generation).await?;
        assert_eq!(
            actual_posts(&server).await.len(),
            1,
            "no effect repeated for learning"
        );
        assert_eq!(
            ranking_count(&fixture.generation),
            5,
            "learning and replay add no ranked Memory reads"
        );
        assert_eq!(fixture.base.observed.build_calls.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.base.observed.plan_calls.load(Ordering::SeqCst), 1);
        fixture.stop().await?;
        Ok(())
    })
}
