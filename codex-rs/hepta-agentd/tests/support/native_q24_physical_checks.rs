//! Negative controls call the new driver directly, without relying on the
//! outer Native observation helper to discover later owner changes.
use std::collections::BTreeSet;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_worker_host::native_app_server::*;
use crate::{TestResult, final_use, live};
use crate::q24_artifacts::Q24Artifacts;
use crate::q24_publication::milliseconds;

pub async fn final_use_rejections(live: &live::Live, runtime: &NativeQ24EncoderRuntimeV1) -> TestResult<()> {
    for fault in ["signature", "binding", "claimed", "revoked", "expired", "missing-authority"] {
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let cell = fixture.candidate.head().cell_id().clone();
        let generation = fixture.candidate.head().generation();
        let (replay, _, profile) = live.grant(&format!("fixture.q24.{fault}"), live::seconds()? + 3600).await?;
        let mut loaded = fixture.load()?;
        let prepared = replay.prepare_native_q24_encoder(&live.store, &live.control, &profile,
            fixture.session(&mut loaded), runtime.clone(), final_use::context(milliseconds()? + 60_000)).await?;
        let request = prepared.request().clone();
        let plan = prepared.plan().clone();
        let mut issuer = final_use::Issuer::new(generation, fault != "missing-authority")?;
        let mut signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
        match fault {
            "signature" => signed.signature[0] ^= 1,
            "binding" => {
                signed.grant.binding.subject_id = "fixture.other.consumer".into();
                issuer.resign(&mut signed)?;
            }
            "claimed" => { issuer.authority.claim(&signed, &plan.final_use_binding())?; }
            "revoked" => issuer.authority.update_revocations(FinalUseRevocations {
                authority_epoch: 1, revision: 2,
                revoked_grant_ids: BTreeSet::from([signed.grant.grant_id.clone()]),
            })?,
            "expired" => {
                signed.grant.expires_at_unix_ms = milliseconds()?.saturating_sub(/*rhs*/ 1);
                issuer.resign(&mut signed)?;
            }
            "missing-authority" => (),
            _ => return Err("unknown fixture fault".into()),
        }
        let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
        assert!(encoder.encode_for_cells(&request, std::slice::from_ref(&cell)).is_err(), "{fault}");
        let driver = encoder.into_driver();
        assert!(driver.last_failure().is_some(), "{fault}");
        std::assert_eq!(driver.work().authorized_backend_entries, 0, "{fault}");
        std::assert_eq!(driver.work().projection_invocations, 0, "{fault}");
        assert!(driver.execution_receipt().is_none(), "{fault}");
        drop(driver);
        issuer.readback(plan.digest(), /*expected_sequence*/ 0)?;
    }
    Ok(())
}

pub async fn source_and_component_rejections(live: &live::Live, runtime: &NativeQ24EncoderRuntimeV1)
    -> TestResult<()>
{
    for component in 0..3 {
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let cell = fixture.candidate.head().cell_id().clone();
        let generation = fixture.candidate.head().generation();
        let manifest = [&fixture.base_manifest, &fixture.adapter_manifest, &fixture.head_manifest][component];
        let file = fixture.publication.directory.path().join("manifests")
            .join(format!("{}.manifest-v2", manifest.manifest_digest));
        let (replay, _, profile) = live.grant(&format!("fixture.q24.component.{component}"),
            live::seconds()? + 3600).await?;
        let mut loaded = fixture.load()?;
        let prepared = replay.prepare_native_q24_encoder(&live.store, &live.control, &profile,
            fixture.session(&mut loaded), runtime.clone(), final_use::context(milliseconds()? + 60_000)).await?;
        let request = prepared.request().clone();
        let plan = prepared.plan().clone();
        let mut issuer = final_use::Issuer::new(generation, /*authorized*/ true)?;
        let signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
        std::fs::remove_file(file)?;
        let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
        assert!(encoder.encode_for_cells(&request, std::slice::from_ref(&cell)).is_err());
        let driver = encoder.into_driver();
        assert!(matches!(driver.last_failure(), Some(NativeQ24EncoderErrorV1::Artifact(_))));
        std::assert_eq!(driver.work().projection_invocations, 0);
        assert!(driver.execution_receipt().is_none());
        drop(driver);
        issuer.readback(plan.digest(), /*expected_sequence*/ 0)?;
    }

    let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
    let cell = fixture.candidate.head().cell_id().clone();
    let generation = fixture.candidate.head().generation();
    let (replay, grant, profile) = live.grant("fixture.q24.source-revoked", live::seconds()? + 3600).await?;
    let mut loaded = fixture.load()?;
    let prepared = replay.prepare_native_q24_encoder(&live.store, &live.control, &profile,
        fixture.session(&mut loaded), runtime.clone(), final_use::context(milliseconds()? + 60_000)).await?;
    let request = prepared.request().clone();
    let plan = prepared.plan().clone();
    let mut issuer = final_use::Issuer::new(generation, /*authorized*/ true)?;
    let signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
    live.store.revoke_shared_experience(&live.owner, &grant).await?;
    let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
    assert!(encoder.encode_for_cells(&request, std::slice::from_ref(&cell)).is_err());
    let driver = encoder.into_driver();
    assert!(matches!(driver.last_failure(), Some(NativeQ24EncoderErrorV1::Source(_))));
    std::assert_eq!(driver.work().source_owner_checks, 1);
    std::assert_eq!(driver.work().projection_invocations, 0);
    assert!(driver.execution_receipt().is_none());
    drop(driver);
    issuer.readback(plan.digest(), /*expected_sequence*/ 0)?;

    let length = live.observed.request_payload().len();
    assert!(length > 1 && length <= 1024);
    let mut too_narrow = Q24Artifacts::new(length - 1)?;
    let mut loaded = too_narrow.load()?;
    let (replay, _, profile) = live.grant("fixture.q24.complete-too-wide", live::seconds()? + 3600).await?;
    assert!(matches!(replay.prepare_native_q24_encoder(&live.store, &live.control, &profile,
        too_narrow.session(&mut loaded), runtime.clone(), final_use::context(milliseconds()? + 60_000)).await,
        Err(NativeQ24EncoderErrorV1::Binding("complete request exceeds declared base width"))));
    Ok(())
}

