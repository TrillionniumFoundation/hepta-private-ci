use super::*;
use crate::neuron_microbatch::*;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::Ordering;

#[path = "neuron_authorizer_test_support.rs"]
mod support;
use support::*;

fn assert_no_dispatch(
    client: &UnixNeuronFinalUseAuthorizerV1,
    model: &ModelFixture,
    original: &[u8],
    calls: &Calls,
) {
    assert_eq!(client.authority.capacity().unwrap().used_nonces, 0);
    assert_eq!(model.bytes(), original);
    assert_eq!(calls.get(), (0, 0));
}

#[tokio::test]
async fn exact_neuron_operation_reaches_original_worker_once() -> Result<()> {
    let issuer = IssuerFixture::new().await?;
    let model = ModelFixture::new(issuer.root.path());
    let client = issuer.client();
    let mut worker = model.worker(&client);
    let (mut reconstruction, calls) = model.model();
    let before = client.authority.frontier()?;
    let (server, requests) = issuer.serve(&model.plan, vec![Reply::Grant]);
    let signed = issuer.request(&client, &model.plan).await?;
    server.await??;
    assert_eq!(requests.load(Ordering::SeqCst), 1);
    assert_eq!(signed.grant.binding, model.plan.final_use_binding());
    assert_eq!(client.authority.capacity()?.used_nonces, 0);
    assert_eq!(client.authority.frontier()?, before);
    let result = reconstruction.execute_authorized(
        &mut worker,
        model.now,
        &model.plan,
        &signed,
        NeuronHostResourceSampleV1::default(),
    )?;
    verify_neuron_feature_receipt_v1(&model.request(), &result.feature_receipt)?;
    assert_eq!(
        result.feature_receipt.status,
        NeuronFeatureTerminalStatusV1::Succeeded
    );
    assert_eq!(
        result.feature_receipt.drive_q24,
        vec![Q, -Q, Q / 2, 2 * Q, -Q]
    );
    assert_eq!(
        result.feature_receipt.prediction_q24,
        vec![Q / 2, Q / 2, Q / 2, 0, -Q / 4]
    );
    assert_eq!(result.execution.metric_sequence, 2);
    assert!(!result.execution.authority.grants_any());
    assert!(!result.feature_receipt.authority.grants_any());
    assert_eq!(calls.get(), (1, 1));
    assert_eq!(client.authority.capacity()?.used_nonces, 1);
    let committed = client.authority.frontier()?;
    assert_ne!(committed, before);
    assert_eq!(issuer.frontier.load("fixture-neuron-issuer")?, committed);
    let bytes = model.bytes();
    drop(reconstruction);
    drop(worker);
    drop(client);
    // New local claim-store/worker/model handles, same retained external owners.
    let cold = issuer.client();
    assert_eq!(cold.authority.frontier()?, committed);
    let mut worker = model.worker(&cold);
    let (mut reconstruction, calls) = model.model();
    assert_eq!(
        reconstruction.execute_authorized(
            &mut worker,
            model.now,
            &model.plan,
            &signed,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::PlanReplayed)
    );
    assert_eq!(model.bytes(), bytes);
    assert_eq!(cold.authority.capacity()?.used_nonces, 1);
    assert_eq!(calls.get(), (0, 0));
    issuer.finish().await?;
    Ok(())
}

#[tokio::test]
async fn mismatched_grant_binding_rejected_without_claim_or_intent() -> Result<()> {
    for field in 0..5 {
        let issuer = IssuerFixture::new().await?;
        let model = ModelFixture::new(issuer.root.path());
        let client = issuer.client();
        let _worker = model.worker(&client);
        let (_reconstruction, calls) = model.model();
        let original = model.bytes();
        let (server, requests) = issuer.serve(&model.plan, vec![Reply::WrongBinding(field)]);
        let error = issuer.request(&client, &model.plan).await.unwrap_err();
        assert!(error.to_string().contains("does not bind the exact plan"));
        server.await??;
        assert_eq!(requests.load(Ordering::SeqCst), 1);
        assert_no_dispatch(&client, &model, &original, &calls);
        issuer.finish().await?;
    }
    Ok(())
}

