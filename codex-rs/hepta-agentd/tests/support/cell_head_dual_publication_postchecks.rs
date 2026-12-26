use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn signed_dual_actual_ack_survives_independent_purpose_model_and_current_denial() -> TestResult
{
    for after in [
        AfterAck::RevokePublication,
        AfterAck::RevokeModel,
        AfterAck::RevokeCurrent,
    ] {
        let n = Numerical::new(/*width*/ 1024)?;
        let mut prepared = Fitted::new(&format!("after-ack-{after:?}"), &n)
            .await?
            .prepare(Purpose::Publication)
            .await?;
        let result = prepared.run(after).await?;
        let current_denied = result
            .current_postcheck
            .as_ref()
            .is_some_and(Result::is_err);
        let memory_denied = result.memory_postcheck.is_err();
        let scope = result.outcome??;
        let purpose_denied = scope.scope_exit.is_err() || scope.publication_postcheck.is_err();
        let read = scope
            .consumer
            .ok_or("publication purpose did not enter")??;
        let model_or_source_denied = read.qualification.is_err() || read.model_scope_exit.is_err();
        let published = read.consumer.ok_or("actual completed callback absent")??;
        let ack = prepared.ack()?.ok_or("durable ACK erased after refusal")?;
        assert_eq!(published.receipt(), &ack);
        assert!(purpose_denied || model_or_source_denied || current_denied || memory_denied);
        match after {
            AfterAck::RevokePublication => {
                // The original verifier linearizes at callback entry. Its
                // returned Ok is retained, and cannot replace this postcheck.
                assert!(scope.scope_exit.is_ok());
                assert!(scope.publication_postcheck.is_err());
            }
            AfterAck::RevokeModel => {
                assert!(read.qualification.is_err());
                assert!(read.model_scope_exit.is_ok());
                assert!(
                    read.after_consumer
                        .as_ref()
                        .is_some_and(|observed| matches!(
                            observed.model_update,
                            Err(CellHeadTrainingErrorV1::ModelUpdateDenied)
                        ))
                );
            }
            AfterAck::RevokeCurrent => {
                assert!(current_denied);
                assert!(scope.publication_postcheck.is_err());
            }
            _ => return Err("non-revocation case".into()),
        }
        prepared.fitted.native.context.record(
            "ACK_RETAINED_BUT_REFUSED.json",
            &json!({
                "case":format!("{after:?}"),"ack":format!("{ack:?}"),
                "actual_ack_retained":true,"purpose_denied":purpose_denied,
                "model_or_source_denied":model_or_source_denied,"current_denied":current_denied,
                "memory_denied":memory_denied,"qualified":false,"authority":"DENY_ALL",
            }),
        )?;
        prepared.fitted.native.close().await?;
    }
    Ok(())
}

#[tokio::test]
async fn signed_dual_actual_ack_and_both_postchecks_survive_artifact_clock_unavailable()
-> TestResult {
    let n = Numerical::new(/*width*/ 1024)?;
    let mut prepared = Fitted::new("after-ack-artifact-clock-unavailable", &n)
        .await?
        .prepare(Purpose::Publication)
        .await?;
    let result = prepared.run(AfterAck::ClockUnavailable).await?;
    result.memory_postcheck?;
    result
        .current_postcheck
        .ok_or("Current postcheck absent")??;
    let scope = result.outcome??;
    scope.scope_exit?;
    scope.publication_postcheck?;
    let read = scope.consumer.ok_or("purpose entry absent")??;
    read.qualification?;
    read.model_scope_exit?;
    let failed = read
        .consumer
        .ok_or("strict completion absent")?
        .err()
        .ok_or("Artifact postcheck should refuse")?;
    let CellHeadDualPublicationErrorV1::AcknowledgedUnavailable {
        receipt,
        source_postcheck,
        artifact_postcheck,
    } = failed
    else {
        return Err("lost independent ACK postcheck facts".into());
    };
    source_postcheck?;
    assert!(
        artifact_postcheck
            .as_ref()
            .is_err_and(|error| matches!(error.as_ref(), CellHeadDualPublicationErrorV1::Clock(_)))
    );
    let ack = prepared.ack()?.ok_or("durable ACK absent")?;
    assert_eq!(receipt.as_ref(), &ack);
    prepared.fitted.native.context.record(
        "ARTIFACT_POSTCHECK_ACK_RETAINED.json",
        &json!({
            "actual_ack":format!("{ack:?}"),"source_postcheck":"Ok",
            "artifact_postcheck":format!("{artifact_postcheck:?}"),
            "qualified":false,"authority":"DENY_ALL",
        }),
    )?;
    prepared.fitted.native.close().await?;
    Ok(())
}

#[tokio::test]
async fn signed_dual_valid_different_candidate_cannot_reuse_private_preview() -> TestResult {
    let n = Numerical::new(/*width*/ 1024)?;
    let prepared = Fitted::new("different-canonical-candidate", &n)
        .await?
        .prepare(Purpose::Publication)
        .await?;
    let original = prepared.fitted.artifact.head();
    let weights = original.weights_q24().to_vec();
    let mut bias = original.bias_q24().to_vec();
    bias[0] += 1;
    let changed_digest = canonical_cell_head_digest_v1(
        original.cell_id(),
        original.generation(),
        original.encoder_digest(),
        original.input_width(),
        original.action_width(),
        &weights,
        &bias,
        original.abstain_threshold_q24(),
    );
    let changed = CellHeadArtifactV1::from_head(CellHeadV1::new(
        original.cell_id().clone(),
        original.generation(),
        original.encoder_digest(),
        changed_digest,
        original.input_width(),
        original.action_width(),
        weights,
        bias,
        original.abstain_threshold_q24(),
    )?);
    let payload = changed.to_bytes()?;
    let mut spec = prepared.preview.binding().spec.clone();
    spec.artifact_digest = Digest32::of_bytes(&payload);
    let cold = FrozenCellHeadDualActionV1::from_signed_identity_bytes(&payload, spec)?;
    let now = prepared.fitted.native.context.clock.now_unix_ms()? / 1000;
    let mut manifest = prepared
        .operation
        .admission
        .validated_manifest
        .manifest
        .clone();
    manifest.bytes_digest = Digest32::of_bytes(&payload);
    manifest.encoded_size_bytes = payload.len() as u64;
    manifest.compatibility_digest = cold.binding().binding_digest;
    let operation = prepared.fitted.publisher.request(
        &prepared.fitted.owner,
        "other-valid-canonical-candidate",
        manifest,
        payload,
        now,
    )?;
    assert!(cell_head_dual_publication_binding_v1(&prepared.preview, &operation).is_err());
    let mut entered = false;
    let result = prepared
        .fitted
        .native
        .owner
        .with_dual_publication(
            prepared.fitted.native.replay_request(),
            &prepared.preview,
            &prepared.lease,
            &operation,
            |_| {
                entered = true;
            },
        )
        .await;
    assert!(result.is_err());
    assert!(!entered);
    assert!(
        prepared
            .fitted
            .owner
            .acknowledged_publication_receipt(&operation)?
            .is_none()
    );
    prepared.fitted.unchanged_training()?;
    prepared.fitted.native.context.record(
        "CANONICAL_CANDIDATE_DENIED.json",
        &json!({
            "canonical_head_digest":changed.head().head_digest().to_string(),
            "canonical_binding":cold.binding().binding_digest.to_string(),
            "valid_signed_artifact_operation":true,"entered":entered,"ack":false,
            "error":result.err().map(|e|e.to_string()),"authority":"DENY_ALL",
        }),
    )?;
    prepared.fitted.native.close().await?;
    Ok(())
}
