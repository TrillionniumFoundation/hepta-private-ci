//! Real original-grant expiry after dropping the Published handle.
use super::*;

#[tokio::test]
async fn expired_original_source_cannot_enter_publication_recovery() -> TestResult {
    let base = if let Some(path) = std::env::var_os("HEPTA_CELL_PUBLICATION_REOPEN_TEST_ROOT") {
        PathBuf::from(path).with_extension("expiry")
    } else {
        tempfile::tempdir()?.keep()
    };
    private_dir(&base)?;
    let n = numeric::Numerical::new()?;
    let target = CellHeadMemoryReplayTargetV1::new(&n.parent, &n.binding, &n.data.scope)?;
    let rows = n.learner()?.source_rows_view(&n.binding)?;
    let original =
        memory::Memory::from_rows_with_window(&base, target, rows, numeric::FROZEN, 10).await?;
    let publisher = publisher::Publisher::new(&base, &n, original.clock.now_unix_ms()? / 1000)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    owner.publish(publisher.request(
        &owner,
        "expiry-genesis",
        publisher.parent.manifest.clone(),
        numeric::PARENT.to_vec(),
        original.clock.now_unix_ms()? / 1000,
    )?)?;
    let mut training = original.fit_once(&n).await?;
    let candidate = original
        .replay(&mut training, "expiry-completion", |source| {
            CompletedCellHeadPublicationV1::read_completed(source, publisher.pins()?)
        })
        .await?;
    let request =
        publisher.candidate_request(&owner, &candidate, original.clock.now_unix_ms()? / 1000)?;
    let published = original
        .replay(&mut training, "expiry-publication", |source| {
            candidate.publish(source, &mut owner, request.clone(), original.clock.as_ref())
        })
        .await?;
    drop(published);
    let current = owner
        .current_registry_view(original.clock.now_unix_ms()? / 1000)?
        .receipt()
        .head_digest;
    original
        .replay(&mut training, "before-expiry", |source| {
            let candidate =
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins()?)?;
            candidate
                .read_current_publication(
                    source,
                    &owner,
                    &request,
                    current,
                    original.clock.as_ref(),
                )
                .map(drop)
        })
        .await?;
    // Real original-source lifetime, not a patched owner clock or policy renewal.
    // This bounded wait exists solely to exercise the actual Memory time check.
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(12);
    while i64::try_from(original.clock.now_unix_ms()? / 1000)? < original.expires_at {
        if std::time::Instant::now() >= deadline {
            return Err("source expiry did not arrive".into());
        }
        tokio::time::sleep(std::time::Duration::from_millis(100)).await;
    }
    let refused = original
        .memory
        .with_replay(
            &original.consumer,
            &original.target,
            &original.rows,
            &original.uses,
            memory::replay_budget(),
            |_| -> Result<(), CellHeadTrainingErrorV1> {
                panic!("expired original source entered recovery");
            },
        )
        .await;
    assert!(matches!(
        refused,
        Err(HostCurrentCutMemoryErrorV1::Memory(
            codex_hepta_memory::CognitiveStoreError::AccessDenied(_)
        ))
    ));
    save(
        &base,
        "actual-source-expiry.json",
        &json!({
            "original_grant_expiry_unix_seconds":original.expires_at,
            "actual_observed_unix_seconds":original.clock.now_unix_ms()?/1000,
            "original_grant_window_seconds":10,"owner_and_model_lease_renewed":false,
            "callback_entered":false,"published_handle_reconstructed_from_json":false,
            "authorized_synthetic_fits":1,"pouw":false
        }),
    )?;
    Ok(())
}
