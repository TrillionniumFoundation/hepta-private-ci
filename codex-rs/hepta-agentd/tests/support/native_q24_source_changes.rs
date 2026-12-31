//! Exact source expiry and revision changes after preparation, before the
//! direct synchronous Encoder entry. These are owner/interface controls.
use std::time::Duration;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_memory::MemoryRevisionDraft;
use crate::{TestResult, final_use, live};
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_publication::milliseconds;

pub async fn check(live: &live::Live, runtime: &NativeQ24EncoderRuntimeV1) -> TestResult<()> {
    for change in ["expiry", "revision"] {
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let cell = fixture.candidate.head().cell_id().clone();
        let generation = fixture.candidate.head().generation();
        let expires = live::seconds()? + if change == "expiry" { 2 } else { 3600 };
        let deadline = if change == "expiry" { u64::try_from(expires)? * 1000 }
            else { milliseconds()? + 60_000 };
        let (replay, _, profile) = live.grant(&format!("fixture.q24.source-{change}"), expires).await?;
        let mut loaded = fixture.load()?;
        let prepared = replay.prepare_native_q24_encoder(&live.store, &live.control, &profile,
            fixture.session(&mut loaded), runtime.clone(), final_use::context(deadline)).await?;
        let request = prepared.request().clone();
        let plan = prepared.plan().clone();
        let mut issuer = final_use::Issuer::new(generation, /*authorized*/ true)?;
        let expiry = if change == "expiry" { deadline } else { milliseconds()? + 30_000 };
        let signed = issuer.signed(&plan, expiry)?;
        if change == "expiry" {
            // Bounded real-clock wait only to cross this real grant's boundary.
            tokio::time::timeout(Duration::from_secs(/*secs*/ 3), async {
                while milliseconds()? < deadline {
                    tokio::time::sleep(Duration::from_millis(/*millis*/ 5)).await;
                }
                Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
            }).await??;
        } else {
            let old = live.saved.memory();
            let changed = live.store.revise_memory(&live.owner, &old.id.memory_id, old.id.revision,
                &MemoryRevisionDraft {
                    scope: old.scope.clone(), content: format!("{} ", old.content),
                    verification: old.verification, lifecycle: old.lifecycle.clone(),
                    valid_from_unix_seconds: old.valid_from_unix_seconds,
                    valid_to_unix_seconds: old.valid_to_unix_seconds, citations: old.citations.clone(),
                }).await?;
            std::assert_eq!(changed.id.revision, old.id.revision + 1);
            assert_ne!(changed.content_sha256, old.content_sha256);
        }
        let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
        assert!(encoder.encode_for_cells(&request, std::slice::from_ref(&cell)).is_err());
        let driver = encoder.into_driver();
        if change == "revision" {
            assert!(matches!(driver.last_failure(), Some(NativeQ24EncoderErrorV1::Source(_))));
            std::assert_eq!(driver.work().source_owner_checks, 1);
        } else {
            assert!(matches!(driver.last_failure(), Some(NativeQ24EncoderErrorV1::Binding(
                "physical execution deadline"))));
        }
        std::assert_eq!(driver.work().projection_invocations, 0);
        assert!(driver.execution_receipt().is_none());
        drop(driver);
        issuer.readback(plan.digest(), /*expected_sequence*/ 0)?;
    }
    Ok(())
}
