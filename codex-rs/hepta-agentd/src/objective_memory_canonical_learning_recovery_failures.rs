//! Failure cuts preserve the original durable intent, never a second side effect.
use std::time::Instant;

use super::recovery_support as support;
use super::*;
use crate::CanonicalProviderOutputRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Retained;
use anyhow::Result;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

#[test]
fn pending_cold_intent_rechecks_observer_key() -> Result<()> {
    run(pending_cold_intent_case("observer-key"))
}

#[test]
fn pending_cold_intent_rechecks_objective_authority() -> Result<()> {
    run(pending_cold_intent_case("objective-authority"))
}

#[test]
fn pending_cold_intent_rechecks_replay_grant() -> Result<()> {
    run(pending_cold_intent_case("replay-grant"))
}

#[test]
fn pending_cold_intent_rechecks_runtime_cancellation() -> Result<()> {
    run(pending_cold_intent_case("runtime-cancelled"))
}

// Each scenario creates, completes, stops and reopens its own real owners.
// Keep the original per-request and per-test bounds for each independent case.
async fn pending_cold_intent_case(change: &'static str) -> Result<()> {
    let started = Instant::now();
    let report_phase = |phase: &str| {
        eprintln!(
            "HEPTA_COLD_RECOVERY_CASE_COST={}",
            serde_json::json!({
                "schema": "hepta.cold-recovery-case-cost.v1",
                "case": change,
                "phase": phase,
                "clock": "std::time::Instant",
                "elapsed_wall_ns": started.elapsed().as_nanos(),
            })
        );
    };
    report_phase("begin");
    let server = start_mock_server().await;
    let (fixture, output) = support::completed(&server, false).await?;
    report_phase("provider_completed");
    if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
        support::phase_a(&fixture, &output).await?;
        fixture.stop().await?;
        report_phase("phase_a_finished");
        return Ok(());
    }
    let (prepared, signed, _) = support::pending(&fixture, &output).await?;
    report_phase("pending_intent_persisted");
    let policy_id = prepared.binding().source_policy_id;
    drop(prepared);
    drop(signed);
    let cold = fixture.reopen_caller(&server, false).await?;
    report_phase("cold_reopened");
    let Recovery::Pending(original) =
        support::history(&cold.handle, &cold.run_id, &output.attempt_id).await?
    else {
        anyhow::bail!("original pending intent")
    };
    report_phase("historical_pending_joined");
    match change {
        "observer-key" => cold
            .owners
            .learning
            .with_writer(|writer| {
                cold.owners
                    .signing
                    .revoke_observer(writer, crate::authbus_ingress::now_ms()?)
            })?
            .map_err(|error| anyhow::anyhow!("{error}"))?,
        "objective-authority" => cold.fixture.trust(true),
        "runtime-cancelled" => cold.cancel_runtime(),
        "replay-grant" => {
            let identity = cold.fixture.state.identity();
            let consumer = codex_hepta_memory::FederationConsumerAccess::new(
                identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&identity.workspace),
            );
            let purpose = codex_hepta_memory::SharedExperiencePurposeV1::Replay {
                parameter_scope: "canonical.output".into(),
                artifact_consumer: identity.agent_id.clone(),
            };
            let source = cold
                .fixture
                .cognitive
                .read_shared_experience(
                    &consumer,
                    &codex_hepta_contracts::Sha256Digest::parse(policy_id.to_string())
                        .map_err(anyhow::Error::msg)?,
                    &purpose,
                )
                .await?;
            cold.fixture
                .cognitive
                .revoke_shared_experience(
                    &CognitiveAccess::agent_private(cold.fixture.state.identity().agent_id.clone()),
                    &source,
                )
                .await?;
        }
        _ => anyhow::bail!("unknown explicit current-owner change"),
    }
    report_phase("owner_change_applied");
    assert!(
        cold.handle
            .call(Request::ResumeCanonicalProviderOutput {
                run_id: StableId::new(&cold.run_id)?,
                host_attempt_id: output.attempt_id.clone(),
            })
            .await
            .is_err(),
        "{change} cannot inherit historical authorization"
    );
    report_phase("resume_rejected");
    let stored = cold
        .fixture
        .state
        .prompt_pipeline_owner()
        .runtime_owner()
        .canonical_learning_intent(&cold.run_id, &output.attempt_id)?
        .ok_or_else(|| anyhow::anyhow!("failed recovery retains original intent"))?;
    assert_eq!(
        stored.verified_unix_ms(),
        original.originally_verified_unix_ms
    );
    assert!(stored.acknowledgement()?.is_none());
    support::cold_invariants(&cold, &server, 1).await?;
    report_phase("cold_invariants_checked");
    cold.stop().await?;
    report_phase("finished");
    Ok(())
}

#[test]
fn prompt_post_rename_ack_failure_preserves_real_append_and_cold_exact_join() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let (fixture, output) = support::completed(&server, false).await?;
        if !PROMPT_RUNTIME_RETAIN_OUTPUT_HISTORY_V1 {
            support::phase_a(&fixture, &output).await?;
            return fixture.stop().await;
        }
        let (prepared, signed, retained) = support::pending(&fixture, &output).await?;
        let prompt = fixture
            .base
            .agentd
            ._fixture
            .state
            .prompt_pipeline_owner()
            .runtime_owner();
        prompt.fail_directory_sync_after_rename_once();
        let error = fixture
            .handle
            .call(Request::CommitCanonicalProviderOutput {
                prepared,
                signed: Box::new(signed),
            })
            .await
            .err()
            .ok_or_else(|| anyhow::anyhow!("actual post-rename failure required"))?;
        let Error::AdmissionChanged {
            recovery: Some(recovery),
        } = error
        else {
            anyhow::bail!("real append ACK must survive the Prompt failure")
        };
        let Retained::LedgerAcknowledged(append) = *recovery else {
            anyhow::bail!("do not replace the actual append with a generic failure")
        };
        assert!(prompt.requires_reopen());
        drop(prompt);
        let cold = fixture.reopen_caller(&server, false).await?;
        let Recovery::Historical { attempt, receipt } =
            support::history(&cold.handle, &cold.run_id, &output.attempt_id).await?
        else {
            anyhow::bail!("original physical history")
        };
        assert_eq!(*attempt, retained);
        assert_eq!(receipt.append.sequence, append.sequence);
        assert_eq!(receipt.append.chain_digest, append.chain_digest);
        assert!(matches!(
            support::history(&cold.handle, &cold.run_id, "a-different-provider-nonce",).await?,
            Recovery::MissingIntent { .. }
        ));
        assert!(
            support::history(
                &cold.handle,
                "a-different-objective-run",
                &output.attempt_id,
            )
            .await
            .is_err(),
            "no getter aliases another run's original intent"
        );
        support::cold_invariants(&cold, &server, 2).await?;
        cold.stop().await
    })
}
