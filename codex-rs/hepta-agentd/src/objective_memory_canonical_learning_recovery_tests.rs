//! Real owner teardown and cold reopen at both sides of the original Ledger CAS.
use super::fixture::ColdRestartCut;
use super::recovery_support as support;
use super::*;
use crate::CanonicalProviderOutputRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use anyhow::Result;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

#[test]
fn completed_output_without_persisted_intent_stays_explicitly_incomplete() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let (fixture, output) = support::completed(&server, false).await?;
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
            support::phase_a(&fixture, &output).await?;
        }
        assert!(matches!(
            support::history(
                &fixture.handle,
                &fixture.base.agentd.request.body.run_id,
                &output.attempt_id,
            )
            .await?,
            Recovery::MissingIntent { .. }
        ));
        let cold = fixture.reopen_caller(&server, false).await?;
        assert!(matches!(
            support::history(&cold.handle, &cold.run_id, &output.attempt_id,).await?,
            Recovery::MissingIntent { .. }
        ));
        assert!(
            cold.handle
                .call(Request::ResumeCanonicalProviderOutput {
                    run_id: StableId::new(&cold.run_id)?,
                    host_attempt_id: output.attempt_id,
                })
                .await
                .is_err(),
            "no invented signature, label, intent or provider replay"
        );
        support::cold_invariants(&cold, &server, 1).await?;
        cold.stop().await
    })
}

#[test]
fn cold_pending_intent_revalidates_now_and_appends_once_without_redispatch() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let (fixture, output) = support::completed(&server, false).await?;
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
            support::phase_a(&fixture, &output).await?;
            return fixture.stop().await;
        }
        let (old_prepared, signed, retained) = support::pending(&fixture, &output).await?;
        let cold = fixture.reopen_caller(&server, false).await?;
        assert!(
            cold.handle
                .call(Request::CommitCanonicalProviderOutput {
                    prepared: old_prepared,
                    signed: Box::new(signed),
                })
                .await
                .is_err(),
            "old opaque runtime capability is not adopted by cold owners"
        );
        let Recovery::Pending(original) =
            support::history(&cold.handle, &cold.run_id, &output.attempt_id).await?
        else {
            anyhow::bail!("exact old signed intent, no new effect")
        };
        assert_eq!(original.attempt, retained);
        let Reply::Append(append) = cold
            .handle
            .call(Request::ResumeCanonicalProviderOutput {
                run_id: StableId::new(&cold.run_id)?,
                host_attempt_id: output.attempt_id.clone(),
            })
            .await?
        else {
            anyhow::bail!("original writer's one resumed CAS")
        };
        let Recovery::Historical { attempt, receipt } =
            support::history(&cold.handle, &cold.run_id, &output.attempt_id).await?
        else {
            anyhow::bail!("actual original ACK")
        };
        assert_eq!(*attempt, retained);
        assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(receipt.append.sequence, append.sequence);
        assert_eq!(receipt.append.event_digest, append.event_digest);
        assert_eq!(receipt.append.chain_digest, append.chain_digest);
        let Reply::Append(again) = cold
            .handle
            .call(Request::ResumeCanonicalProviderOutput {
                run_id: StableId::new(&cold.run_id)?,
                host_attempt_id: output.attempt_id,
            })
            .await?
        else {
            anyhow::bail!("readonly exact receipt")
        };
        assert_eq!(again.sequence, append.sequence);
        assert_eq!(again.chain_digest, append.chain_digest);
        support::cold_invariants(&cold, &server, 2).await?;
        cold.stop().await
    })
}