#[tokio::test]
async fn revoked_expired_or_forged_grant_never_dispatches() -> Result<()> {
    for (reply, expected) in [
        (Reply::Revoked, FinalUseError::Revoked),
        (Reply::Expired, FinalUseError::Expired),
        (Reply::Forged, FinalUseError::InvalidSignature),
    ] {
        let issuer = IssuerFixture::new().await?;
        let model = ModelFixture::new(issuer.root.path());
        let client = issuer.client();
        let mut worker = model.worker(&client);
        let (mut reconstruction, calls) = model.model();
        let original = model.bytes();
        let (server, requests) = issuer.serve(&model.plan, vec![reply]);
        let signed = issuer.request(&client, &model.plan).await?;
        server.await??;
        assert_eq!(requests.load(Ordering::SeqCst), 1);
        assert_eq!(
            reconstruction.execute_authorized(
                &mut worker,
                model.now,
                &model.plan,
                &signed,
                NeuronHostResourceSampleV1::default(),
            ),
            Err(NeuronMicrobatchErrorV1::FinalUse(expected))
        );
        assert_no_dispatch(&client, &model, &original, &calls);
        issuer.finish().await?;
    }
    Ok(())
}

#[tokio::test]
async fn denial_advances_same_owner_and_stale_head_is_rejected() -> Result<()> {
    let issuer = IssuerFixture::new().await?;
    let model = ModelFixture::new(issuer.root.path());
    let client = issuer.client();
    let mut worker = model.worker(&client);
    let (mut reconstruction, calls) = model.model();
    let original = model.bytes();
    let (server, requests) =
        issuer.serve(&model.plan, vec![Reply::Grant, Reply::Denied, Reply::Stale]);
    let signed = issuer.request(&client, &model.plan).await?;
    let denial = issuer.request(&client, &model.plan).await.unwrap_err();
    assert!(denial.to_string().contains("denied neuron microbatch"));
    assert_eq!(client.authority.revocation_head()?.revision, 2);
    assert_eq!(
        reconstruction.execute_authorized(
            &mut worker,
            model.now,
            &model.plan,
            &signed,
            NeuronHostResourceSampleV1::default(),
        ),
        Err(NeuronMicrobatchErrorV1::FinalUse(FinalUseError::Revoked))
    );
    let stale = issuer.request(&client, &model.plan).await.unwrap_err();
    assert_eq!(
        stale.downcast_ref::<FinalUseError>(),
        Some(&FinalUseError::StaleRevocationHead)
    );
    assert_eq!(client.authority.revocation_head()?.revision, 2);
    server.await??;
    assert_eq!(requests.load(Ordering::SeqCst), 3);
    assert_no_dispatch(&client, &model, &original, &calls);
    issuer.finish().await?;
    Ok(())
}

#[tokio::test]
async fn malformed_or_oversized_response_never_dispatches() -> Result<()> {
    for reply in [
        Reply::WrongSchema,
        Reply::Ambiguous,
        Reply::Oversized,
        Reply::Malformed,
    ] {
        let issuer = IssuerFixture::new().await?;
        let model = ModelFixture::new(issuer.root.path());
        let client = issuer.client();
        let _worker = model.worker(&client);
        let (_reconstruction, calls) = model.model();
        let original = model.bytes();
        let (server, requests) = issuer.serve(&model.plan, vec![reply]);
        let error = issuer.request(&client, &model.plan).await.unwrap_err();
        match reply {
            Reply::WrongSchema => assert!(error.to_string().contains("response schema")),
            Reply::Ambiguous => assert!(error.to_string().contains("exactly one outcome")),
            Reply::Oversized => assert!(error.to_string().contains("response exceeds its bound")),
            Reply::Malformed => assert!(error.downcast_ref::<serde_json::Error>().is_some()),
            _ => unreachable!(),
        }
        server.await??;
        assert_eq!(requests.load(Ordering::SeqCst), 1);
        assert_no_dispatch(&client, &model, &original, &calls);
        issuer.finish().await?;
    }
    Ok(())
}

