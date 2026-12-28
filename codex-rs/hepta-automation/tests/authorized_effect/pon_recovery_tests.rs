use super::*;
use std::sync::Arc;

use codex_hepta_automation::AsyncAuthorizedEffectDriver;
use codex_hepta_automation::AuthorizedEffectFuture;
use codex_hepta_automation::AuthorizedProviderEffectRequest;
use codex_hepta_automation::MAX_PON_PACKET_RECOVERY_BYTES;
use codex_hepta_automation::PonPacketRecoveryV1;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

async fn inspection_pool(fixture: &Fixture, store: &AutomationStore) -> sqlx::SqlitePool {
    let sqlite_home = AbsolutePathBuf::from_absolute_path(fixture.layout.automation_root())
        .expect("absolute SQLite home");
    SqliteConfig::from_sqlite_home(sqlite_home)
        .open_durable_evidence_pool(store.path())
        .await
        .expect("open fixture inspection pool")
}

struct PacketDriver {
    packet: PonPacketRecoveryV1,
    calls: Arc<AtomicUsize>,
    provide_identity: bool,
}

impl PacketDriver {
    fn new(bytes: &[u8]) -> Self {
        Self {
            packet: PonPacketRecoveryV1::from_wire_packet(bytes).expect("packet"),
            calls: Arc::new(AtomicUsize::new(0)),
            provide_identity: true,
        }
    }
}

impl AuthorizedEffectDriver for PacketDriver {
    fn provider_effect_key(
        &self,
        intent: &AuthorizedEffectIntent,
    ) -> Result<Option<ProviderEffectKey>, AuthorizedEffectDriverError> {
        if !self.provide_identity {
            return Ok(None);
        }
        Ok(Some(
            ProviderEffectKey::for_operation(
                &intent.destination_id,
                &intent.run_id,
                &intent.step_id,
            )
            .expect("provider key"),
        ))
    }

    fn pon_packet_recovery(
        &self,
        _intent: &AuthorizedEffectIntent,
        _wire_payload: &[u8],
    ) -> Result<Option<PonPacketRecoveryV1>, AuthorizedEffectDriverError> {
        Ok(Some(self.packet.clone()))
    }

    fn dispatch(
        &mut self,
        _request: &AuthorizedEffectRequest<'_>,
    ) -> Result<AuthorizedEffectProviderReceipt, AuthorizedEffectDriverError> {
        self.calls.fetch_add(1, Ordering::Relaxed);
        panic!("crash after durable barrier and provider contact");
    }
}

impl AsyncAuthorizedEffectDriver for PacketDriver {
    fn pon_packet_recovery(
        &self,
        _intent: &AuthorizedEffectIntent,
        _wire_payload: &[u8],
    ) -> Result<Option<PonPacketRecoveryV1>, AuthorizedEffectDriverError> {
        Ok(Some(self.packet.clone()))
    }

    fn dispatch<'a>(
        &'a mut self,
        _request: AuthorizedProviderEffectRequest<'a>,
    ) -> AuthorizedEffectFuture<'a> {
        self.calls.fetch_add(1, Ordering::Relaxed);
        Box::pin(async {
            Ok(AuthorizedEffectProviderReceipt {
                outcome: AuthorizedEffectOutcome::Indeterminate,
                receipt_digest: Sha256Digest::for_bytes(b"unknown-contact"),
            })
        })
    }
}

