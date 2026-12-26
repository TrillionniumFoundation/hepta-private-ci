//! Authored signed 1024 features; real original Current, Memory, strict journal,
//! distinct publication lease and signed Artifact owner. No teacher quality,
//! ParentUse, Evaluation, usefulness, adoption or settlement claim.
#![cfg(unix)]
use codex_hepta_agentd::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;
#[path = "support/cell_head_dual_native_context.rs"]
mod context;
#[path = "support/cell_head_dual_native_owner.rs"]
mod native;
#[path = "support/cell_head_dual_publication_numeric.rs"]
mod numeric;
#[path = "support/cell_head_dual_publication_publisher.rs"]
mod publisher;
#[path = "support/cell_head_dual_native_witness.rs"]
mod witness;
use context::*;
use native::*;
use numeric::*;
use publisher::Publisher;
use witness::*;
#[path = "support/cell_head_dual_publication_fixture.rs"]
mod fixture;
use fixture::*;
#[path = "support/cell_head_dual_publication_postchecks.rs"]
mod postchecks;
#[path = "support/cell_head_dual_publication_seeds.rs"]
mod seeds;

#[tokio::test]
async fn signed_dual_actual_strict_fit_and_distinct_publication_ack() -> TestResult {
    let n = Numerical::new(/*width*/ 1024)?;
    let fitted = Fitted::new("publish-positive", &n).await?;
    assert_eq!(fitted.native.checks.load(Ordering::SeqCst), 2);
    let mut prepared = fitted.prepare(Purpose::Publication).await?;
    assert_eq!(prepared.preview.binding().spec.feature_input_width, 1024);
    let payload = prepared.preview.payload().to_vec();
    assert_eq!(payload, prepared.fitted.artifact.to_bytes()?);
    let started = Instant::now();
    let published = positive(prepared.run(AfterAck::Observe).await?)?;
    let ack = prepared.ack()?.ok_or("actual Artifact ACK absent")?;
    assert_eq!(published.receipt(), &ack);
    assert_eq!(published.binding(), prepared.preview.binding());
    let now = prepared.fitted.native.context.clock.now_unix_ms()? / 1000;
    let current = prepared.fitted.owner.current_registry_view(now)?;
    prepared
        .fitted
        .owner
        .revalidate_current_registry_view(&current, now)?;
    let value = &prepared.operation.admission.validated_manifest;
    assert_eq!(
        current
            .registry()
            .manifest(&value.manifest.artifact_id)
            .map(|m| m.content_digest),
        Some(Digest32::of_bytes(&payload))
    );
    assert_eq!(value.manifest.generation.get(), 2);
    assert_eq!(
        value.manifest.normalization_digest,
        digest("authored-native-feature-source-profile")
    );
    assert_eq!(
        value.manifest.schema_profile_digest,
        Digest32::of_bytes(CELL_HEAD_DUAL_PUBLICATION_PROFILE_V1.as_bytes())
    );
    prepared.fitted.native.context.record(
        "QUALIFIED_PUBLICATION.json",
        &json!({
            "public_wall_nanos":started.elapsed().as_nanos(),"actual_ack":format!("{ack:?}"),
            "new_signed_abi":published.binding().feature_space_digest.to_string(),
            "payload_sha256":Digest32::of_bytes(&payload).to_string(),
            "strict_journal_unchanged":true,"strict_witness_unchanged":true,
            "source_policies":2,"actual_current_owners":1,"training_rows":2,"retention_rows":2,
            "cold_inference_permission":false,"parent_use_permission":false,"authority":"DENY_ALL",
        }),
    )?;
    prepared.fitted.native.close().await?;
    Ok(())
}

#[tokio::test]
async fn signed_dual_each_original_policy_revoke_prevents_publication_entry() -> TestResult {
    for index in 0..2 {
        let n = Numerical::new(/*width*/ 1024)?;
        let mut prepared = Fitted::new(&format!("publish-policy-{index}"), &n)
            .await?
            .prepare(Purpose::Publication)
            .await?;
        prepared
            .fitted
            .native
            .owner
            .revoke_shared_experience(
                &prepared.fitted.native.context.access(),
                &prepared.fitted.native.expected[index],
            )
            .await?;
        let result = prepared.run(AfterAck::Observe).await;
        assert!(result.is_err());
        assert!(prepared.ack()?.is_none());
        prepared.fitted.unchanged_training()?;
        prepared.fitted.native.context.record("POLICY_DENIAL.json", &json!({
            "index":index,"actual_policy":prepared.fitted.native.expected[index].policy_id().as_str(),
            "error":result.err().map(|e|e.to_string()),"artifact_ack":false,
            "numeric_work_already_recorded":true,"authority":"DENY_ALL",
        }))?;
        prepared.fitted.native.close().await?;
    }
    Ok(())
}

