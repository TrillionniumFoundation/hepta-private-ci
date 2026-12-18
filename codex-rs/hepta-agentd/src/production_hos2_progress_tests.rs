//! A stalled external issuer must not stall observation or release its worker slot.

use super::ExternalTestIssuer;
use super::host_fixture;
use super::run_production_operation_reconciler;
use crate::AgentdError;
use crate::AgentdFinalUseGrantProvider;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_memory::HOS2_DESTINATION_V1;
use codex_hepta_memory::HOS2_INSTALL_TOPIC_V1;
use codex_hepta_memory::Hos2DeliveryId;
use codex_hepta_memory::LocalOutcomeState;
use codex_hepta_operations::OperationIntentV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::error::Error;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;
use tokio_util::sync::CancellationToken;

struct GatedIssuer {
    inner: ExternalTestIssuer,
    calls: AtomicUsize,
    entered: tokio::sync::Notify,
    release: Mutex<mpsc::Receiver<()>>,
}

impl AgentdFinalUseGrantProvider for GatedIssuer {
    fn signed_grant(&self, binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, AgentdError> {
        match self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst) {
            0 => self.inner.signed_grant(binding),
            1 => {
                *self
                    .inner
                    .binding
                    .lock()
                    .map_err(|error| AgentdError::Protocol(error.to_string()))? =
                    Some(binding.clone());
                self.entered.notify_one();
                // This gate outlives the five-second progress assertion. Its
                // sender is dropped on panic, so the blocking worker can drain.
                self.release
                    .lock()
                    .map_err(|error| AgentdError::Protocol(error.to_string()))?
                    .recv_timeout(Duration::from_secs(/*secs*/ 15))
                    .map_err(|error| AgentdError::Protocol(error.to_string()))?;
                Err(AgentdError::Protocol(
                    "gated external fixture refuses renewal".to_string(),
                ))
            }
            _ => Err(AgentdError::Protocol(
                "unexpected replacement issuer request".to_string(),
            )),
        }
    }
}

