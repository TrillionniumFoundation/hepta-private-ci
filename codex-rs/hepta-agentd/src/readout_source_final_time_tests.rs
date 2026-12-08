//! Real protected time, Memory/Artifact owners and new signature window.
//! These are scalar authorization mechanisms, not software targets or model
//! training. Full Dataset cut behavior is tested in the ledger package.
use super::*;
use crate::registered_software_outcome::fresh::recheck_source_session_window;
use crate::{NewResearchLearningNamespaceV1,ResearchLearningNamespaceV1,ResearchLearningPathsV1};
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_learning_ledger::{LearningEvidenceRoleV1,SignedLearningEvidenceV1};
use ed25519_dalek::Signer;
use std::cell::Cell;
use std::time::Duration;
use pretty_assertions::assert_eq;

fn legacy_test_error(error:Box<dyn std::error::Error+Send+Sync>) -> Box<dyn std::error::Error> {error}

#[tokio::test]
async fn final_source_session_window_after_artifact_io_refuses_zero_scalar_calls() -> TestResult {
    let c=Context::new()?;let memory=c.initialize().await?;
    let (request,usage)=granted(&c,&memory).await?;
    let (_publisher,owner,mut source)=setup(&c)?;
    let paths=ResearchLearningPathsV1 {data_directory:c.root.join("time-namespace-data"),custody_directory:c.root.join("time-namespace-custody")};
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:paths.clone(),namespace:"research:final-source-time-mechanism".into(),purpose_digest:digest("actual source time mechanics"),
        objective_digest:digest("authored scalar only; no Dataset or software label"),authority_lifetime_ms:300_000,
        clock_policy:HostAuthorityClockPolicyV1 {maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    }).map_err(legacy_test_error)?;
    let learning=namespace.learning().map_err(legacy_test_error)?;
    // Only this test's actual newly generated, independently enrolled key.
    // No product entry accepts an arbitrary signature payload.
    let key=codex_hepta_supervisor::load_signing_key_from_path(&paths.custody_directory.join("evaluator.seed"))?;
    let calls=Cell::new(0_u32);let delays=Cell::new(0_u32);
    let returned=memory.with_current_replay_sources_v1(&request.consumer,&request.purpose,&[usage],artifact_replay_budget(),|live| -> TestResult<_> {
        Ok(source.with_current_source(live,|entry| -> TestResult<_> {
            entry.current_observation_for_owner(&owner)?;
            let prepared=live.current_unix_milliseconds()?.0;let expires=i64::try_from(prepared/1000+3)?;
            let payload=serde_json::to_vec(&serde_json::json!({"fixture":"new distinct source-window mechanism","prepared_ms":prepared,"expires_seconds":expires}))?;
            let (original,verified)=learning.try_with_writer(|writer| -> TestResult<_> {
                let verifier=writer.verifier();
                let mut original=SignedLearningEvidenceV1 {evidence_id:id("actual-source-window-fixture"),
                    principal_id:id("research:final-source-time-mechanism:evaluator"),role:LearningEvidenceRoleV1::Evaluator,
                    trust_digest:verifier.trust_digest(),scope_digest:verifier.scope_digest(),objective_digest:verifier.objective_digest(),
                    authority_epoch:verifier.authority_epoch(),issued_at:prepared,expires_at:prepared+60_000,
                    payload_digest:Digest32::of_bytes(&payload),signature:[0;64]};
                original.signature=key.sign(&original.signing_bytes()).to_bytes();
                let verified=verifier.verify(LearningEvidenceRoleV1::Evaluator,&original,&payload,prepared)?;
                recheck_source_session_window(&verified,writer,prepared,expires,live.current_unix_milliseconds()?.0).map_err(legacy_test_error)?;
                Ok((original,verified))
            })??;
            // A real wait models completed Artifact I/O crossing the source
            // session boundary; the protected clock is never substituted.
            delays.set(delays.get()+1);
            let deadline=u64::try_from(expires)?*1000;
            std::thread::sleep(Duration::from_millis(deadline.saturating_sub(c.clock.now_unix_ms()?)+20));
            entry.current_observation_for_owner(&owner)?;
            let original_return=learning.try_with_writer(|writer| -> TestResult<_> {
                let now=live.current_unix_milliseconds()?.0;
                // The ordinary new signature is still valid. The distinct
                // source window, not Replay or an unrelated owner, must refuse.
                verified.revalidate_current(writer.verifier(),now)?;
                let check=recheck_source_session_window(&verified,writer,prepared,expires,now);
                if check.is_ok() {calls.set(calls.get()+1);}
                Ok((check.err().ok_or("expired source window entered scalar callback")?.to_string(),original))
            })??;
            live.check_current()?;Ok(original_return)
        })?)
    }).await?;
    returned.source_postcheck?;
    let artifact=returned.outcome?;artifact.source_postcheck?;
    let (error,original)=artifact.outcome?;
    assert_eq!((error,calls.get(),delays.get()),("new source-session preparation window ended".to_owned(),0,1));
    assert_ne!(original.signature,[0;64]);
    memory.close().await;Ok(())
}