#[tokio::test]
async fn crash_recovers_exact_packet_and_preserves_no_redispatch_barrier() {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "pon-crash");
    let mut mismatch = PacketDriver::new(b"other-packet");
    assert!(matches!(
        store
            .execute_authorized_taskflow_effect(
                &authority,
                &mut mismatch,
                &effect,
                EFFECT_PAYLOAD,
                &owner,
                &signed,
                &expected,
                "pon-dispatch",
                /*now_ms*/ 29,
            )
            .await,
        Err(AuthorizedEffectError::BindingMismatch),
    ));
    assert_eq!(mismatch.calls.load(Ordering::Relaxed), 0);
    assert!(
        store
            .pending_authorized_taskflow_effects(/*limit*/ 8)
            .await
            .expect("pending")
            .is_empty()
    );
    let worker_store = store.clone();
    let worker_authority = authority.clone();
    let worker_effect = effect.clone();
    let worker_owner = owner.clone();
    let worker_signed = signed.clone();
    let worker_expected = expected.clone();
    let crashed = tokio::spawn(async move {
        let mut driver = PacketDriver::new(EFFECT_PAYLOAD);
        worker_store
            .execute_authorized_taskflow_effect(
                &worker_authority,
                &mut driver,
                &worker_effect,
                EFFECT_PAYLOAD,
                &worker_owner,
                &worker_signed,
                &worker_expected,
                "pon-dispatch",
                /*now_ms*/ 30,
            )
            .await
    })
    .await
    .expect_err("provider contact panic");
    assert!(crashed.is_panic());
    store.close().await;
    let reopened = AutomationStore::open(&fixture.layout)
        .await
        .expect("reopen");
    let pending = reopened
        .pending_authorized_taskflow_effects(/*limit*/ 8)
        .await
        .expect("pending");
    assert_eq!(pending.len(), 1);
    assert_eq!(
        pending[0].pon_packet_recovery_bytes_v1,
        Some(EFFECT_PAYLOAD.len() as u32)
    );
    assert_eq!(
        reopened
            .authorized_pon_packet_recovery(&pending[0])
            .await
            .expect("original packet"),
        Some(PonPacketRecoveryV1::from_wire_packet(EFFECT_PAYLOAD).expect("packet")),
    );
    let mut changed = pending[0].clone();
    changed.payload_digest = Sha256Digest::for_bytes(b"different-packet");
    assert!(matches!(
        reopened.authorized_pon_packet_recovery(&changed).await,
        Err(AuthorizedEffectError::TaskFlow(TaskFlowError::Conflict(_))),
    ));
    let mut driver = RecordingDriver::receipt(AuthorizedEffectOutcome::Succeeded, b"duplicate");
    assert!(matches!(
        reopened
            .execute_authorized_taskflow_effect(
                &authority,
                &mut driver,
                &effect,
                EFFECT_PAYLOAD,
                &owner,
                &signed,
                &expected,
                "pon-dispatch",
                /*now_ms*/ 31,
            )
            .await,
        Err(AuthorizedEffectError::RecoveryRequired),
    ));
    assert_eq!(driver.calls, 0);
}

#[tokio::test]
async fn async_recovery_drift_rejects_without_consuming_grant_or_writing_attempt() {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "pon-async");
    let mut driver = PacketDriver::new(b"different-packet");
    assert!(matches!(
        store
            .execute_authorized_taskflow_effect_async(
                &authority,
                &mut driver,
                &effect,
                EFFECT_PAYLOAD,
                &owner,
                &signed,
                &expected,
                "pon-async-dispatch",
                /*now_ms*/ 30,
            )
            .await,
        Err(AuthorizedEffectError::BindingMismatch),
    ));
    assert!(
        store
            .pending_authorized_taskflow_effects(/*limit*/ 8)
            .await
            .expect("pending")
            .is_empty()
    );
    assert_eq!(driver.calls.load(Ordering::Relaxed), 0);
    driver.packet = PonPacketRecoveryV1::from_wire_packet(EFFECT_PAYLOAD).expect("packet");
    store
        .execute_authorized_taskflow_effect_async(
            &authority,
            &mut driver,
            &effect,
            EFFECT_PAYLOAD,
            &owner,
            &signed,
            &expected,
            "pon-async-dispatch",
            /*now_ms*/ 31,
        )
        .await
        .expect("same grant remains usable");
    assert_eq!(driver.calls.load(Ordering::Relaxed), 1);
    let pending = store
        .pending_authorized_taskflow_effects(/*limit*/ 8)
        .await
        .expect("pending");
    assert_eq!(
        store
            .authorized_pon_packet_recovery(&pending[0])
            .await
            .expect("read"),
        Some(driver.packet)
    );
}

