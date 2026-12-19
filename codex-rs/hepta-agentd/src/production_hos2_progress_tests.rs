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

#[tokio::test]
async fn busy_issuer_precedes_withdrawn_authority_without_authorizing_new_effects()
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
    let authority_current = Arc::new(AtomicBool::new(/*v*/ true));
    let current = Arc::clone(&authority_current);
    let original_verifier = super::host_fixture_verifier();
    let verifier: Arc<dyn codex_hepta_memory::ProductionAuthorityVerifier> = Arc::new(
        move |lease: &codex_hepta_memory::ProductionAuthorityLease,
              expected: &codex_hepta_contracts::AgentId|
              -> Result<(), String> {
            if !current.load(Ordering::SeqCst) {
                return Err("authority withdrawn by external fixture".to_string());
            }
            original_verifier.verify(lease, expected)
        },
    );
    let fixture = super::host_fixture_with_verifier(
        issuer.clone(),
        issuer.inner.key.verifying_key().to_bytes(),
        verifier,
    )
    .await?;
    assert!(
        fixture
            .host
            .dispatch_with_grant_provider(fixture.queued.clone())
            .await
            .is_err()
    );
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.device.installs.load(Ordering::SeqCst), 0);
    let retained_provider_refs = Arc::strong_count(&issuer);
    let host = Arc::clone(&fixture.host);
    let queued = fixture.queued.clone();
    let mut waiter = tokio::spawn(async move { host.dispatch_with_grant_provider(queued).await });
    let mut joined = false;

    let admission: Result<(), Box<dyn Error>> = async {
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), issuer.entered.notified()).await?;
        waiter.abort();
        let cancelled = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), &mut waiter).await?;
        joined = true;
        assert!(cancelled.unwrap_err().is_cancelled());

        // Withdraw the authority through the original live verifier. Merely
        // changing a Fleet lifecycle fixture would not revoke this verifier.
        authority_current.store(/*val*/ false, Ordering::SeqCst);
        assert!(matches!(
            fixture.host.writer().verify_current_authority().await,
            Err(codex_hepta_memory::ProductionWriterError::AuthorityRejected(_))
        ));
        let second = tokio::time::timeout(
            Duration::from_secs(/*secs*/ 5),
            fixture
                .host
                .dispatch_with_grant_provider(fixture.queued.clone()),
        )
        .await?;
        eprintln!("HOS2 occupied issuer with withdrawn authority: {second:?}");
        if !matches!(second, Err(AgentdError::Overloaded { .. })) {
            return Err(
                "occupied issuer capacity must be checked before asynchronous owner preflight"
                    .into(),
            );
        }
        assert_eq!(issuer.calls.load(Ordering::SeqCst), 2);
        assert_eq!(fixture.device.installs.load(Ordering::SeqCst), 0);
        Ok(())
    }
    .await;

    // Always release the actual blocking provider before surfacing a failure.
    // Awaiting cancellation has not released its permit or started a new issuer.
    let released = release.send(());
    if !joined {
        waiter.abort();
        let cancelled = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), &mut waiter).await?;
        assert!(cancelled.unwrap_err().is_cancelled());
    }
    released?;
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        while Arc::strong_count(&issuer) != retained_provider_refs {
            tokio::time::sleep(Duration::from_millis(/*millis*/ 10)).await;
        }
    })
    .await?;

    // Once capacity is free, the unchanged live verifier must still reject.
    // Repeating this owner rejection also proves a failed preflight returns
    // its unused reservation; it must not turn the next request into busy.
    for _ in 0..2 {
        let refused = tokio::time::timeout(
            Duration::from_secs(/*secs*/ 5),
            fixture
                .host
                .dispatch_with_grant_provider(fixture.queued.clone()),
        )
        .await?
        .expect_err("withdrawn authority must never obtain a final-use grant");
        assert!(
            refused
                .to_string()
                .contains("authority withdrawn by external fixture")
        );
    }
    assert_eq!(issuer.calls.load(Ordering::SeqCst), 2);
    assert_eq!(fixture.device.installs.load(Ordering::SeqCst), 0);
    assert_eq!(
        *issuer
            .inner
            .binding
            .lock()
            .map_err(|error| error.to_string())?,
        Some(fixture.expected.clone())
    );
    admission
}

#[tokio::test]
async fn invalid_binding_returns_unused_reservation_without_calling_the_issuer()
-> Result<(), Box<dyn Error>> {
    let issuer = Arc::new(ExternalTestIssuer {
        key: SigningKey::from_bytes(&[57; 32]),
        enabled: AtomicBool::new(/*v*/ true),
        invalid_first_signature: AtomicBool::new(/*v*/ true),
        requests: AtomicUsize::new(/*v*/ 0),
        binding: Mutex::new(/*t*/ None),
    });
    let fixture = host_fixture(issuer.clone(), issuer.key.verifying_key().to_bytes()).await?;
    let mut mismatched = fixture.queued.clone();
    mismatched.payload_json.push(' ');
    for _ in 0..2 {
        assert!(
            fixture
                .host
                .dispatch_with_grant_provider(mismatched.clone())
                .await
                .is_err()
        );
        assert_eq!(issuer.requests.load(Ordering::SeqCst), 0);
    }
    // The failed binding checks returned their unused reservations. The
    // original valid request can reach its real issuer, whose deliberately
    // invalid first signature still cannot authorize a destination effect.
    assert!(
        fixture
            .host
            .dispatch_with_grant_provider(fixture.queued.clone())
            .await
            .is_err()
    );
    assert_eq!(issuer.requests.load(Ordering::SeqCst), 1);
    assert_eq!(fixture.device.installs.load(Ordering::SeqCst), 0);
    Ok(())
}