#[tokio::test]
async fn final_replay_window_after_artifact_io_refuses_zero_scalar_calls() -> TestResult {
    let c=Context::new()?;let memory=c.initialize().await?;
    let (mut request,previous)=granted(&c,&memory).await?;
    let (_publisher,owner,mut source)=setup(&c)?;
    request.expires_at_unix_seconds=i64::try_from(c.clock.now_unix_ms()?/1000+8)?;
    let usage=memory.grant_shared_experience(&c.access(),&request,previous.policy_revision()).await?;
    let calls=Cell::new(0_u32);let delays=Cell::new(0_u32);
    let returned=memory.with_current_replay_sources_v1(&request.consumer,&request.purpose,&[usage],artifact_replay_budget(),|live| -> TestResult<_> {
        Ok(source.with_current_source(live,|entry| -> TestResult<_> {
            entry.current_observation_for_owner(&owner)?;live.check_current()?;
            delays.set(delays.get()+1);
            let deadline=u64::try_from(request.expires_at_unix_seconds)?*1000;
            std::thread::sleep(Duration::from_millis(deadline.saturating_sub(c.clock.now_unix_ms()?)+20));
            let check=live.current_unix_milliseconds();
            if check.is_ok() {calls.set(calls.get()+1);}
            Ok(check.err().ok_or("expired real Replay entered scalar callback")?)
        })?)
    }).await?;
    assert!(returned.source_postcheck.is_err());
    let artifact=returned.outcome?;assert!(artifact.source_postcheck.is_err());
    assert!(matches!(artifact.outcome?,E::Memory(codex_hepta_memory::CognitiveStoreError::AccessDenied(ref text)) if text=="shared use time window ended"));
    assert_eq!((calls.get(),delays.get()),(0,1));
    memory.close().await;Ok(())
}

#[tokio::test]
async fn actual_source_revocation_after_scalar_return_keeps_original_value() -> TestResult {
    let c=Context::new()?;let memory=c.initialize().await?;
    let (request,usage)=granted(&c,&memory).await?;
    let (_publisher,owner,mut source)=setup(&c)?;let calls=Cell::new(0_u32);
    let returned=memory.with_current_replay_sources_v1(&request.consumer,&request.purpose,&[usage],artifact_replay_budget(),|live| -> TestResult<_> {
        Ok(source.with_current_source(live,|entry| -> TestResult<_> {
            entry.current_observation_for_owner(&owner)?;live.current_unix_milliseconds()?;
            calls.set(calls.get()+1);let value=2_u64*3;
            c.admin.revoke(LEASE,1,[27;32])?;
            assert!(live.check_current().is_err());Ok(value)
        })?)
    }).await?;
    assert!(returned.source_postcheck.is_err());
    let artifact=returned.outcome?;assert!(artifact.source_postcheck.is_err());
    assert_eq!((artifact.outcome?,calls.get()),(6,1));
    memory.close().await;Ok(())
}
