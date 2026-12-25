use super::*;
use pretty_assertions::assert_eq;

#[test]
fn signed_measurement_contract_rejects_drift_signature_and_wrong_device()
-> Result<(), Box<dyn StdError>> {
    let fixture = MeasurementFixture::new()?;
    let mut drift = fixture.physical_signed.clone();
    drift.claims.maximum_tokens += 1;
    assert!(matches!(
        fixture
            .physical_verifier
            .verify(&drift, INITIAL_TIME_MS, "worker.1", 3),
        Err(grant::Error::InvalidGrant("semantic digest"))
    ));
    let mut forged = fixture.physical_signed.clone();
    forged.signature[0] ^= 1;
    assert!(matches!(
        fixture
            .physical_verifier
            .verify(&forged, INITIAL_TIME_MS, "worker.1", 3),
        Err(grant::Error::Signature)
    ));
    let mut manifest = fixture.authority.manifest.evidence().clone();
    manifest.device_digest = "8".repeat(64);
    assert!(matches!(
        fixture.authority.physical.verify_manifest(manifest),
        Err(grant::Error::InvalidManifest("grant tuple mismatch"))
    ));
    assert_eq!(
        grant::resource_grant_signing_bytes(&fixture.physical_signed.claims)?,
        serde_json::to_vec(&(
            "hepta.local-resource-grant.signed.v1",
            &fixture.physical_signed.claims,
        ))?
    );
    assert_eq!(fixture.authority.physical.witness_digest(), {
        let mut bytes = grant::resource_grant_signing_bytes(&fixture.physical_signed.claims)?;
        bytes.extend_from_slice(&fixture.physical_signed.signature);
        digest(&bytes)
    });
    Ok(())
}

#[test]
fn measured_worker_requires_the_actual_current_authority_owner() -> Result<(), Box<dyn StdError>> {
    let fixture = MeasurementFixture::new()?;
    let (other_verifier, _) = signed_grant(/*maximum_aggregate_memory_bytes*/ 8_192);
    let directory = tempfile::tempdir()?;
    let result = measurement::MeasuredLocalModelWorker::new(
        &other_verifier,
        fixture.authority.clone(),
        Arc::clone(&fixture.driver),
        Arc::clone(&fixture.observer),
        fixture.clock.clone(),
        DurableInferenceControl::open(
            directory.path().join("wrong-owner.journal"),
            /*capacity*/ 64,
        )?,
    );
    assert!(matches!(result, Err(LocalModelError::InvalidGrant)));
    assert_eq!(fixture.driver.inner.load_calls.load(Ordering::SeqCst), 0);
    assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 0);
    let other_signer = SigningKey::from_bytes(&[8; 32]);
    let claims = fixture.physical_signed.claims.clone();
    let other_physical = grant::ResourceGrantVerifier::new(
        claims.issuer.clone(),
        other_signer.verifying_key().to_bytes(),
        claims.authority_epoch,
        claims.revocation_revision,
        BTreeSet::new(),
    )?;
    let signature = other_signer
        .sign(&grant::resource_grant_signing_bytes(&claims)?)
        .to_bytes()
        .to_vec();
    let signed = grant::SignedResourceGrant { claims, signature };
    let mut wrong_key = fixture.authority.clone();
    wrong_key.physical = other_physical.verify(
        &signed,
        INITIAL_TIME_MS,
        "worker.1",
        /*expected_generation*/ 3,
    )?;
    assert!(matches!(
        fixture.open_with(&directory.path().join("wrong-key.journal"), wrong_key),
        Err(LocalModelError::InvalidGrant)
    ));
    let claims = fixture.authority.current.claims().clone();
    let signing = SigningKey::from_bytes(&[7; 32]);
    let replay = SignedResourceGrantV1 {
        signature: signing.sign(&claims.signing_bytes()).to_bytes(),
        claims,
    };
    assert!(matches!(
        fixture
            .current_verifier
            .verify(INITIAL_TIME_MS, "worker.1", 3, &replay),
        Err(LocalModelError::GrantReplay)
    ));
    Ok(())
}

