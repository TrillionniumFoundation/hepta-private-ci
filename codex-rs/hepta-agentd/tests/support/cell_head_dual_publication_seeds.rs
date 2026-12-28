use super::*;
use pretty_assertions::assert_eq;
#[path = "cell_head_dual_native_numeric.rs"]
mod opaque_numeric;

#[tokio::test]
async fn signed_dual_old_opaque_encoder_actual_fit_cannot_be_relabelled_for_publication()
-> TestResult {
    let old = opaque_numeric::Numerical::new(/*width*/ 1024)?;
    let n = Numerical {
        parent: old.parent,
        binding: old.binding,
        data: old.data,
        plan: old.plan,
        groups: old.groups,
    };
    let fitted = Fitted::new("opaque-original-actual-fit", &n).await?;
    assert!(matches!(
        fitted.completed.as_ref(),
        Some(Err(CellHeadDualPublicationErrorV1::Head(_)))
    ));
    fitted.native.context.record("OPAQUE_ABI_DENIAL.json", &json!({
        "actual_fit_recorded":true,"actual_candidate":fitted.artifact.head().head_digest().to_string(),
        "error":fitted.completed.as_ref().and_then(|x|x.as_ref().err()).map(ToString::to_string),
        "preview_constructed":false,"candidate_published":false,"authority":"DENY_ALL",
    }))?;
    fitted.unchanged_training()?;
    fitted.native.close().await?;
    Ok(())
}

#[tokio::test]
async fn signed_dual_actual_non_genesis_fit_cannot_erase_inherited_source_obligations() -> TestResult
{
    let n = Numerical::new(/*width*/ 1024)?;
    let first = Fitted::new("non-genesis-seed-first-fit", &n).await?;
    let next = Numerical::from_parent(first.artifact.clone())?;
    assert_eq!(next.parent.head().generation().get(), 2);
    // The authored generation-2 bytes are deliberately tested through the raw
    // strict numeric path. This is a refusal control, not a ParentUse grant.
    let native = Native::new(
        "non-genesis-seed-second-fit",
        &next,
        Documents::Actual,
        Window::Stable,
    )
    .await?;
    let mut learner = next.learner()?;
    let request = next.request(&learner)?;
    let (mut journal, preview) = native
        .preview(&learner, &request, Hook::ObserveOnly)
        .await?;
    let model = native.context.issue_model(
        cell_head_dual_model_update_binding_v1(&preview)?,
        Duration::from_secs(60),
    )?;
    let result = native
        .owner
        .with_dual_replay(native.replay_request(), |source| {
            journal
                .admit(&mut learner, &request, &mut source.authorization(&model))?
                .run_with(|completed| {
                    CompletedCellHeadDualPublicationV1::from_completed(
                        &completed,
                        first.publisher.pins(),
                    )
                })
        })
        .await?;
    result.memory_postcheck?;
    result
        .current_postcheck
        .ok_or("non-seed Current missing")??;
    let result = result.outcome?;
    result.storage?;
    result.qualification?;
    result.model_scope_exit?;
    assert_eq!(
        result
            .recorded_outcome
            .artifact
            .as_ref()
            .ok_or("actual next candidate absent")?
            .head()
            .generation()
            .get(),
        3
    );
    assert!(matches!(
        result.consumer,
        Some(Err(CellHeadDualPublicationErrorV1::Binding(
            "explicit genesis dual seed and original host pins"
        )))
    ));
    native.context.record(
        "NON_GENESIS_SEED_DENIAL.json",
        &json!({
            "actual_fit_recorded":true,"generation":3,"preview_constructed":false,
            "inherited_parent_use":false,"candidate_published":false,"authority":"DENY_ALL",
        }),
    )?;
    first.unchanged_training()?;
    drop(journal);
    native.close().await?;
    first.native.close().await?;
    Ok(())
}
