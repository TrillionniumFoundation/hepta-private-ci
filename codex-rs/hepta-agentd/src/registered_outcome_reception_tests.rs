//! Real owners and signatures with explicitly artificial protocol source bytes.
//! No registered program, model forward, fit or adoption runs in this test.
use super::test_realm::{Realm, TestResult, digest};
use super::*;
use crate::RegisteredSoftwareOutcomeOwnerV1;
use crate::registered_software_outcome::RegisteredProgramReceptionOwnerV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::Digest32;
use std::sync::Arc;

fn frames(bytes: &[u8]) -> TestResult<Vec<&[u8]>> {
    let mut cursor = bytes.strip_prefix(b"hepta.agentd.native-program-feedback-reception.v1\0").ok_or("archive domain")?;
    let mut result = Vec::new();
    while !cursor.is_empty() {
        let prefix: [u8;8] = cursor.get(..8).ok_or("archive prefix")?.try_into()?;
        let length = usize::try_from(u64::from_le_bytes(prefix))?;
        let body = cursor.get(8..8+length).ok_or("archive frame")?;
        result.push(body);
        cursor = &cursor[8+length..];
    }
    Ok(result)
}

#[tokio::test]
async fn original_native_reception_retains_full_source_bytes_and_refuses_substitution_or_reentry() -> TestResult {
    let (_, parent) = math_tests::original();
    let realm = Realm::new(&parent).await?;
    let source = test_sources::install(&realm, &parent).await?;
    let outcome = Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(
        realm.memory.clone(), realm.access.clone(), realm.learning.clone(),
        realm.signer(LearningEvidenceRoleV1::Observer)?, realm.clock.clone(),
    )?);
    let same_storage_different_owner = Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(
        realm.memory.clone(), realm.access.clone(), realm.learning.clone(),
        realm.signer(LearningEvidenceRoleV1::Observer)?, realm.clock.clone(),
    )?);
    let directory = realm.root.join("native-original-reception");
    let receiver = RegisteredProgramReceptionOwnerV1::new(outcome.clone(), source.request.run_id.clone(), directory.clone())?;
    receiver.require_original_owner(&outcome)?;
    assert!(receiver.require_original_owner(&same_storage_different_owner).is_err());
    let mut changed = source.request.clone();
    changed.public_evidence_sha256 = digest("unexecuted-program").to_string();
    assert!(receiver.consume_original(&changed, &source.receipt).await.is_err());
    assert!(!directory.exists());
    let actual = serde_json::to_value(receiver.consume_original(&source.request, &source.receipt).await?)?;
    assert_eq!(actual["status"], "original_received");
    assert!(actual["source_postcheck_error"].is_null());
    let bytes = std::fs::read(directory.join("ORIGINAL.bundle"))?;
    assert_eq!(actual["bundle_sha256"], Digest32::of_bytes(&bytes).to_string());
    let bodies = frames(&bytes)?;
    assert_eq!(bodies.len(), 9);
    assert_eq!(bodies[0], crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(&source.request)?)?);
    let index = source.receipt.feedback_memory.as_ref().ok_or("original route")?;
    assert_eq!(bodies[1], serde_json::to_vec(index)?);
    let authentication: serde_json::Value = serde_json::from_slice(bodies[2])?;
    assert_eq!(authentication["dataset_eligibility_checked"], false);
    for (position, reference) in index.citations.iter().enumerate() {
        let original = realm.memory.read_citation(&realm.access, reference).await?;
        assert_eq!(bodies[4+position*2], original.content);
    }
    let retained: serde_json::Value = serde_json::from_slice(&std::fs::read(directory.join("RECEPTION.json"))?)?;
    assert_eq!(retained, actual);
    assert!(receiver.consume_original(&source.request, &source.receipt).await.is_err());
    assert_eq!(std::fs::read(directory.join("ORIGINAL.bundle"))?, bytes);
    drop(receiver);
    drop(same_storage_different_owner);
    drop(outcome);
    realm.close().await?;
    Ok(())
}