#[tokio::test]
async fn load_rejects_physical_mismatch_without_forgetting_the_resource()
-> Result<(), Box<dyn StdError>> {
    for fault in [
        MeasurementFault::DriverDevice,
        MeasurementFault::HostDevice,
        MeasurementFault::Weights,
        MeasurementFault::Runtime,
        MeasurementFault::LoadKv,
    ] {
        let fixture = MeasurementFixture::new()?;
        let directory = tempfile::tempdir()?;
        let worker = fixture.open(&directory.path().join("load.journal"))?;
        fixture.set_fault(fault)?;
        assert!(worker.load_model(manifest()).await.is_err(), "{fault:?}");
        let retained = worker.resources().snapshot()?;
        assert_eq!(retained.loaded_bytes, 1_024, "{fault:?}");
        assert_eq!(retained.reserved_load_bytes, 0, "{fault:?}");
        assert_eq!(
            retained.models.get("model.1"),
            Some(&ModelResourceState::RepairRequired),
            "{fault:?}"
        );
        assert!(retained.fenced, "{fault:?}");
        assert_eq!(fixture.driver.inner.load_calls.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.driver.inner.unload_calls.load(Ordering::SeqCst), 0);
        fixture.set_fault(MeasurementFault::None)?;
        assert!(worker.load_model(manifest()).await.is_err(), "{fault:?}");
        assert_eq!(fixture.driver.inner.load_calls.load(Ordering::SeqCst), 1);
    }
    Ok(())
}

#[tokio::test]
async fn split_measurement_failures_retain_charge_until_exact_inspection()
-> Result<(), Box<dyn StdError>> {
    for fault in [
        MeasurementFault::KvDisagreement,
        MeasurementFault::KvLimit,
        MeasurementFault::TransientLimit,
        MeasurementFault::ModelDisagreement,
        MeasurementFault::MissingTokens,
        MeasurementFault::TotalDisagreement,
        MeasurementFault::WrongOperation,
        MeasurementFault::HostDevice,
    ] {
        let fixture = MeasurementFixture::new()?;
        let directory = tempfile::tempdir()?;
        let worker = fixture.open(&directory.path().join("run.journal"))?;
        worker.load_model(manifest()).await?;
        fixture.set_fault(fault)?;
        let input = verified_input();
        let original = request("request.split", &input);
        let unknown = worker
            .run(
                "model.1",
                original.clone(),
                input.clone(),
                &CancellationToken::new(),
            )
            .await?;
        assert_eq!(unknown.state, LocalExecutionState::Quarantined, "{fault:?}");
        assert!(!unknown.terminal_observed, "{fault:?}");
        assert_eq!(unknown.consumed_tokens, None, "{fault:?}");
        let retained = worker.resources().snapshot()?;
        assert_eq!(retained.loaded_bytes, 1_024, "{fault:?}");
        assert_eq!(retained.reserved_transient_bytes, 256, "{fault:?}");
        assert_eq!(retained.active_requests, 1, "{fault:?}");
        assert!(retained.fenced, "{fault:?}");
        assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.driver.inner.inspect_calls.load(Ordering::SeqCst), 0);
        assert!(worker.unload_model("model.1").await.is_err());
        assert_eq!(fixture.driver.inner.unload_calls.load(Ordering::SeqCst), 0);
        fixture.set_fault(MeasurementFault::None)?;
        fixture.clock.0.store(9_001, Ordering::SeqCst);
        let settled = worker
            .resolve_indeterminate("model.1", original, input)
            .await?;
        assert_eq!(settled.state, LocalExecutionState::Completed, "{fault:?}");
        assert!(settled.terminal_observed);
        assert_eq!(settled.consumed_tokens, Some(4));
        assert_eq!(settled.usage_units, Some(7));
        assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.driver.inner.inspect_calls.load(Ordering::SeqCst), 1);
        let released = worker.resources().snapshot()?;
        assert_eq!(released.reserved_transient_bytes, 0);
        assert_eq!(released.active_requests, 0);
        assert!(released.fenced);
    }
    Ok(())
}