#[tokio::test]
async fn default_driver_keeps_wire_payload_out_of_recovery_storage() {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "digest-only");
    let mut driver = RecordingDriver::receipt(AuthorizedEffectOutcome::Indeterminate, b"unknown");
    store
        .execute_authorized_taskflow_effect(
            &authority,
            &mut driver,
            &effect,
            EFFECT_PAYLOAD,
            &owner,
            &signed,
            &expected,
            "digest-only-dispatch",
            /*now_ms*/ 30,
        )
        .await
        .expect("ordinary driver");
    let pending = store
        .pending_authorized_taskflow_effects(/*limit*/ 8)
        .await
        .expect("pending");
    assert_eq!(pending[0].pon_packet_recovery_bytes_v1, None);
    assert_eq!(
        store
            .authorized_pon_packet_recovery(&pending[0])
            .await
            .expect("no packet"),
        None
    );
}

#[test]
fn packet_constructor_checks_size_before_copy_and_debug_omits_bytes() {
    assert!(PonPacketRecoveryV1::from_wire_packet(b"").is_err());
    assert!(
        PonPacketRecoveryV1::from_wire_packet(&vec![1; MAX_PON_PACKET_RECOVERY_BYTES + 1]).is_err()
    );
    let largest = PonPacketRecoveryV1::from_wire_packet(&vec![1; MAX_PON_PACKET_RECOVERY_BYTES])
        .expect("bounded packet");
    assert_eq!(largest.as_bytes().len(), MAX_PON_PACKET_RECOVERY_BYTES);
    let packet = PonPacketRecoveryV1::from_wire_packet(b"private-debug-marker").expect("packet");
    assert!(!format!("{packet:?}").contains("private-debug-marker"));
}

#[tokio::test]
async fn recovery_rejects_corrupt_type_length_and_payload_binding() {
    let fixture = Fixture::new();
    let (store, owner, effect, expected) = prepared_effect_store(&fixture).await;
    let (authority, signed, _authority_dir) = final_use(expected.clone(), "pon-corruption");
    let mut driver = PacketDriver::new(EFFECT_PAYLOAD);
    store
        .execute_authorized_taskflow_effect_async(
            &authority,
            &mut driver,
            &effect,
            EFFECT_PAYLOAD,
            &owner,
            &signed,
            &expected,
            "pon-corruption-dispatch",
            /*now_ms*/ 30,
        )
        .await
        .expect("original attempt");
    let pending = store
        .pending_authorized_taskflow_effects(/*limit*/ 8)
        .await
        .expect("pending");
    let pool = inspection_pool(&fixture, &store).await;
    let mut connection = pool.acquire().await.expect("fixture writer");
    sqlx::query("DROP TRIGGER taskflow_effect_dispatch_attempts_no_update")
        .execute(&mut *connection)
        .await
        .expect("simulate corrupted fixture");
    sqlx::query("PRAGMA ignore_check_constraints=ON")
        .execute(&mut *connection)
        .await
        .expect("simulate corruption below SQL constraints");
    for statement in [
        "UPDATE taskflow_effect_dispatch_attempts SET pon_packet_recovery_v1=zeroblob(1048577)",
        "UPDATE taskflow_effect_dispatch_attempts SET pon_packet_recovery_v1='effect-payload'",
        "UPDATE taskflow_effect_dispatch_attempts SET pon_packet_recovery_v1=zeroblob(14)",
    ] {
        sqlx::query(statement)
            .execute(&mut *connection)
            .await
            .expect("fixture corruption");
        assert!(
            matches!(
                store.authorized_pon_packet_recovery(&pending[0]).await,
                Err(AuthorizedEffectError::TaskFlow(TaskFlowError::Corrupt(_))),
            ),
            "{statement}"
        );
    }
    assert_eq!(driver.calls.load(Ordering::Relaxed), 1);
}

#[path = "pon_recovery_lifecycle_tests.rs"]
mod lifecycle;