#[test]
fn cold_committed_outcome_without_prompt_ack_uses_original_ledger_history() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let (fixture, output) = support::completed(&server, true).await?;
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
            support::phase_a(&fixture, &output).await?;
            return fixture.stop().await;
        }
        let (prepared, signed, retained) = support::pending(&fixture, &output).await?;
        let (entered, _release) = fixture
            .append_pause
            .as_ref()
            .ok_or_else(|| anyhow::anyhow!("original post-append fault seam"))?
            .clone();
        let handle = fixture.handle.clone();
        let call = tokio::spawn(async move {
            handle
                .call(Request::CommitCanonicalProviderOutput {
                    prepared,
                    signed: Box::new(signed),
                })
                .await
        });
        tokio::time::timeout(std::time::Duration::from_secs(10), entered.notified()).await?;
        let original = fixture
            .owners
            .learning
            .with_writer(|writer| writer.snapshot())??;
        assert_eq!(
            original.records().len(),
            2,
            "the real CAS happened before interruption"
        );
        let prompt = fixture
            .base
            .agentd
            ._fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner();
        let pending = prompt
            .canonical_learning_intent(
                &fixture.base.agentd.request.body.run_id,
                &output.attempt_id,
            )?
            .ok_or_else(|| anyhow::anyhow!("actual prior durable intent"))?;
        assert!(
            pending.acknowledgement()?.is_none(),
            "ACK write has not occurred"
        );
        drop(prompt);
        let cold = fixture.reopen_caller(&server, true).await?;
        assert!(
            call.await?.is_err(),
            "the interrupted caller received no invented ACK"
        );
        let Recovery::Historical { attempt, receipt } =
            support::history(&cold.handle, &cold.run_id, &output.attempt_id).await?
        else {
            anyhow::bail!("original Ledger reconstructs its exact ACK")
        };
        assert_eq!(*attempt, retained);
        assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(receipt.append.chain_digest, original.head_digest);
        // An authentic old append remains readable after current keys change.
        cold.owners
            .learning
            .with_writer(|writer| {
                cold.owners
                    .signing
                    .revoke_observer(writer, crate::authbus_ingress::now_ms()?)
            })?
            .map_err(|error| anyhow::anyhow!("{error}"))?;
        let Recovery::Historical { receipt: after, .. } =
            support::history(&cold.handle, &cold.run_id, &output.attempt_id).await?
        else {
            anyhow::bail!("revocation cannot erase the original append")
        };
        assert_eq!(after.append, receipt.append);
        support::cold_invariants(&cold, &server, 2).await?;
        cold.stop().await
    })
}

#[test]
fn cold_new_generation_keeps_pending_intent_without_new_authority() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let (fixture, output) = support::completed(&server, /*pause*/ false).await?;
        let generation = fixture
            .base
            .agentd
            ._fixture
            .state
            .identity()
            .spawn_generation;
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
            support::phase_a(&fixture, &output).await?;
            let cold = fixture
                .reopen_host(&server, ColdRestartCut::Graceful)
                .await?;
            assert!(cold.fixture.state.identity().spawn_generation > generation);
            assert!(matches!(
                support::history(&cold.handle, &cold.run_id, &output.attempt_id,).await?,
                Recovery::MissingIntent { .. }
            ));
            support::cold_invariants(&cold, &server, /*records*/ 1).await?;
            return cold.stop().await;
        }
        let (prepared, signed, retained) = support::pending(&fixture, &output).await?;
        drop((prepared, signed));
        let cold = fixture
            .reopen_host(&server, ColdRestartCut::Graceful)
            .await?;
        assert!(cold.fixture.state.identity().spawn_generation > generation);
        let history = support::history(&cold.handle, &cold.run_id, &output.attempt_id).await?;
        let Recovery::Pending(ref pending) = history else {
            anyhow::bail!("the original pending intent must survive a complete host restart")
        };
        assert_eq!(pending.attempt, retained);
        let error = cold
            .handle
            .call(Request::ResumeCanonicalProviderOutput {
                run_id: StableId::new(&cold.run_id)?,
                host_attempt_id: output.attempt_id.clone(),
            })
            .await
            .err()
            .ok_or_else(|| anyhow::anyhow!("old intent must not authorize a new-generation CAS"))?;
        let Error::Agentd(crate::AgentdError::Protocol(detail)) = error else {
            anyhow::bail!("cross-generation rejection must come from the original authority guard")
        };
        assert_eq!(
            detail,
            "canonical provider output: historical intent grants no new generation authority"
        );
        assert_eq!(
            support::history(&cold.handle, &cold.run_id, &output.attempt_id,).await?,
            history
        );
        let stored = cold
            .fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner()
            .canonical_learning_intent(&cold.run_id, &output.attempt_id)?
            .ok_or_else(|| {
                anyhow::anyhow!("rejected cross-generation recovery retains the intent")
            })?;
        assert_eq!(
            stored.verified_unix_ms(),
            pending.originally_verified_unix_ms
        );
        assert!(stored.acknowledgement()?.is_none());
        support::cold_invariants(&cold, &server, /*records*/ 1).await?;
        // stop retires every reopened writer before comparing both physical files.
        cold.stop().await
    })
}