#[tokio::test]
async fn selected_capacity_and_manifest_are_checked_before_effects() -> Result<(), Box<dyn StdError>>
{
    let fixture = MeasurementFixture::new()?;
    let directory = tempfile::tempdir()?;
    let worker = fixture.open(&directory.path().join("selected.journal"))?;
    let mut different = manifest();
    different.declared_weight_bytes += 1;
    different = different.with_computed_semantic_digest();
    assert!(matches!(
        worker.load_model(different).await,
        Err(LocalModelError::ModelBindingMismatch)
    ));
    assert_eq!(fixture.driver.inner.load_calls.load(Ordering::SeqCst), 0);
    worker.load_model(manifest()).await?;
    let input = verified_input();
    let mut short = request("request.short-split", &input);
    short.maximum_transient_memory_bytes = 127;
    assert_eq!(
        worker
            .run("model.1", short, input, &CancellationToken::new())
            .await,
        Err(LocalModelError::ResourceCapacity)
    );
    assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 0);
    let retained = worker.resources().snapshot()?;
    assert_eq!(retained.loaded_bytes, 1_024);
    assert_eq!(retained.reserved_transient_bytes, 0);
    assert_eq!(retained.active_requests, 0);
    assert!(!retained.fenced);
    Ok(())
}

#[tokio::test]
async fn exact_zero_usage_duplicate_preserves_receipt_without_second_run()
-> Result<(), Box<dyn StdError>> {
    let fixture = MeasurementFixture::new()?;
    fixture.driver.zero_usage.store(true, Ordering::SeqCst);
    let directory = tempfile::tempdir()?;
    let worker = fixture.open(&directory.path().join("zero.journal"))?;
    worker.load_model(manifest()).await?;
    let input = verified_input();
    let original = request("request.zero", &input);
    let first = worker
        .run(
            "model.1",
            original.clone(),
            input.clone(),
            &CancellationToken::new(),
        )
        .await?;
    let duplicate = worker
        .run("model.1", original, input, &CancellationToken::new())
        .await?;
    assert_eq!(first.state, LocalExecutionState::Completed);
    assert_eq!(first.consumed_tokens, Some(0));
    assert_eq!(first.usage_units, Some(0));
    assert_eq!(duplicate.state, first.state);
    assert_eq!(duplicate.consumed_tokens, first.consumed_tokens);
    assert_eq!(duplicate.usage_units, first.usage_units);
    assert_eq!(first.output_digest, Some("c".repeat(64)));
    // The current journal retains the terminal observation digest, not output.
    assert_eq!(duplicate.output_digest, None);
    assert_eq!(duplicate.observation_digest, first.observation_digest);
    assert!(duplicate.replayed_from_journal);
    assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.driver.inner.inspect_calls.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn reopening_unknown_effect_uses_original_measurement_and_inspection_only()
-> Result<(), Box<dyn StdError>> {
    let fixture = MeasurementFixture::new()?;
    let directory = tempfile::tempdir()?;
    let journal = directory.path().join("reopen.journal");
    let input = verified_input();
    let original = request("request.reopen", &input);
    fixture
        .driver
        .inner
        .fail_run_after_effect_once
        .store(true, Ordering::SeqCst);
    {
        let worker = fixture.open(&journal)?;
        worker.load_model(manifest()).await?;
        let unknown = worker
            .run(
                "model.1",
                original.clone(),
                input.clone(),
                &CancellationToken::new(),
            )
            .await?;
        assert_eq!(unknown.state, LocalExecutionState::Quarantined);
        assert_eq!(unknown.consumed_tokens, None);
        assert_eq!(worker.resources().snapshot()?.reserved_transient_bytes, 256);
    }
    fixture.clock.0.store(9_001, Ordering::SeqCst);
    let reopened = fixture.open(&journal)?;
    reopened.load_model(manifest()).await?;
    let result = reopened
        .resolve_indeterminate("model.1", original, input)
        .await?;
    assert_eq!(result.state, LocalExecutionState::Completed);
    assert!(result.terminal_observed);
    assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.driver.inner.inspect_calls.load(Ordering::SeqCst), 1);
    assert_eq!(reopened.resources().snapshot()?.reserved_transient_bytes, 0);
    Ok(())
}

