//! The first real Worker waits on its independent Observer while the second
//! real Worker reaches Prepare. Their immutable predecessor signatures must
//! both commit without re-preparation or a second provider call.

use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_infer_core::durable_control::DurableInferenceControl;

use crate::TestResult;
use crate::endpoint;
use crate::host;
use crate::observer;
use crate::reply_loss;
use crate::response;
use crate::successful;

pub(super) async fn capture_two(
    host: &host::ProcessHost,
    server: &wiremock::MockServer,
    observer: Arc<observer::Observer>,
) -> TestResult<()> {
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("observer-concurrent"),
        observer,
        endpoint::ReplyMode::HoldAfterPersist,
    )
    .await?;
    let proxy = reply_loss::ReplyLoss::observe(&codex_hepta_agentd::native_capture_socket_path_v1(
        &host.identity.control_socket,
    ))
    .await?;
    let first_binding = host.admit(5).await?;
    let second_binding = host.admit(6).await?;
    let first_config =
        host.capture_config(5, &endpoint, host.originals[5].clone(), &host.policy)?;
    let second_config =
        host.capture_config(6, &endpoint, host.originals[6].clone(), &host.policy)?;
    let first_provider = response::mount_response(server, "binary-concurrent-a").await;
    let second_provider = response::mount_response(server, "binary-concurrent-b").await;
    let release = async {
        tokio::time::timeout(Duration::from_secs(5), endpoint.saved.notified()).await?;
        // Observe both original Prepare frames at the actual IPC boundary,
        // rather than relying on a sleep to manufacture a scheduler race.
        tokio::time::timeout(Duration::from_secs(5), async {
            while proxy.prepares.load(Ordering::SeqCst) != 2 {
                tokio::time::sleep(Duration::from_millis(2)).await;
            }
        })
        .await?;
        assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
        endpoint.release.notify_one();
        tokio::time::timeout(Duration::from_secs(5), endpoint.saved.notified()).await?;
        endpoint.release.notify_one();
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    };
    let (first, second, released) = tokio::join!(
        host.worker(5, &first_binding, Some(&first_config)),
        host.worker(6, &second_binding, Some(&second_config)),
        release
    );
    released?;
    let first = successful(first?)?;
    let second = successful(second?)?;
    for value in [&first, &second] {
        assert_eq!(value["capture"]["state"], "known_commit");
        assert_eq!(value["capture"]["receipt"]["state"], "witness_acknowledged");
    }
    assert_ne!(
        first["capture"]["receipt"]["event_digest"],
        second["capture"]["receipt"]["event_digest"]
    );
    assert_eq!(proxy.commits.load(Ordering::SeqCst), 2);
    assert_eq!(proxy.prepares.load(Ordering::SeqCst), 2);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 2);
    assert_eq!(first_provider.requests().len(), 1);
    assert_eq!(second_provider.requests().len(), 1);
    let first = DurableInferenceControl::open(host.journal(5), 16_384)?;
    let second = DurableInferenceControl::open(host.journal(6), 16_384)?;
    let first = first
        .native_capture_record(&host.request_id(5))?
        .ok_or("first capture")?;
    let second = second
        .native_capture_record(&host.request_id(6))?
        .ok_or("second capture")?;
    assert_ne!(
        first.request.expected_predecessor, second.request.expected_predecessor,
        "serialized preparation must bind the new actual ledger head"
    );
    endpoint.stop().await?;
    proxy.stop().await?;
    Ok(())
}
