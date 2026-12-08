use std::sync::Arc;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::memory_cell_test_support::Fixture;
use super::memory_cell_test_support::Verifier;
use super::memory_cell_test_support::fixture;
use super::memory_cell_test_support::revision;
use super::memory_cell_test_support::source;
use super::*;

#[tokio::test]
async fn typed_owner_binding_spends_once_and_excludes_the_answer() {
    let f = fixture().await;
    let authorized = f
        .writer
        .authorize_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("current durable source");
    assert!(
        !serde_json::to_string(&authorized)
            .expect("binding encoding")
            .contains("retry-cache")
    );
    assert_eq!(
        f.query.key.question().expect("typed question"),
        "What is the recovery for pipeline-42?"
    );
    let admission = f
        .writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("first admission");
    assert_eq!(admission.binding(), &authorized);
    assert_eq!(admission.query(), &f.query);
    f.writer
        .revalidate_memory_cell(&admission)
        .await
        .expect("source remains current");
    let execution_digest = Digest32::of_bytes(b"independent-host-execution");
    let receipt = f
        .writer
        .finish_memory_cell(&admission, execution_digest)
        .await
        .expect("one completion");
    assert_eq!(receipt.binding, authorized);
    assert_eq!(receipt.execution_digest, execution_digest);
    assert!(!receipt.event_id.is_empty());
    assert!(matches!(
        f.writer
            .finish_memory_cell(&admission, execution_digest)
            .await,
        Err(MemoryCellSourceError::Replay)
    ));
    assert!(matches!(
        f.writer
            .admit_memory_cell(&f.access, &f.query, &f.claim)
            .await,
        Err(MemoryCellSourceError::Replay)
    ));
}

#[tokio::test]
async fn forged_self_consistent_receipt_is_refused_without_spending_the_nonce() {
    let f = fixture().await;
    let mut forged = f.claim.clone();
    forged.production.provenance_event_id = "not-in-owner-journal".to_string();
    forged.production.receipt_sha256 = forged.production.compute_receipt_sha256();
    forged
        .production
        .validate()
        .expect("self-consistent claim is insufficient");
    assert!(matches!(
        f.writer
            .admit_memory_cell(&f.access, &f.query, &forged)
            .await,
        Err(MemoryCellSourceError::Invalid(
            "production event not in owner journal"
        ))
    ));
    f.writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("rejected claim did not spend a read nonce");
}

#[tokio::test]
async fn changed_event_provenance_is_refused_without_spending_the_nonce() {
    let f = fixture().await;
    let mut forged = f.claim.clone();
    forged.event.provenance[0].source_revision += 1;
    assert!(matches!(
        f.writer
            .admit_memory_cell(&f.access, &f.query, &forged)
            .await,
        Err(MemoryCellSourceError::Invalid(
            "HNMF provenance differs from owner source"
        ))
    ));
    f.writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("valid original claim remains admissible");
}

#[tokio::test]
async fn source_revision_change_refuses_finalization_and_keeps_the_nonce_spent() {
    let f = fixture().await;
    let admission = f
        .writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("initial admission");
    let replacement_source = source(&f.query, "build-43", "new-value");
    let replacement = f
        .writer
        .cognitive_mutation_capability()
        .expect("live mutation capability")
        .correct_with_kg(
            &f.access,
            &f.claim.production.write.memory.id.memory_id,
            f.claim.production.write.memory.id.revision,
            &replacement_source,
            &revision(&replacement_source),
            &KgFactSetDraft::default(),
        )
        .await
        .expect("advance source revision");
    assert!(matches!(
        f.writer.revalidate_memory_cell(&admission).await,
        Err(MemoryCellSourceError::Invalid(
            "current source revision or typed identity"
        ))
    ));
    assert!(matches!(
        f.writer
            .finish_memory_cell(&admission, Digest32::of_bytes(b"host-result"))
            .await,
        Err(MemoryCellSourceError::Invalid(
            "current source revision or typed identity"
        ))
    ));
    let fresh_claim = super::memory_cell_test_support::claim(&f.query, replacement);
    assert!(matches!(
        f.writer
            .admit_memory_cell(&f.access, &f.query, &fresh_claim)
            .await,
        Err(MemoryCellSourceError::Replay)
    ));
}