#[tokio::test]
async fn signed_dual_publication_needs_its_exact_distinct_lease_and_operation() -> TestResult {
    for (mode, purpose) in [
        ("old-model-purpose", Purpose::OldModel),
        ("other-scope", Purpose::OtherOperation),
        ("revoked-publication", Purpose::Publication),
        ("wrong-revision", Purpose::Publication),
        ("different-signed-operation", Purpose::Publication),
    ] {
        let n = Numerical::new(/*width*/ 1024)?;
        let mut prepared = Fitted::new(mode, &n).await?.prepare(purpose).await?;
        if mode == "revoked-publication" {
            prepared.fitted.native.context.admin.revoke(
                PUBLISH_LEASE,
                /*expected_revision*/ 1,
                [39; 32],
            )?;
        }
        if mode == "wrong-revision" {
            prepared.lease =
                CellHeadDualPublicationLeaseV1::new(id(PUBLISH_LEASE)?, /*revision*/ 2)?;
        }
        if mode == "different-signed-operation" {
            let now = prepared.fitted.native.context.clock.now_unix_ms()? / 1000;
            prepared.operation = prepared.fitted.publisher.request(
                &prepared.fitted.owner,
                "different-valid-signed-operation",
                prepared
                    .operation
                    .admission
                    .validated_manifest
                    .manifest
                    .clone(),
                prepared.operation.payload.clone(),
                now,
            )?;
        }
        let result = prepared.run(AfterAck::Observe).await?;
        result.memory_postcheck?;
        result
            .current_postcheck
            .ok_or("negative Current missing")??;
        assert!(result.outcome?.is_err());
        assert!(prepared.ack()?.is_none());
        prepared.fitted.native.context.record(
            "EXACT_PURPOSE_DENIAL.json",
            &json!({
                "case":mode,"purpose_entered":false,"actual_signed_operation":true,
                "artifact_ack":false,"numeric_work_already_recorded":true,"authority":"DENY_ALL",
            }),
        )?;
        prepared.fitted.native.close().await?;
    }
    Ok(())
}

#[tokio::test]
async fn signed_dual_original_model_revocation_and_revision_prevent_completed_reentry() -> TestResult
{
    for mode in ["revoked-model", "wrong-model-revision"] {
        let n = Numerical::new(/*width*/ 1024)?;
        let mut prepared = Fitted::new(mode, &n)
            .await?
            .prepare(Purpose::Publication)
            .await?;
        if mode == "revoked-model" {
            prepared.fitted.native.context.admin.revoke(
                MODEL_LEASE,
                /*expected_revision*/ 1,
                [41; 32],
            )?;
        } else {
            prepared.fitted.model = CellHeadDualModelUpdateLeaseV1::new(
                prepared.fitted.native.context.admin.verifier(),
                id(MODEL_LEASE)?,
                /*revision*/ 2,
            )?;
        }
        let result = prepared.run(AfterAck::Observe).await?;
        result.memory_postcheck?;
        result
            .current_postcheck
            .ok_or("negative Current missing")??;
        let scope = result.outcome??;
        scope.scope_exit?;
        scope.publication_postcheck?;
        let read = scope
            .consumer
            .ok_or("valid publication purpose did not enter")??;
        assert_eq!(
            read.qualification,
            Err(CellHeadTrainingErrorV1::ModelUpdateDenied)
        );
        assert!(read.consumer.is_none());
        assert!(prepared.ack()?.is_none());
        prepared.fitted.native.context.record(
            "ORIGINAL_MODEL_DENIAL.json",
            &json!({
                "case":mode,"publication_purpose_entered":true,"completed_entry":false,
                "numeric_work_already_recorded":true,"artifact_ack":false,"authority":"DENY_ALL",
            }),
        )?;
        prepared.fitted.native.close().await?;
    }
    Ok(())
}

#[tokio::test]
async fn signed_dual_withdrawn_genesis_or_changed_artifact_current_prevents_write() -> TestResult {
    for mode in ["withdrawn-genesis", "changed-artifact-current"] {
        let n = Numerical::new(/*width*/ 1024)?;
        let mut prepared = Fitted::new(mode, &n)
            .await?
            .prepare(Purpose::Publication)
            .await?;
        let now = prepared.fitted.native.context.clock.now_unix_ms()? / 1000;
        if mode == "withdrawn-genesis" {
            prepared
                .fitted
                .publisher
                .withdraw_parent(&mut prepared.fitted.owner, now)?;
        } else {
            let mut manifest = prepared.fitted.publisher.parent.manifest.clone();
            manifest.artifact_id = id("independent-extra-artifact")?;
            let other = prepared.fitted.publisher.request(
                &prepared.fitted.owner,
                "independent-signed-artifact-advance",
                manifest,
                n.parent.to_bytes()?,
                now,
            )?;
            let other_ack = prepared.fitted.owner.publish(other)?;
            prepared.fitted.native.context.record(
                "INDEPENDENT_ARTIFACT_ACK.json",
                &json!({"receipt":format!("{other_ack:?}")}),
            )?;
        }
        let result = prepared.run(AfterAck::Observe).await?;
        result.memory_postcheck?;
        result
            .current_postcheck
            .ok_or("negative Current missing")??;
        let scope = result.outcome??;
        scope.scope_exit?;
        scope.publication_postcheck?;
        let read = scope.consumer.ok_or("publication purpose absent")??;
        read.qualification?;
        read.model_scope_exit?;
        assert!(matches!(
            read.consumer,
            Some(Err(
                CellHeadDualPublicationErrorV1::PublicationRefused { .. }
            ))
        ));
        assert!(prepared.ack()?.is_none());
        prepared.fitted.native.context.record(
            "ARTIFACT_DENIAL.json",
            &json!({
                "case":mode,"candidate_ack":false,"actual_original_registry":true,
                "numeric_work_already_recorded":true,"authority":"DENY_ALL",
            }),
        )?;
        prepared.fitted.native.close().await?;
    }
    Ok(())
}
