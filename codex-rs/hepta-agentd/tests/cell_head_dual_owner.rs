//! Authored high-dimensional features, actual Current/Memory/registry owners,
//! original dual numeric API and original witnessed strict journal. No users,
//! Qwen generation, publication, Evaluation, utility credit or settlement claim.
#![cfg(unix)]
use codex_hepta_agentd::*;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;
#[path = "support/cell_head_dual_native_context.rs"]
mod context;
#[path = "support/cell_head_dual_native_owner.rs"]
mod native;
#[path = "support/cell_head_dual_native_numeric.rs"]
mod numeric;
#[path = "support/cell_head_dual_native_witness.rs"]
mod witness;
use context::*;
use native::*;
use numeric::*;
use witness::*;
#[path = "support/cell_head_dual_native_boundary.rs"]
mod boundary;
#[path = "support/cell_head_dual_native_denials.rs"]
mod denials;
#[path = "support/cell_head_dual_native_postchecks.rs"]
mod postchecks;

fn report<T>(
    native: &Native,
    name: &str,
    result: &CellHeadDualTrainingRunOutcomeV1<T>,
    wall: Duration,
    wait: Duration,
) -> TestResult {
    let attempt = result.recorded_outcome.attempt.as_ref();
    native.context.record(name,&serde_json::json!({
        "storage":format!("{:?}",result.storage),"model_scope_exit":format!("{:?}",result.model_scope_exit),
        "qualification":format!("{:?}",result.qualification),"consumer_entered":result.consumer.is_some(),
        "attempt_recorded":attempt.is_some(),"fit_attempted":attempt.is_some_and(|a|a.fit_attempted),
        "fitter_call_nanos":attempt.map(|a|a.fitter_call_elapsed_nanos),
        "fit_nanos":attempt.and_then(|a|a.numerical.as_ref()).map(|n|n.fit_elapsed_nanos),
        "solver_nanos":attempt.and_then(|a|a.numerical.as_ref()).map(|n|n.solver_elapsed_nanos),
        "freeze_nanos":attempt.and_then(|a|a.numerical.as_ref()).map(|n|n.freeze_elapsed_nanos),
        "request_digest":attempt.map(|a|a.request_digest.to_string()),"dataset_digest":attempt.map(|a|a.dataset_digest.to_string()),
        "source_after_record":result.after_record.as_ref().map(|c|c.sources.iter().map(|s|format!("{s:?}")).collect::<Vec<_>>()),
        "source_after_consumer":result.after_consumer.as_ref().map(|c|c.sources.iter().map(|s|format!("{s:?}")).collect::<Vec<_>>()),
        "public_call_wall_nanos":wall.as_nanos(),"deliberate_expiry_wait_nanos":wait.as_nanos(),
        "sqlite_witness_exclusion_checks":native.checks.load(Ordering::SeqCst),"authority":"DENY_ALL",
    }))
}

#[tokio::test]
async fn dual_native_actual_65_and_1024_fit_original_owners_and_cold_no_refit() -> TestResult {
    for width in [65, 1024] {
        let n = Numerical::new(width)?;
        let native = Native::new(
            &format!("actual-width-{width}"),
            &n,
            Documents::Actual,
            Window::Stable,
        )
        .await?;
        let mut learner = n.learner()?;
        let request = n.request(&learner)?;
        let (mut journal, preview) = native
            .preview(&learner, &request, Hook::ObserveOnly)
            .await?;
        assert_eq!(preview.owners().sources.len(), 2);
        let model = native.context.issue_model(
            cell_head_dual_model_update_binding_v1(&preview)?,
            Duration::from_secs(60),
        )?;
        let started = Instant::now();
        let output = native
            .owner
            .with_dual_replay(native.replay_request(), |entry| {
                let mut authorization = entry.authorization(&model);
                journal
                    .admit(&mut learner, &request, &mut authorization)?
                    .run_with(|completed| {
                        completed
                            .outcome()
                            .artifact
                            .as_ref()
                            .map(|a| a.head().head_digest())
                    })
            })
            .await?;
        let wall = started.elapsed();
        output.memory_postcheck?;
        output
            .current_postcheck
            .ok_or("missing Current postcheck")??;
        let result = output.outcome?;
        assert_eq!(result.storage, Ok(()));
        assert_eq!(result.qualification, Ok(()));
        let attempt = result
            .recorded_outcome
            .attempt
            .as_ref()
            .ok_or("no actual fit")?;
        assert!(attempt.fit_attempted && attempt.numerical.is_some());
        assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
        let CellHeadDualUpdateOutcomeV1::Candidate(candidate) =
            attempt.result.as_ref().map_err(Clone::clone)?
        else {
            return Err("no actual dual candidate".into());
        };
        assert_eq!(candidate.action_mask_digest, request.action_mask().digest());
        if width == 1024 {
            assert_eq!(request.action_mask().scalar_count(), 6150);
            assert!(candidate.changed_scalar_indices.len() > 1024);
        }
        assert_eq!(native.checks.load(Ordering::SeqCst), 2);
        report(&native, "ACTUAL_FIT.json", &result, wall, Duration::ZERO)?;
        let status = journal.readback(&request)?;
        let bytes = std::fs::read(native.context.root.join("original-training"))?;
        let witnessed = std::fs::read(native.context.root.join("original-witness"))?;
        drop(journal);
        let mut cold = native.journal(preview.owners().clone(), Hook::ObserveOnly)?;
        assert_eq!(cold.readback(&request)?, status);
        let output = native
            .owner
            .with_dual_replay(native.replay_request(), |entry| {
                let mut authorization = entry.authorization(&model);
                cold.with_recorded_completion(&request, &mut authorization, |completed| {
                    completed.outcome().attempt.clone()
                })
            })
            .await?;
        output.memory_postcheck?;
        output
            .current_postcheck
            .ok_or("cold Current postcheck missing")??;
        let used = output.outcome?;
        assert_eq!(used.qualification, Ok(()));
        assert_eq!(used.consumer, Some(Some(attempt.clone())));
        let mut duplicate = n.learner()?;
        let output = native
            .owner
            .with_dual_replay(native.replay_request(), |entry| {
                cold.admit(&mut duplicate, &request, &mut entry.authorization(&model))
                    .map(|_| ())
            })
            .await?;
        output.memory_postcheck?;
        output
            .current_postcheck
            .ok_or("duplicate Current postcheck missing")??;
        assert_eq!(
            output.outcome,
            Err(CellHeadTrainingErrorV1::AttemptAlreadyAdmitted)
        );
        assert!(duplicate.attempt_receipt().is_none());
        assert_eq!(
            std::fs::read(native.context.root.join("original-training"))?,
            bytes
        );
        assert_eq!(
            std::fs::read(native.context.root.join("original-witness"))?,
            witnessed
        );
        native.context.record("COLD_READ_NO_REFIT.json",&serde_json::json!({"exact_original_result":true,"journal_bytes_unchanged":true,
            "witness_bytes_unchanged":true,"duplicate_attempt":"AttemptAlreadyAdmitted","duplicate_fit_attempted":false}))?;
        drop(cold);
        native.close().await?;
    }
    Ok(())
}