#[tokio::test]
async fn timeout_does_not_fallback_or_claim() -> Result<()> {
    let mut issuer = IssuerFixture::new().await?;
    issuer.config.issuer_timeout_ms = 5_000;
    let model = ModelFixture::new(issuer.root.path());
    let client = issuer.client();
    let _worker = model.worker(&client);
    let (_reconstruction, calls) = model.model();
    let original = model.bytes();
    let (server, requests) = issuer.serve(&model.plan, vec![Reply::NoReply]);
    let error = issuer.request(&client, &model.plan).await.unwrap_err();
    assert!(error.to_string().contains("request timed out"));
    // Observe the exact request, EOF on timeout and absence of another connection.
    server.await??;
    assert_eq!(requests.load(Ordering::SeqCst), 1);
    assert_no_dispatch(&client, &model, &original, &calls);
    issuer.finish().await?;
    Ok(())
}

#[tokio::test]
async fn strong_trust_uses_provided_clock_and_frontier() -> Result<()> {
    struct UnavailableClock;
    impl AuthorityClock for UnavailableClock {
        fn now_unix_ms(&self) -> std::result::Result<u64, AuthorityTrustError> {
            Err(AuthorityTrustError::Unavailable)
        }
    }
    let issuer = IssuerFixture::new().await?;
    let failed = UnixNeuronFinalUseAuthorizerV1::from_config(
        issuer.config.clone(),
        Arc::new(UnavailableClock),
        issuer.frontier.clone(),
    )
    .err()
    .expect("clock refusal before local authority creation");
    assert_eq!(
        failed.downcast_ref::<FinalUseError>(),
        Some(&FinalUseError::Unavailable)
    );
    assert!(!issuer.config.authority_state_dir.exists());
    let path = issuer.root.path().join("wrong-frontier");
    std::fs::create_dir(&path)?;
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o700))?;
    let mut wrong = FinalUseFrontier::for_initial_head(&issuer.config.revocations)?;
    wrong.state_sha256 = [17; 32];
    let frontier = FileAuthorityFrontierStoreV1::create(
        std::fs::File::open(path)?,
        "fixture-neuron-issuer".to_owned(),
        wrong,
    )?;
    let failed = UnixNeuronFinalUseAuthorizerV1::from_config(
        issuer.config.clone(),
        issuer.clock.clone(),
        Arc::new(frontier),
    )
    .err()
    .expect("wrong retained external frontier rejected");
    assert_eq!(
        failed.downcast_ref::<FinalUseError>(),
        Some(&FinalUseError::AntiRollbackViolation)
    );
    issuer.finish().await?;
    Ok(())
}

#[tokio::test]
async fn pinned_process_mismatch_rejects_before_request() -> Result<()> {
    let mut issuer = IssuerFixture::new().await?;
    let actual = &mut issuer.config.issuer_process_identity.executable_sha256;
    let different = if actual.starts_with('a') { "b" } else { "a" };
    actual.replace_range(..1, different);
    let model = ModelFixture::new(issuer.root.path());
    let client = issuer.client();
    let _worker = model.worker(&client);
    let (_reconstruction, calls) = model.model();
    let original = model.bytes();
    let (server, requests) = issuer.serve(&model.plan, vec![Reply::DisconnectBeforeRequest]);
    let error = issuer.request(&client, &model.plan).await.unwrap_err();
    assert!(error.to_string().contains("process identity mismatch"));
    server.await??;
    assert_eq!(requests.load(Ordering::SeqCst), 0);
    assert_no_dispatch(&client, &model, &original, &calls);
    issuer.finish().await?;
    Ok(())
}