#[tokio::test]
async fn reopened_assignment_cannot_change_selected_split_contract() -> Result<(), Box<dyn StdError>>
{
    let fixture = MeasurementFixture::new()?;
    let directory = tempfile::tempdir()?;
    let journal = directory.path().join("changed-contract.journal");
    let input = verified_input();
    let original = request("request.changed-contract", &input);
    fixture
        .driver
        .inner
        .fail_run_after_effect_once
        .store(true, Ordering::SeqCst);
    let original_attestation;
    {
        let worker = fixture.open(&journal)?;
        original_attestation = worker
            .load_model(manifest())
            .await?
            .attestation_digest()
            .to_string();
        let unknown = worker
            .run(
                "model.1",
                original.clone(),
                input.clone(),
                &CancellationToken::new(),
            )
            .await?;
        assert_eq!(unknown.state, LocalExecutionState::Quarantined);
    }
    let mut changed = fixture.authority.clone();
    let mut selected = changed.manifest.evidence().clone();
    selected.maximum_kv_memory_bytes = 65;
    selected.maximum_transient_memory_bytes = 63;
    changed.manifest = changed.physical.verify_manifest(selected)?;
    let reopened = fixture.open_with(&journal, changed)?;
    let current = reopened.load_model(manifest()).await?;
    assert_ne!(current.attestation_digest(), original_attestation);
    assert!(matches!(
        reopened
            .resolve_indeterminate("model.1", original, input)
            .await,
        Err(LocalModelError::Control(_))
    ));
    assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.driver.inner.inspect_calls.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn failed_unload_keeps_handle_and_accounting_without_retrying_effect()
-> Result<(), Box<dyn StdError>> {
    for fault in [
        MeasurementFault::ShortUnload,
        MeasurementFault::PresentAfterUnload,
        MeasurementFault::HostDevice,
    ] {
        let fixture = MeasurementFixture::new()?;
        let directory = tempfile::tempdir()?;
        let worker = fixture.open(&directory.path().join("unload.journal"))?;
        worker.load_model(manifest()).await?;
        fixture.set_fault(fault)?;
        assert!(worker.unload_model("model.1").await.is_err(), "{fault:?}");
        let retained = worker.resources().snapshot()?;
        assert_eq!(retained.loaded_bytes, 1_024);
        assert_eq!(
            retained.models.get("model.1"),
            Some(&ModelResourceState::Zombie)
        );
        assert_eq!(fixture.driver.inner.unload_calls.load(Ordering::SeqCst), 1);
        fixture.set_fault(MeasurementFault::None)?;
        assert!(worker.unload_model("model.1").await.is_err());
        assert!(worker.load_model(manifest()).await.is_err());
        assert_eq!(fixture.driver.inner.unload_calls.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.driver.inner.load_calls.load(Ordering::SeqCst), 1);
    }
    Ok(())
}

#[tokio::test]
async fn verified_absence_allows_release_and_requires_a_new_load_instance()
-> Result<(), Box<dyn StdError>> {
    let fixture = MeasurementFixture::new()?;
    let directory = tempfile::tempdir()?;
    let worker = fixture.open(&directory.path().join("unload-success.journal"))?;
    let first = worker.load_model(manifest()).await?;
    worker.unload_model("model.1").await?;
    assert_eq!(worker.resources().snapshot()?.loaded_bytes, 0);
    assert!(worker.resources().snapshot()?.models.is_empty());
    let next = worker.load_model(manifest()).await?;
    assert_ne!(next.load_instance, first.load_instance);
    assert_eq!(fixture.driver.inner.unload_calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.driver.inner.load_calls.load(Ordering::SeqCst), 2);
    Ok(())
}

#[tokio::test]
async fn either_grant_revocation_blocks_effects_and_preserves_loaded_resources()
-> Result<(), Box<dyn StdError>> {
    for revoke_physical in [true, false] {
        let fixture = MeasurementFixture::new()?;
        let directory = tempfile::tempdir()?;
        let worker = fixture.open(&directory.path().join("revoked.journal"))?;
        worker.load_model(manifest()).await?;
        let claims = fixture.authority.current.claims();
        if revoke_physical {
            fixture.physical_verifier.update_revocations(
                claims.authority_epoch,
                claims.revocation_revision + 1,
                BTreeSet::from([claims.nonce.clone()]),
            )?;
        } else {
            fixture.current_verifier.update_revocations(
                claims.authority_epoch,
                claims.revocation_revision + 1,
                "f".repeat(64),
                BTreeSet::from([claims.grant_id.clone()]),
            )?;
        }
        let input = verified_input();
        assert!(
            worker
                .run(
                    "model.1",
                    request("request.revoked", &input),
                    input,
                    &CancellationToken::new(),
                )
                .await
                .is_err()
        );
        assert!(worker.unload_model("model.1").await.is_err());
        assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 0);
        assert_eq!(fixture.driver.inner.unload_calls.load(Ordering::SeqCst), 0);
        assert_eq!(worker.resources().snapshot()?.loaded_bytes, 1_024);
    }
    Ok(())
}

