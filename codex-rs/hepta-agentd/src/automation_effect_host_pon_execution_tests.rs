use super::super::pon_packet::tests::support::PacketFixture;
use super::super::pon_rpc_test_support::ControlHarness;
use super::*;
use anyhow::Context;
use std::sync::Arc;

#[derive(Clone, Copy)]
enum Handoff {
    Worker,
    BeforeSpawn,
}

#[derive(Clone, Copy)]
enum Denial {
    AdmissionClosed,
    LeaseExpired,
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn packet_provider_handoff_rechecks_owner_before_physical_contact() -> anyhow::Result<()> {
    denied_handoff(Handoff::Worker, Denial::AdmissionClosed).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn packet_prepared_provider_rechecks_admission_at_last_spawn_boundary() -> anyhow::Result<()>
{
    denied_handoff(Handoff::BeforeSpawn, Denial::AdmissionClosed).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn packet_prepared_provider_rechecks_real_lease_expiry_at_last_spawn_boundary()
-> anyhow::Result<()> {
    denied_handoff(Handoff::BeforeSpawn, Denial::LeaseExpired).await
}

async fn denied_handoff(handoff: Handoff, denial: Denial) -> anyhow::Result<()> {
    let setup = PacketFixture::setup().await?;
    let control = ControlHarness::start(&setup.base, setup.local.host.clone()).await?;
    let remaining_lease_ms = match denial {
        Denial::AdmissionClosed => 60_000,
        Denial::LeaseExpired => 2_000,
    };
    let fixture = setup.prepare(remaining_lease_ms).await?;
    let gate = Arc::new(ProviderEntryGate::with_wait_budget(Duration::from_secs(4)));
    let worker_gate = Arc::clone(&gate);
    let state = Arc::clone(&control.state);
    let store = fixture.base.store.clone();
    let intent = fixture.intent.clone();
    let lease_expires_at_ms = fixture.prepared.lease_expires_at_ms.context("live lease")?;
    let runtime = tokio::runtime::Handle::current();
    let closer = std::thread::spawn(move || -> anyhow::Result<_> {
        worker_gate.wait_until_entered()?;
        let pending = runtime
            .block_on(store.authorized_taskflow_effect_attempt(
                &intent.run_id,
                &intent.step_id,
                intent.attempt,
            ))?
            .context("durable attempt must precede native entry")?;
        let denial_result = match denial {
            Denial::AdmissionClosed => state.mark_draining().map_err(anyhow::Error::from),
            Denial::LeaseExpired => {
                let entered_at = super::super::pon_packet::now_ms()?;
                anyhow::ensure!(entered_at < lease_expires_at_ms, "gate must precede expiry");
                anyhow::ensure!(lease_expires_at_ms - entered_at <= 2_001);
                while super::super::pon_packet::now_ms()? < lease_expires_at_ms {
                    std::thread::sleep(Duration::from_millis(5));
                }
                // Leave admission open: this regression must fail on the real
                // stored lease expiry, not on an unrelated readiness failure.
                state.require_effect_ready().map_err(anyhow::Error::from)
            }
        };
        worker_gate.release()?;
        denial_result?;
        Ok(pending)
    });
    let dispatch_started_ms = super::super::pon_packet::now_ms()?;
    let result = fixture
        .local
        .host
        .execute_with_budget(
            &fixture.base.store,
            AgentdEffectExecution {
                intent: &fixture.intent,
                wire_payload: &fixture.bytes,
                material_profile: EffectMaterialProfile::PonPacket,
                signed_grant: &fixture.grant,
                command_id: "handoff-command",
                now_ms: dispatch_started_ms,
                dispatch_budget: ProviderDispatchBudget::ControlDeadline(
                    Instant::now() + Duration::from_secs(65),
                ),
                control_state: Some(&control.state),
                provider_entry_gate: matches!(handoff, Handoff::Worker).then_some(gate.as_ref()),
                provider_spawn_gate: matches!(handoff, Handoff::BeforeSpawn)
                    .then_some(gate.as_ref()),
            },
        )
        .await;
    let pending_before = closer
        .join()
        .map_err(|_| anyhow::anyhow!("handoff controller panicked"))?
        .with_context(|| {
            format!(
                "provider handoff failed: dispatch_started_ms={dispatch_started_ms}, \
                 lease_expires_at_ms={lease_expires_at_ms}, dispatch_result={result:?}"
            )
        })?;
    let error = result
        .err()
        .context("lost packet authority must refuse physical contact")?;
    assert!(
        error
            .to_string()
            .contains(&AuthorizedEffectDriverError::BeforeProviderContact.to_string())
    );
    assert!(!fixture.root.join("last-payload").try_exists()?);
    assert!(!fixture.root.join("dispatches").try_exists()?);
    // The FinalUse nonce and immutable attempt already existed at the gate.
    // BeforeContact adds the original local no-contact observation; it cannot
    // refund the nonce, erase the attempt or alter its payload/provider binding.
    assert_eq!(fixture.local.host.authority.capacity()?.used_nonces, 1);
    assert_eq!(
        fixture
            .base
            .store
            .authorized_taskflow_effect_attempt(
                &fixture.intent.run_id,
                &fixture.intent.step_id,
                fixture.intent.attempt,
            )
            .await?,
        Some(pending_before)
    );
    assert!(
        fixture
            .base
            .store
            .read_terminal_authorized_taskflow_effect_receipt(
                &fixture.intent.run_id,
                &fixture.intent.step_id,
                fixture.intent.attempt,
            )
            .await?
            .is_none()
    );
    control.shutdown().await?;
    fixture.base.store.close().await;
    Ok(())
}
