//! Four currentness/failure/persistence cases for the real numerical provider.
use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[tokio::test]
async fn native_projection_final_use_recomputes_ndu_without_second_forward_and_persists()
-> issuer::Result<()> {
    let (policy, mut provider, query) = fixture(false, true)?;
    let admitted = provider
        .produce(
            &policy,
            &query,
            &NativeGenerationUseV1::Admission { now_ms: unix_ms()? },
        )
        .await?;
    let work = provider.work().clone();
    let root = tempfile::tempdir()?;
    let path = root.path().join("native-owner");
    let mut owner = DurableInferenceControl::open(&path, 8)?;
    let use_at = final_use(&mut owner, &query)?;
    let before = owner
        .native_record(query.request_id())
        .ok_or("native dispatch")?
        .clone();
    let current = provider.produce(&policy, &query, &use_at).await?;
    assert_eq!(provider.work(), &work);
    assert_eq!(current.cell(), admitted.cell());
    assert_ne!(
        current.evaluation().base.objective_digest,
        admitted.evaluation().base.objective_digest
    );
    let raw = current.final_use_evidence(&query, &use_at)?;
    let body: serde_json::Value = serde_json::from_str(&raw)?;
    assert_eq!(
        body["contribution_set"]["contributions"]
            .as_array()
            .unwrap()
            .len(),
        3
    );
    assert_eq!(
        body["evaluation"]["evaluated_candidates"]
            .as_array()
            .unwrap()
            .len(),
        3
    );
    assert_eq!(
        body["numeric_producer"]["encoding"]["query_digest"],
        json!(query.encoder_input_digest().to_string())
    );
    assert_eq!(
        body["numeric_producer"]["encoding"]["canonical_stem_source_digest"],
        json!(
            current
                .cell()
                .source_identity()
                .base
                .input_digest
                .to_string()
        )
    );
    assert_eq!(body["physical_generation_cost"], serde_json::Value::Null);
    assert!(
        body["contribution_set"]["contributions"]
            .as_array()
            .unwrap()
            .iter()
            .all(|row| row["utility"][0]["raw_q32"].is_string())
    );
    let evidence = owner.record_native_ndu_final_use(query.request_id(), raw)?;
    assert_eq!(owner.native_record(query.request_id()), Some(&before));
    assert!(before.observation.is_none());
    drop(owner);
    let reopened = DurableInferenceControl::open(&path, 8)?;
    assert_eq!(
        reopened.native_ndu_final_use(query.request_id())?,
        Some(&evidence)
    );
    assert_eq!(reopened.native_record(query.request_id()), Some(&before));
    Ok(())
}

#[tokio::test]
async fn native_projection_cell_failure_retains_reserved_and_completed_work() -> issuer::Result<()>
{
    let (policy, mut provider, query) = fixture(true, true)?;
    let result = provider
        .produce(
            &policy,
            &query,
            &NativeGenerationUseV1::Admission { now_ms: unix_ms()? },
        )
        .await;
    assert!(result.is_err());
    assert_eq!(provider.work().encoder_calls_reserved, 1);
    assert_eq!(provider.work().encoder_calls_completed, 1);
    assert_eq!(provider.work().reader_calls_reserved, 1);
    assert_eq!(provider.work().reader_calls_completed, 1);
    assert!(provider.work().encoder_macs_completed > 0);
    Ok(())
}

#[tokio::test]
async fn native_projection_final_use_missing_or_changed_query_refuses() -> issuer::Result<()> {
    let (policy, mut provider, query) = fixture(false, true)?;
    let root = tempfile::tempdir()?;
    let mut owner = DurableInferenceControl::open(root.path().join("native"), 8)?;
    let use_at = final_use(&mut owner, &query)?;
    assert!(provider.produce(&policy, &query, &use_at).await.is_err());
    assert_eq!(provider.work(), &NativeProjectionWorkV1::default());
    let _current = provider
        .produce(
            &policy,
            &query,
            &NativeGenerationUseV1::Admission { now_ms: unix_ms()? },
        )
        .await?;
    let before = provider.work().clone();
    let changed = initial_query(&empty_config(), "changed-request")?;
    let mut other_owner = DurableInferenceControl::open(root.path().join("other-native"), 8)?;
    let other_use = final_use(&mut other_owner, &changed)?;
    assert!(
        provider
            .produce(&policy, &changed, &other_use)
            .await
            .is_err()
    );
    assert_eq!(provider.work(), &before);
    Ok(())
}

#[tokio::test]
async fn native_projection_incomplete_action_model_retains_encoder_work() -> issuer::Result<()> {
    let (policy, mut provider, query) = fixture(false, false)?;
    let error = provider
        .produce(
            &policy,
            &query,
            &NativeGenerationUseV1::Admission { now_ms: unix_ms()? },
        )
        .await
        .err()
        .ok_or("missing candidate unexpectedly accepted")?;
    assert!(error.to_string().contains("no numeric head"));
    assert_eq!(provider.work().encoder_calls_completed, 1);
    assert_eq!(provider.work().reader_calls_reserved, 0);
    assert_eq!(provider.work().reader_calls_completed, 0);
    let (policy, mut provider, query) = fixture(false, true)?;
    let wrong = policy.clone().with_projection(
        policy.projection_contract().unwrap().clone(),
        d("unselected consequence model"),
    )?;
    assert!(
        provider
            .produce(
                &wrong,
                &query,
                &NativeGenerationUseV1::Admission { now_ms: unix_ms()? }
            )
            .await
            .is_err()
    );
    assert_eq!(provider.work(), &NativeProjectionWorkV1::default());
    Ok(())
}