#[tokio::test]
async fn dropped_measured_load_future_retains_unknown_generation_resources()
-> Result<(), Box<dyn StdError>> {
    let fixture = MeasurementFixture::new()?;
    let directory = tempfile::tempdir()?;
    let worker = fixture.open(&directory.path().join("dropped-load.journal"))?;
    fixture
        .driver
        .inner
        .load_pending
        .store(true, Ordering::SeqCst);
    let mut loading = Box::pin(worker.load_model(manifest()));
    poll_once_pending(loading.as_mut());
    assert_eq!(fixture.driver.inner.load_calls.load(Ordering::SeqCst), 1);
    drop(loading);
    let retained = worker.resources().snapshot()?;
    assert!(retained.fenced);
    assert_eq!(retained.reserved_load_bytes, 1_024);
    assert_eq!(
        retained.models.get("model.1"),
        Some(&ModelResourceState::RepairRequired)
    );
    assert!(worker.load_model(manifest()).await.is_err());
    assert_eq!(fixture.driver.inner.load_calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.driver.inner.unload_calls.load(Ordering::SeqCst), 0);
    Ok(())
}

#[tokio::test]
async fn dropped_measured_run_future_keeps_charge_and_inspects_once()
-> Result<(), Box<dyn StdError>> {
    let fixture = MeasurementFixture::new()?;
    let directory = tempfile::tempdir()?;
    let worker = fixture.open(&directory.path().join("dropped-run.journal"))?;
    worker.load_model(manifest()).await?;
    fixture
        .driver
        .inner
        .run_pending
        .store(true, Ordering::SeqCst);
    let input = verified_input();
    let original = request("request.dropped-run", &input);
    let cancellation = CancellationToken::new();
    let mut running =
        Box::pin(worker.run("model.1", original.clone(), input.clone(), &cancellation));
    poll_once_pending(running.as_mut());
    assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 1);
    drop(running);
    let retained = worker.resources().snapshot()?;
    assert!(retained.fenced);
    assert_eq!(retained.reserved_transient_bytes, 256);
    assert_eq!(retained.active_requests, 1);
    let result = worker
        .resolve_indeterminate("model.1", original, input)
        .await?;
    assert_eq!(result.state, LocalExecutionState::Completed);
    assert_eq!(fixture.driver.inner.run_calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.driver.inner.inspect_calls.load(Ordering::SeqCst), 1);
    let settled = worker.resources().snapshot()?;
    assert_eq!(settled.reserved_transient_bytes, 0);
    assert_eq!(settled.active_requests, 0);
    assert!(settled.fenced);
    Ok(())
}