#[tokio::test]
async fn blocked_issuer_preserves_unknown_observation_and_cancelled_waiter_capacity()
-> Result<(), Box<dyn Error>> {
    let (release, receiver) = mpsc::channel();
    let issuer = Arc::new(GatedIssuer {
        inner: ExternalTestIssuer {
            key: SigningKey::from_bytes(&[57; 32]),
            enabled: AtomicBool::new(/*v*/ true),
            invalid_first_signature: AtomicBool::new(/*v*/ true),
            requests: AtomicUsize::new(/*v*/ 0),
            binding: Mutex::new(/*t*/ None),
        },
        calls: AtomicUsize::new(/*v*/ 0),
        entered: tokio::sync::Notify::new(),
        release: Mutex::new(receiver),
    });
    let fixture = host_fixture(issuer.clone(), issuer.inner.key.verifying_key().to_bytes()).await?;
    // The invalid first signature creates the real private pre-boundary proof.
    assert!(
        fixture
            .host
            .dispatch_with_grant_provider(fixture.queued.clone())
            .await
            .is_err()
    );
    assert_eq!(
        fixture
            .host
            .writer()
            .status(&fixture.queued.occurrence_key)
            .await?,
        LocalOutcomeState::Indeterminate
    );
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.device.installs.load(Ordering::SeqCst), 0);
    let retained_provider_refs = Arc::strong_count(&issuer);

    let mut unknown_request = fixture.request.clone();
    // The rejected D is not a terminal predecessor. A separate explicit
    // namespace makes this unknown request admissible before renewal.
    unknown_request.delivery = Hos2DeliveryId::new([1; 16], [3; 16], /*sequence*/ 1)?;
    let unknown_intent = OperationIntentV1::new(
        StableId::new("hos2:host:blocked-issuer-unknown")?,
        StableId::new(fixture.owner.as_str())?,
        StableId::new(HOS2_DESTINATION_V1)?,
        Digest32::of_bytes(unknown_request.to_json()?.as_bytes()),
        unknown_request.scope_digest(),
        Generation::new(/*value*/ 1)?,
        /*expected_predecessor*/ None,
    )?;
    let unknown = fixture
        .host
        .writer()
        .prepare_operation(
            unknown_intent,
            HOS2_INSTALL_TOPIC_V1,
            unknown_request.to_json()?,
        )
        .await?;
    fixture
        .host
        .writer()
        .mark_indeterminate(
            &unknown.occurrence_key,
            "fixture lost its pre-entry process",
        )
        .await?;

    // Keep the original claim and retry backoff. Reconciler progress is only
    // meaningful once this recorded pre-boundary rejection becomes eligible.
    let now_ms = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    let backoff_remaining_ms = fixture
        .reauthorization_eligible_at_unix_ms
        .saturating_sub(now_ms);
    tokio::time::sleep(Duration::from_millis(backoff_remaining_ms)).await;

    let cancellation = CancellationToken::new();
    let _cancel_on_exit = cancellation.clone().drop_guard();
    let mut worker = tokio::spawn(run_production_operation_reconciler(
        Arc::clone(&fixture.host),
        fixture.interval,
        cancellation.clone(),
    ));
    let mut joined = false;
    let observation: Result<(), Box<dyn Error>> = async {
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), issuer.entered.notified()).await?;
        let observed_before = fixture
            .device
            .queried
            .lock()
            .map_err(|error| error.to_string())?
            .len();
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 5);
        loop {
            let observed_original_d = fixture
                .device
                .queried
                .lock()
                .map_err(|error| error.to_string())?[observed_before..]
                .contains(&unknown_request.delivery);
            if observed_original_d {
                break;
            }
            if Instant::now() >= deadline {
                return Err(
                    "in-flight issuer blocked observation of the original unknown D".into(),
                );
            }
            tokio::time::sleep(Duration::from_millis(/*millis*/ 10)).await;
        }

        cancellation.cancel();
        let completed = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), &mut worker).await?;
        joined = true;
        completed??;

        // The actual provider remains inside its gate. Cancellation may stop
        // waiting, but a second public dispatch must not acquire a new slot.
        let second = tokio::time::timeout(
            Duration::from_secs(/*secs*/ 5),
            fixture
                .host
                .dispatch_with_grant_provider(fixture.queued.clone()),
        )
        .await?;
        if !matches!(second, Err(AgentdError::Overloaded { .. })) {
            return Err("cancelling the reconciler released the active issuer capacity".into());
        }
        if issuer.calls.load(Ordering::SeqCst) != 2
            || fixture.device.installs.load(Ordering::SeqCst) != 0
        {
            return Err("cancelled renewal created a replacement grant or native effect".into());
        }
        if *issuer
            .inner
            .binding
            .lock()
            .map_err(|error| error.to_string())?
            != Some(fixture.expected.clone())
        {
            return Err("renewal changed the original durable final-use binding".into());
        }
        if fixture
            .host
            .writer()
            .status(&unknown.occurrence_key)
            .await?
            != LocalOutcomeState::Indeterminate
        {
            return Err(
                "observation changed the unknown effect into a committed or resent effect".into(),
            );
        }
        Ok(())
    }
    .await;

    // Clean up before surfacing any behavioral error. This joins the owned
    // reconciler and waits for the original blocking closure to drop its
    // captured provider Arc; that closure also owns the existing worker permit.
    cancellation.cancel();
    let released = release.send(());
    let joined_cleanup: Result<(), Box<dyn Error>> = async {
        if !joined {
            tokio::time::timeout(Duration::from_secs(/*secs*/ 5), &mut worker).await???;
        }
        Ok(())
    }
    .await;
    let drained = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        while Arc::strong_count(&issuer) != retained_provider_refs {
            tokio::time::sleep(Duration::from_millis(/*millis*/ 10)).await;
        }
    })
    .await;
    let cleanup_errors = [
        released.map_err(|error| format!("gate release: {error}")),
        joined_cleanup.map_err(|error| format!("reconciler join: {error}")),
        drained.map_err(|error| format!("blocking closure drain: {error}")),
    ]
    .into_iter()
    .filter_map(Result::err)
    .collect::<Vec<_>>();
    if !cleanup_errors.is_empty() {
        return Err(format!(
            "HOS2 gated issuer cleanup failed: {}; observation: {observation:?}",
            cleanup_errors.join("; ")
        )
        .into());
    }
    eprintln!("HOS2 gated issuer cleanup completed");
    observation?;
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 2);
    assert_eq!(fixture.device.installs.load(Ordering::SeqCst), 0);
    Ok(())
}