#[tokio::test]
async fn authority_withdrawal_refuses_revalidation_and_completion() {
    let f = fixture().await;
    let admission = f
        .writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("initial admission");
    f.verifier.0.store(/* val */ true, Ordering::SeqCst);
    assert!(matches!(
        f.writer.revalidate_memory_cell(&admission).await,
        Err(MemoryCellSourceError::Authority(
            ProductionWriterError::AuthorityRejected(_)
        ))
    ));
    assert!(matches!(
        f.writer
            .finish_memory_cell(&admission, Digest32::of_bytes(b"host-result"))
            .await,
        Err(MemoryCellSourceError::Authority(
            ProductionWriterError::AuthorityRejected(_)
        ))
    ));
}

#[tokio::test]
async fn concurrent_admission_of_one_request_has_exactly_one_winner() {
    let f = fixture().await;
    let (first, second) = tokio::join!(
        f.writer.admit_memory_cell(&f.access, &f.query, &f.claim),
        f.writer.admit_memory_cell(&f.access, &f.query, &f.claim)
    );
    assert_eq!(usize::from(first.is_ok()) + usize::from(second.is_ok()), 1);
    let rejected = if first.is_err() { first } else { second };
    assert!(matches!(rejected, Err(MemoryCellSourceError::Replay)));
}

#[tokio::test]
async fn spent_read_nonce_survives_a_cold_process_and_lease_change() {
    const RECOVERY_ROOT: &str = "HEPTA_MEMORY_CELL_COLD_RECOVERY_ROOT";
    if let Some(root) = std::env::var_os(RECOVERY_ROOT) {
        let root = std::path::PathBuf::from(root);
        let encoded = std::fs::read(root.join("memory-cell-recovery.json"))
            .expect("parent recovery coordinates");
        let (query, event, serialized_production): (
            MemoryCellQueryV1,
            codex_hepta_cognitive_types::hnmf::MemoryEventV1,
            serde_json::Value,
        ) = serde_json::from_slice(&encoded).expect("exact recovery coordinates");
        let owner = AgentId::parse(
            serialized_production["owner_agent_id"]
                .as_str()
                .expect("fixture owner"),
        )
        .expect("typed owner");
        let fleet = HeptaFleetRoot::parse(root).expect("existing private fleet root");
        let store = CognitiveStore::open(&fleet.layout().agent(&owner))
            .await
            .expect("reopen durable owner");
        let authority = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(b"test-issued-grant"),
            /* authority_epoch */ 1,
            /* owner_epoch */ 1,
            now_unix_seconds().expect("clock") + 3600,
            ProductionAuthorityToken::from_verified_bytes(b"test-issued-token".to_vec())
                .expect("test verifier token"),
        )
        .expect("verified fixture authority");
        let writer = ProductionDurableWriter::open_with_live_verifier(
            store,
            authority,
            Arc::new(Verifier(std::sync::atomic::AtomicBool::new(
                /* v */ false,
            ))),
            "memory-cell-recovery-lease",
            /* generation */ 1,
        )
        .await
        .expect("new process and new lease");
        let access = CognitiveAccess::agent_private(owner);
        let production = super::memory_cell_test_support::restore_production_receipt(
            &writer,
            &access,
            &serialized_production,
        )
        .await;
        let claim = MemoryCellSourceClaimV1 { event, production };
        writer
            .authorize_memory_cell(&access, &query, &claim)
            .await
            .expect("durable source is still valid");
        assert!(matches!(
            writer.admit_memory_cell(&access, &query, &claim).await,
            Err(MemoryCellSourceError::Replay)
        ));
        println!(
            "MEMORY_CELL_COLD_RECOVERY_REPLAY_REFUSED pid={}",
            std::process::id()
        );
        return;
    }

    let Fixture {
        temp,
        writer,
        verifier: _,
        access,
        query,
        claim,
    } = fixture().await;
    let admission = writer
        .admit_memory_cell(&access, &query, &claim)
        .await
        .expect("spend before model entry");
    drop(admission);
    let recovery =
        serde_json::to_vec(&(query, claim.event, claim.production)).expect("recovery coordinates");
    std::fs::write(temp.path().join("memory-cell-recovery.json"), recovery)
        .expect("save public fixture coordinates");
    writer.store.pool.close().await;
    drop(writer);
    let output = std::process::Command::new(std::env::current_exe().expect("native test executable"))
        .args(["--exact", "production_writer::memory_cell_tests::spent_read_nonce_survives_a_cold_process_and_lease_change", "--nocapture"])
        .env(RECOVERY_ROOT, temp.path()).output().expect("start fresh recovery process");
    assert!(
        output.status.success(),
        "child stdout={} stderr={}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
    let stdout = String::from_utf8(output.stdout).expect("fixture output encoding");
    assert!(
        stdout.contains("MEMORY_CELL_COLD_RECOVERY_REPLAY_REFUSED pid="),
        "{stdout}"
    );
    println!("parent_pid={} {stdout}", std::process::id());
}