pub async fn completed_work_does_not_keep_current_authorization(live: &live::Live,
    runtime: &NativeQ24EncoderRuntimeV1) -> TestResult<()>
{
    for change in ["base", "adapter", "head", "head-generation", "selector", "source"] {
        let mut fixture = Q24Artifacts::new(/*width*/ 1024)?;
        let cell = fixture.candidate.head().cell_id().clone();
        let generation = fixture.candidate.head().generation();
        let (replay, grant, profile) = live.grant(&format!("fixture.q24.after.{change}"), live::seconds()? + 3600).await?;
        let mut loaded = fixture.load()?;
        let prepared = replay.prepare_native_q24_encoder(&live.store, &live.control, &profile,
            fixture.session(&mut loaded), runtime.clone(), final_use::context(milliseconds()? + 60_000)).await?;
        let request = prepared.request().clone();
        let plan = prepared.plan().clone();
        let mut issuer = final_use::Issuer::new(generation, /*authorized*/ true)?;
        let signed = issuer.signed(&plan, milliseconds()? + 30_000)?;
        let mut encoder = prepared.into_shared_encoder(&mut issuer.worker, &signed)?;
        let batch = encoder.encode_for_cells(&request, std::slice::from_ref(&cell))?;
        let driver = encoder.into_driver();
        let receipt = driver.execution_receipt().ok_or("actual completion missing")?.clone();
        let historical = driver.work().clone();
        std::assert_eq!(historical.projection_invocations, 2);
        drop(driver);
        issuer.readback(plan.digest(), /*expected_sequence*/ 2)?;
        // The effect is already acknowledged. A later owner change denies
        // subsequent material use, not the existence/cost of that old effect.
        match change {
            "base" => fixture.withdraw(crate::cell_support::digest("fixture:base-dataset"))?,
            "adapter" => fixture.withdraw(crate::cell_support::digest("fixture:adapter-dataset"))?,
            "head" => fixture.withdraw(crate::cell_support::source().dataset_digest)?,
            "head-generation" => {
                fixture.advance_head()?;
                assert!(fixture.head.predict(&fixture.artifacts, &batch, milliseconds()?).is_err());
            }
            "selector" => {
                let mut trust = fixture.selector.trust.clone();
                trust.selectors[0].revoked_at = Some(milliseconds()?);
                fixture.selector.verifier = codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1::new(
                    trust, &fixture.publication.config.trust)?;
            }
            "source" => {
                live.store.revoke_shared_experience(&live.owner, &grant).await?;
                assert!(replay.read_observation(&live.store).await.is_err());
            }
            _ => return Err("unknown after-completion change".into()),
        }
        if change == "source" {
            // Artifact selection is independent of the withdrawn Replay use.
            // Neither this valid material snapshot nor the old ACK restores it.
            fixture.session(&mut loaded).material(milliseconds()?)?;
        } else {
            assert!(fixture.session(&mut loaded).material(milliseconds()?).is_err(), "{change}");
        }
        std::assert_eq!(receipt.plan_digest, plan.digest());
    }
    Ok(())
}