#[test]
fn cold_new_generation_recovers_original_ledger_ack_without_repeating_effects() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let (fixture, output) = support::completed(&server, /*pause*/ true).await?;
        let generation = fixture
            .base
            .agentd
            ._fixture
            .state
            .identity()
            .spawn_generation;
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
            support::phase_a(&fixture, &output).await?;
            let cold = fixture
                .reopen_host(&server, ColdRestartCut::Graceful)
                .await?;
            assert!(cold.fixture.state.identity().spawn_generation > generation);
            support::cold_invariants(&cold, &server, /*records*/ 1).await?;
            return cold.stop().await;
        }
        let (prepared, signed, retained) = support::pending(&fixture, &output).await?;
        let (entered, _release) = fixture
            .append_pause
            .as_ref()
            .ok_or_else(|| anyhow::anyhow!("original post-append fault seam"))?
            .clone();
        let handle = fixture.handle.clone();
        let call = tokio::spawn(async move {
            handle
                .call(Request::CommitCanonicalProviderOutput {
                    prepared,
                    signed: Box::new(signed),
                })
                .await
        });
        tokio::time::timeout(
            std::time::Duration::from_secs(/*secs*/ 10),
            entered.notified(),
        )
        .await?;
        let original = fixture
            .owners
            .learning
            .with_writer(|writer| {
                writer.historical_outcome_receipt(
                    retained.intent.predecessor,
                    &retained.intent.outcome,
                    &retained.intent.evidence,
                )
            })??
            .ok_or_else(|| anyhow::anyhow!("the original durable CAS and witness must exist"))?;
        assert_eq!(original.state, HistoricalAppendStateV1::WitnessAcknowledged);
        let prompt = fixture
            .base
            .agentd
            ._fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner();
        let pending = prompt
            .canonical_learning_intent(
                &fixture.base.agentd.request.body.run_id,
                &output.attempt_id,
            )?
            .ok_or_else(|| anyhow::anyhow!("actual intent precedes the original append"))?;
        assert!(pending.acknowledgement()?.is_none());
        drop(prompt);
        let cold = fixture
            .reopen_host(&server, ColdRestartCut::AfterAppend)
            .await?;
        assert!(
            call.await?.is_err(),
            "the interrupted caller never receives a manufactured ACK"
        );
        assert!(cold.fixture.state.identity().spawn_generation > generation);
        let Recovery::Historical { attempt, receipt } =
            support::history(&cold.handle, &cold.run_id, &output.attempt_id).await?
        else {
            anyhow::bail!("new Ledger owner must recover the exact old physical history")
        };
        assert_eq!(*attempt, retained);
        assert_eq!(*receipt, original);
        for _ in 0..2 {
            let Reply::Append(again) = cold
                .handle
                .call(Request::ResumeCanonicalProviderOutput {
                    run_id: StableId::new(&cold.run_id)?,
                    host_attempt_id: output.attempt_id.clone(),
                })
                .await?
            else {
                anyhow::bail!("existing witnessed append remains a readonly response")
            };
            assert_eq!(*again, original.append);
        }
        let stored = cold
            .fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner()
            .canonical_learning_intent(&cold.run_id, &output.attempt_id)?
            .ok_or_else(|| anyhow::anyhow!("original durable intent remains present"))?;
        assert!(stored.same_persisted_intent(&pending));
        assert!(
            stored.acknowledgement()?.is_none(),
            "history reads do not manufacture a new Prompt acknowledgement"
        );
        support::cold_invariants(&cold, &server, /*records*/ 2).await?;
        // stop retires every reopened writer before comparing both physical files.
        cold.stop().await
    })
}
