//! Real owners and signatures with explicitly artificial protocol source bytes.
//! No registered program, model forward, fit or adoption runs in this test.
use super::test_realm::Realm;
use super::test_realm::TestResult;
use super::test_realm::digest;
use super::*;
use crate::RegisteredSoftwareOutcomeOwnerV1;
use crate::registered_software_outcome::RegisteredProgramReceptionOwnerV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::SourceDraft;
use codex_hepta_types::Digest32;
use std::sync::Arc;

fn frames(bytes: &[u8]) -> TestResult<Vec<&[u8]>> {
    let mut cursor = bytes
        .strip_prefix(b"hepta.agentd.native-program-feedback-reception.v1\0")
        .ok_or("archive domain")?;
    let mut result = Vec::new();
    while !cursor.is_empty() {
        let prefix: [u8; 8] = cursor.get(..8).ok_or("archive prefix")?.try_into()?;
        let length = usize::try_from(u64::from_le_bytes(prefix))?;
        let body = cursor.get(8..8 + length).ok_or("archive frame")?;
        result.push(body);
        cursor = &cursor[8 + length..];
    }
    Ok(result)
}

#[tokio::test]
async fn original_native_reception_retains_full_source_bytes_and_refuses_substitution_or_reentry()
-> TestResult {
    let (_, parent) = math_tests::original();
    let realm = Realm::new(&parent).await?;
    let source = test_sources::install(&realm, &parent).await?;
    let outcome = Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(
        realm.memory.clone(),
        realm.access.clone(),
        realm.learning.clone(),
        realm.signer(LearningEvidenceRoleV1::Observer)?,
        realm.clock.clone(),
    )?);
    let same_storage_different_owner = Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(
        realm.memory.clone(),
        realm.access.clone(),
        realm.learning.clone(),
        realm.signer(LearningEvidenceRoleV1::Observer)?,
        realm.clock.clone(),
    )?);
    let directory = realm.root.join("native-original-reception");
    let receiver = RegisteredProgramReceptionOwnerV1::new(
        outcome.clone(),
        source.request.run_id.clone(),
        directory.clone(),
    )?;
    receiver.require_original_owner(&outcome)?;
    assert!(
        receiver
            .require_original_owner(&same_storage_different_owner)
            .is_err()
    );
    let mut changed = source.request.clone();
    changed.public_evidence_sha256 = digest("unexecuted-program").to_string();
    assert!(
        receiver
            .consume_original(&changed, &source.receipt)
            .await
            .is_err()
    );
    assert!(!directory.exists());
    // Actual new source revision with identical bytes cannot replace the
    // revision IDs already committed by the original Observer's relation.
    let original_index = source
        .receipt
        .feedback_memory
        .as_ref()
        .ok_or("original route")?;
    let first = realm
        .memory
        .read_citation(&realm.access, &source.receipt.semantic_source)
        .await?;
    let alias = realm
        .memory
        .append_source(
            &realm.access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "artificial-same-bytes-other-revision".into(),
                content: first.content,
                observed_at_unix_seconds: (realm.now / 1000) as i64,
            },
        )
        .await?;
    let alias_index = realm
        .memory
        .create_memory(
            &realm.access,
            &MemoryDraft {
                stable_key: "artificial-alias-feedback".into(),
                revision: MemoryRevisionDraft {
                    scope: original_index.scope.clone(),
                    content: original_index.content.clone(),
                    verification: original_index.verification,
                    lifecycle: original_index.lifecycle.clone(),
                    valid_from_unix_seconds: original_index.valid_from_unix_seconds,
                    valid_to_unix_seconds: original_index.valid_to_unix_seconds,
                    citations: vec![
                        alias.clone(),
                        original_index.citations[1].clone(),
                        original_index.citations[2].clone(),
                    ],
                },
            },
        )
        .await?;
    let aliased = crate::RegisteredSoftwareOutcomeReceiptV1 {
        append: source.receipt.append.clone(),
        semantic_source: alias,
        outcome_source: source.receipt.outcome_source.clone(),
        relation_digest: source.receipt.relation_digest,
        feedback_memory: Some(alias_index),
    };
    assert!(
        receiver
            .consume_original(&source.request, &aliased)
            .await
            .is_err()
    );
    assert!(!directory.exists());
    let actual = serde_json::to_value(
        receiver
            .consume_original(&source.request, &source.receipt)
            .await?,
    )?;
    assert_eq!(actual["status"], "original_received");
    assert!(actual["source_postcheck_error"].is_null());
    let bytes = std::fs::read(directory.join("ORIGINAL.bundle"))?;
    assert_eq!(
        actual["bundle_sha256"],
        Digest32::of_bytes(&bytes).to_string()
    );
    let bodies = frames(&bytes)?;
    assert_eq!(bodies.len(), 9);
    assert_eq!(
        bodies[0],
        crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(&source.request)?)?
    );
    let index = source
        .receipt
        .feedback_memory
        .as_ref()
        .ok_or("original route")?;
    assert_eq!(bodies[1], serde_json::to_vec(index)?);
    let authentication: serde_json::Value = serde_json::from_slice(bodies[2])?;
    assert_eq!(authentication["dataset_eligibility_checked"], false);
    for (position, reference) in index.citations.iter().enumerate() {
        let original = realm.memory.read_citation(&realm.access, reference).await?;
        assert_eq!(bodies[4 + position * 2], original.content);
    }
    let retained: serde_json::Value =
        serde_json::from_slice(&std::fs::read(directory.join("RECEPTION.json"))?)?;
    assert_eq!(retained, actual);
    assert!(
        receiver
            .consume_original(&source.request, &source.receipt)
            .await
            .is_err()
    );
    assert_eq!(std::fs::read(directory.join("ORIGINAL.bundle"))?, bytes);
    drop(receiver);
    drop(same_storage_different_owner);
    drop(outcome);
    realm.close().await?;
    Ok(())
}

#[tokio::test]
async fn explicit_independent_software_original_uses_its_own_signed_producer_profile() -> TestResult {
    let (_,parent)=math_tests::original();
    let realm=Realm::new(&parent).await?;
    let source=test_sources::install_independent(&realm,&parent).await?;
    let owner=Arc::new(RegisteredSoftwareOutcomeOwnerV1::new(realm.memory.clone(),realm.access.clone(),realm.learning.clone(),
        realm.signer(LearningEvidenceRoleV1::Observer)?,realm.clock.clone())?);
    let directory=realm.root.join("independent-original-reception");
    let receiver=RegisteredProgramReceptionOwnerV1::new(owner,source.request.run_id.clone(),directory.clone())?;
    let receipt=serde_json::to_value(receiver.consume_original(&source.request,&source.receipt).await?)?;
    assert_eq!(receipt["status"],"original_received");
    assert!(receipt["source_postcheck_error"].is_null());
    let archive=std::fs::read(directory.join("ORIGINAL.bundle"))?;
    let original=realm.memory.read_citation(&realm.access,&source.receipt.outcome_source).await?;
    assert!(original.content.starts_with(b"hepta.agentd.independently-verified-registered-program-observation.v1"));
    assert_eq!(frames(&archive)?[6],original.content);
    drop(receiver);realm.close().await?;Ok(())
}