#[tokio::test]
async fn foreign_access_and_empty_execution_receipt_fail_closed() {
    let f = fixture().await;
    let foreign = CognitiveAccess::agent_private(
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cdf").expect("other owner"),
    );
    assert!(
        f.writer
            .admit_memory_cell(&foreign, &f.query, &f.claim)
            .await
            .is_err()
    );
    let admission = f
        .writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("correct owner");
    assert!(matches!(
        f.writer
            .finish_memory_cell(&admission, Digest32::ZERO)
            .await,
        Err(MemoryCellSourceError::Invalid("empty execution receipt"))
    ));
    f.writer
        .finish_memory_cell(&admission, Digest32::of_bytes(b"actual-host-result"))
        .await
        .expect("valid receipt remains usable");
}

#[test]
fn typed_key_and_deadline_boundaries_remain_bounded() {
    let mut query = MemoryCellQueryV1 {
        request_id: StableId::new("boundary:1").expect("request id"),
        key: MemoryCellKeyV1 {
            role: MemoryCellRoleV1::Semantic,
            entity: "e".repeat(/* n */ 256),
            relation: "r".repeat(/* n */ 128),
        },
        deadline_unix_ms: 301_000,
    };
    query
        .validate_at(/* now_unix_ms */ 1_000)
        .expect("exact five-minute bound");
    query.deadline_unix_ms += 1;
    assert!(query.validate_at(/* now_unix_ms */ 1_000).is_err());
    query.deadline_unix_ms = 1_000;
    assert!(query.validate_at(/* now_unix_ms */ 1_000).is_err());
    query.key.entity.push('e');
    assert!(query.key.validate().is_err());
    query.key.entity = "<|source-answer|>".to_string();
    assert!(query.key.validate().is_err());
    query.key.entity = " leading-space".to_string();
    assert!(query.key.validate().is_err());
    query.key.entity = "valid".to_string();
    query.key.relation.push('r');
    assert!(query.key.validate().is_err());
}

#[tokio::test]
async fn forged_production_grant_and_commit_are_refused_without_spending_nonce() {
    let f = fixture().await;
    let mut wrong_grant = f.claim.clone();
    wrong_grant.production.authority_grant_digest =
        Sha256Digest::for_bytes(b"unissued-source-grant");
    let mut wrong_commit = f.claim.clone();
    wrong_commit.production.provenance_commit_event_id = "uncommitted-source".to_string();

    for mut forged in [wrong_grant, wrong_commit] {
        forged.production.receipt_sha256 = forged.production.compute_receipt_sha256();
        forged
            .production
            .validate()
            .expect("self-consistent claims still need the owner journal");
        assert!(matches!(
            f.writer
                .admit_memory_cell(&f.access, &f.query, &forged)
                .await,
            Err(MemoryCellSourceError::Invalid(
                "production event not in owner journal"
            ))
        ));
    }
    f.writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("neither forged source spent the valid read nonce");
}

