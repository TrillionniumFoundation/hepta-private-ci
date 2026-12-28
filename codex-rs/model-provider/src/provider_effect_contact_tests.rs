use super::tests::attested_fixture_config;
use super::tests::intent;
use super::*;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use wiremock::Mock;
use wiremock::MockServer;
use wiremock::ResponseTemplate;
use wiremock::matchers::method;
use wiremock::matchers::path;

#[tokio::test]
async fn refused_live_boundaries_make_no_http_dispatch_or_lookup() -> Result<(), String> {
    let server = MockServer::start().await;
    let adapter = HttpProviderEffectAdapter::new(attested_fixture_config(
        &server.uri(),
        "live-contact-refusal",
        1,
        61,
    ))?;
    let intent = intent();
    let checks = AtomicUsize::new(0);
    let refuse = || {
        checks.fetch_add(1, Ordering::SeqCst);
        Err("owner generation fenced")
    };
    assert_eq!(
        adapter
            .dispatch_with_payload_at_contact(&intent, b"payload", refuse)
            .await,
        Err("owner generation fenced")
    );
    assert_eq!(
        adapter.lookup_for_intent_at_contact(&intent, refuse).await,
        Err("owner generation fenced")
    );
    assert_eq!(checks.load(Ordering::SeqCst), 2);
    assert_eq!(
        server
            .received_requests()
            .await
            .map(|requests| requests.len()),
        Some(0)
    );
    Ok(())
}

#[tokio::test]
async fn lookup_rechecks_current_owner_after_indeterminate_dispatch() -> Result<(), String> {
    let server = MockServer::start().await;
    Mock::given(method("POST"))
        .and(path("/dispatch"))
        .respond_with(ResponseTemplate::new(503))
        .expect(1)
        .mount(&server)
        .await;
    let adapter = HttpProviderEffectAdapter::new(attested_fixture_config(
        &server.uri(),
        "live-contact-recovery",
        1,
        62,
    ))?;
    let intent = intent();
    let current = AtomicBool::new(true);
    let check = || {
        if current.load(Ordering::SeqCst) {
            Ok(())
        } else {
            Err("current owner unavailable")
        }
    };
    assert_eq!(
        adapter
            .dispatch_with_payload_at_contact(&intent, b"payload", check)
            .await,
        Ok(ProviderEffectDispatch::Unknown)
    );
    current.store(false, Ordering::SeqCst);
    assert_eq!(
        adapter.lookup_for_intent_at_contact(&intent, check).await,
        Err("current owner unavailable")
    );
    assert_eq!(
        server
            .received_requests()
            .await
            .map(|requests| requests.len()),
        Some(1)
    );
    Ok(())
}