#[tokio::test]
async fn wrong_typed_key_or_role_does_not_consume_original_request() {
    let f = fixture().await;
    let mut wrong_key = f.query.clone();
    wrong_key.key.entity = "pipeline-99".to_string();
    let mut wrong_role = f.query.clone();
    wrong_role.key.role = MemoryCellRoleV1::Procedural;

    for wrong_query in [wrong_key, wrong_role] {
        assert!(matches!(
            f.writer
                .admit_memory_cell(&f.access, &wrong_query, &f.claim)
                .await,
            Err(MemoryCellSourceError::Invalid(
                "current source revision or typed identity"
            ))
        ));
    }
    f.writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("the original typed query remains admissible");
}

#[tokio::test]
async fn tombstone_refuses_pending_revalidation_and_completion() {
    let f = fixture().await;
    let admission = f
        .writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("admit the active source");
    let mut withdrawn_source = source(&f.query, "withdraw:42", "withdrawn");
    withdrawn_source.content = b"withdrawn".to_vec();
    let forgotten = ForgetMemoryDraft {
        scope: withdrawn_source.scope.clone(),
        reason: "withdrawn".to_string(),
        valid_from_unix_seconds: withdrawn_source.observed_at_unix_seconds,
        citations: vec![],
    };
    f.writer
        .cognitive_mutation_capability()
        .expect("authority remains live")
        .forget_with_kg(
            &f.access,
            &f.claim.production.write.memory.id.memory_id,
            f.claim.production.write.memory.id.revision,
            &withdrawn_source,
            &forgotten,
        )
        .await
        .expect("commit a tombstone through the owner");
    assert!(!f.verifier.0.load(Ordering::SeqCst));
    assert!(matches!(
        f.writer.revalidate_memory_cell(&admission).await,
        Err(MemoryCellSourceError::Invalid(
            "current source revision or typed identity"
        ))
    ));
    assert!(matches!(
        f.writer
            .finish_memory_cell(&admission, Digest32::of_bytes(b"host-result"))
            .await,
        Err(MemoryCellSourceError::Invalid(
            "current source revision or typed identity"
        ))
    ));
}

#[tokio::test]
async fn corrected_source_is_admitted_under_a_fresh_request_id() {
    let f = fixture().await;
    let old_admission = f
        .writer
        .admit_memory_cell(&f.access, &f.query, &f.claim)
        .await
        .expect("admit the original source");
    let replacement_source = source(&f.query, "build-43", "new-value");
    let replacement = f
        .writer
        .cognitive_mutation_capability()
        .expect("live mutation capability")
        .correct_with_kg(
            &f.access,
            &f.claim.production.write.memory.id.memory_id,
            f.claim.production.write.memory.id.revision,
            &replacement_source,
            &revision(&replacement_source),
            &KgFactSetDraft::default(),
        )
        .await
        .expect("advance the source revision");
    let mut fresh_query = f.query.clone();
    fresh_query.request_id = StableId::new("read:2").expect("new read request");
    assert!(matches!(
        f.writer
            .admit_memory_cell(&f.access, &fresh_query, &f.claim)
            .await,
        Err(MemoryCellSourceError::Invalid(
            "current source revision or typed identity"
        ))
    ));
    let fresh_claim = super::memory_cell_test_support::claim(&fresh_query, replacement);
    let fresh_admission = f
        .writer
        .admit_memory_cell(&f.access, &fresh_query, &fresh_claim)
        .await
        .expect("the current source remains admissible with an unspent request");
    assert_ne!(
        fresh_admission.binding().memory,
        old_admission.binding().memory
    );
    assert_ne!(
        fresh_admission.binding().source_content_sha256,
        old_admission.binding().source_content_sha256
    );
    let execution_digest = Digest32::of_bytes(b"fresh-owner-execution");
    let receipt = f
        .writer
        .finish_memory_cell(&fresh_admission, execution_digest)
        .await
        .expect("complete the current source exactly once");
    assert_eq!(receipt.binding, *fresh_admission.binding());
    assert_eq!(receipt.execution_digest, execution_digest);
}
