use std::fs;
use std::io::Write;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionRecord;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::ProductionCognitiveMutationQueryV1;
use codex_hepta_memory::SourceCitationRecord;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

use super::socket_test_support::capture;
use super::test_support::INPUT;
use super::test_support::OUTPUT;
use super::test_support::OwnerFixture;
use super::test_support::now_seconds;
use super::test_support::trace;

#[tokio::test]
async fn c01_actual_capture_to_provisional_source() {
    let fixture = OwnerFixture::new().await;
    let observation = capture(INPUT, OUTPUT).await;
    let ingress = fixture.ingress();
    let before_time = now_seconds();
    let prepared = ingress
        .prepare(&observation)
        .await
        .expect("original prepared ingress");
    let query = prepared.query().clone();
    let content = prepared.source_content().to_vec();
    let after_time = now_seconds();
    assert!((before_time..=after_time).contains(&query.source_observed_at_unix_seconds));
    let payload: Value = serde_json::from_slice(&content).expect("full source envelope");
    let scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: fixture
            .access
            .workspace_sha256()
            .expect("fixture scope")
            .clone(),
    };
    assert_eq!(
        payload,
        json!({
            "schema":"hepta.agentd.observed-text-source.v1",
            "ownerAgentId":fixture.access.agent_id(),
            "scope":scope,
            "observationState":"unverified_observed_text",
            "observedAtUnixSeconds":query.source_observed_at_unix_seconds,
            "observation":observation,
        })
    );
    let receipt = prepared.commit().await.expect("real provisional mutation");
    receipt.validate().expect("original atomic receipt");
    let expected_memory = MemoryRevisionRecord {
        id: receipt.write.memory.id.clone(),
        scope: scope.clone(),
        content: String::from_utf8(content.clone()).expect("encoded UTF8"),
        content_sha256: Sha256Digest::for_bytes(&content),
        verification: MemoryVerification::Provisional,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: query.source_observed_at_unix_seconds,
        valid_to_unix_seconds: None,
        supersedes_revision: None,
        citations: vec![receipt.write.source.clone()],
    };
    assert_eq!(receipt.write.memory, expected_memory);
    assert_eq!(receipt.write.memory.id.memory_id.as_str(), query.memory_id);
    assert_eq!(receipt.write.source.source_id.as_str(), query.source_id);
    let source = fixture
        .store()
        .read_citation(&fixture.access, &receipt.write.source)
        .await
        .expect("actual cited source");
    assert_eq!(
        source,
        SourceCitationRecord {
            id: receipt.write.source.clone(),
            scope,
            kind: LedgerSourceKind::TurnSummary,
            content: content.clone(),
            content_sha256: Sha256Digest::for_bytes(&content),
            observed_at_unix_seconds: query.source_observed_at_unix_seconds,
        }
    );
    let projection = &receipt.write.projection;
    assert_eq!(
        (
            projection.entity_count,
            projection.relation_count,
            projection.node_count,
            projection.edge_count
        ),
        (0, 0, 0, 0)
    );
    let acknowledgement = ingress
        .read_commit(&query)
        .await
        .expect("historical read")
        .expect("committed");
    assert_eq!(acknowledgement.query, query);
    assert_eq!(acknowledgement.write_digest, receipt.write_digest);
    trace(
        "C01",
        json!({"original_query":query,"receipt":receipt,"source":source,
        "full_content_bytes":content.len(),"host_time_before":before_time,"host_time_after":after_time}),
    );
    drop(ingress);
    fixture.close().await;
}

#[tokio::test]
async fn c02_lost_reply_readback_preserves_original() {
    let fixture = OwnerFixture::new().await;
    let observation = capture(INPUT, OUTPUT).await;
    let ingress = fixture.ingress();
    let prepared = ingress.prepare(&observation).await.expect("prepared");
    let query = prepared.query().clone();
    let content = prepared.source_content().to_vec();
    // This discards an ACK after a known successful return; it is not a crash race.
    drop(
        prepared
            .commit()
            .await
            .expect("successful commit before deliberate ACK discard"),
    );
    let cut = fixture.cut().await;
    tokio::time::timeout(Duration::from_secs(3), async {
        while now_seconds() <= query.source_observed_at_unix_seconds {
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
    })
    .await
    .expect("real clock advances beyond original source second");
    let first = ingress
        .read_commit(&query)
        .await
        .expect("first readback")
        .expect("original commit");
    let second = ingress
        .read_commit(&query)
        .await
        .expect("second readback")
        .expect("original commit");
    assert_eq!(first, second);
    assert_eq!(first.query, query);
    assert_eq!(fixture.cut().await, cut);
    let source = fixture
        .store()
        .read_citation(&fixture.access, &first.source)
        .await
        .expect("original source");
    assert_eq!(source.content, content);
    assert_eq!(
        source.observed_at_unix_seconds,
        query.source_observed_at_unix_seconds
    );
    trace(
        "C02",
        json!({"ack_discarded_after_confirmed_commit":true,"uncertain_crash_exercised":false,
        "original_query":query,"readback":first,"source":source,"unchanged_cut":cut,"read_count":2}),
    );
    drop(ingress);
    fixture.close().await;
}

#[tokio::test]
async fn c03_cold_recovery_original_query() {
    use std::sync::Arc;
    use std::sync::atomic::Ordering;

    use codex_hepta_contracts::AgentId;
    use codex_hepta_memory::ProductionAuthorityLease;
    use codex_hepta_memory::ProductionAuthorityToken;
    use codex_hepta_memory::ProductionAuthorityVerifier;

    let mut fixture = OwnerFixture::new().await;
    let observation = capture(INPUT, OUTPUT).await;
    let ingress = fixture.ingress();
    let prepared = ingress.prepare(&observation).await.expect("prepared");
    let query = prepared.query().clone();
    let source_content = prepared.source_content().to_vec();
    let checkpoint = serde_json::to_vec(&json!({
        "query":query,"source_utf8":String::from_utf8(source_content.clone()).expect("UTF8")
    }))
    .expect("original historical checkpoint");
    let checkpoint_path = fixture.temp.path().join("original-read-coordinates.json");
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&checkpoint_path)
        .expect("create original checkpoint");
    file.write_all(&checkpoint)
        .expect("retain all original bytes");
    file.sync_all().expect("sync original checkpoint");
    drop(file);
    let receipt = prepared.commit().await.expect("original commit");
    let before_release = fixture.cut().await;
    let release_started = Instant::now();
    fixture
        .host()
        .writer()
        .release()
        .await
        .expect("actual writer release");
    let release_wall_ns = release_started.elapsed().as_nanos();
    let released_cut = fixture.cut().await;
    assert_ne!(before_release, released_cut);
    let predecessor_path = fixture.store().path().to_path_buf();
    drop(ingress);
    drop(observation);
    let close_started = Instant::now();
    fixture.close_host().await;
    let close_wall_ns = close_started.elapsed().as_nanos();
    let retained_predecessor = fs::read(&predecessor_path).expect("retained source after close");
    let stale_cut = fixture.initial_cut.clone();
    let stale_started = Instant::now();
    let stale_error = fixture
        .open_recovered(&stale_cut, /*generation*/ 2)
        .await
        .expect_err("old cut must fail actual recovery");
    let stale_recovery_wall_ns = stale_started.elapsed().as_nanos();
    assert!(
        stale_error
            .to_string()
            .contains("recovery candidate differs from independently retained current cut")
    );
    assert_eq!(
        fs::read(&predecessor_path).expect("source after stale recovery"),
        retained_predecessor
    );
    let reused_token_started = Instant::now();
    let reused_token_error = fixture
        .open_recovered(&released_cut, /*generation*/ 2)
        .await
        .expect_err("a released generation must not reuse its old fencing token");
    let reused_token_recovery_wall_ns = reused_token_started.elapsed().as_nanos();
    assert!(
        reused_token_error
            .to_string()
            .contains("fencing token was already used by this lease")
    );
    assert!(fixture.host.is_none());
    assert_eq!(
        fs::read(&predecessor_path).expect("source after rejected reused token"),
        retained_predecessor
    );

    // C03 alone supplies a new external test grant for the released successor.
    // This is not production enrollment, a renewed expiry, or source reingestion.
    let predecessor_authority = fixture.authority.clone();
    let successor_authority = ProductionAuthorityLease::from_verified_parts(
        predecessor_authority.agent_id.clone(),
        Sha256Digest::for_bytes(b"observed-source-test-successor-grant"),
        predecessor_authority.authority_epoch,
        predecessor_authority
            .owner_epoch
            .checked_add(1)
            .expect("successor owner epoch"),
        predecessor_authority.lease_expires_at_unix_seconds,
        ProductionAuthorityToken::from_verified_bytes(
            b"observed-source-test-successor-fence".to_vec(),
        )
        .expect("new external test token"),
    )
    .expect("distinct successor test authority");
    assert_eq!(successor_authority.owner_epoch, 18);
    assert_eq!(
        successor_authority.lease_expires_at_unix_seconds,
        predecessor_authority.lease_expires_at_unix_seconds
    );
    assert_ne!(
        successor_authority
            .fencing_token_digest()
            .expect("successor fence"),
        predecessor_authority
            .fencing_token_digest()
            .expect("predecessor fence")
    );
    let expected_authority = successor_authority.clone();
    let live = Arc::clone(&fixture.authority_live);
    let calls = Arc::clone(&fixture.verifier_calls);
    let successor_verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(
        move |observed: &ProductionAuthorityLease, expected_owner: &AgentId| {
            calls.fetch_add(1, Ordering::SeqCst);
            if !live.load(Ordering::SeqCst) {
                return Err("test source authority revoked".to_string());
            }
            if observed != &expected_authority || &observed.agent_id != expected_owner {
                return Err("test successor authority association differs".to_string());
            }
            Ok(())
        },
    );
    assert!(
        successor_verifier
            .verify(&predecessor_authority, &predecessor_authority.agent_id)
            .is_err()
    );
    fixture.authority = successor_authority.clone();
    fixture.verifier = successor_verifier;

    let recovery_started = Instant::now();
    fixture
        .open_recovered(&released_cut, /*generation*/ 2)
        .await
        .expect("legal recovered successor");
    let recovery_wall_ns = recovery_started.elapsed().as_nanos();
    assert_eq!(fixture.host().writer().generation(), 2);
    assert_eq!(fixture.host().writer().lease_id(), query.lease_id);
    let successor_path = fixture.store().path().to_path_buf();
    assert_ne!(predecessor_path, successor_path);
    assert_eq!(
        fs::read(&predecessor_path).expect("unchanged predecessor"),
        retained_predecessor
    );
    let original_bytes = fs::read(&checkpoint_path).expect("cold original checkpoint");
    assert_eq!(original_bytes, checkpoint);
    let original: Value = serde_json::from_slice(&original_bytes).expect("historical JSON only");
    let original_query: ProductionCognitiveMutationQueryV1 =
        serde_json::from_value(original["query"].clone())
            .expect("original untrusted read coordinates");
    assert_eq!(original_query, query);
    assert_eq!(
        original["source_utf8"]
            .as_str()
            .expect("source UTF8")
            .as_bytes(),
        source_content
    );
    let successor = fixture.ingress();
    let before_read = fixture.cut().await;
    let read_started = Instant::now();
    let acknowledgement = successor
        .read_commit(&original_query)
        .await
        .expect("cold historical read")
        .expect("original predecessor commit");
    let read_wall_ns = read_started.elapsed().as_nanos();
    assert_eq!(acknowledgement.query, query);
    assert_eq!(acknowledgement.write_digest, receipt.write_digest);
    assert_eq!(fixture.cut().await, before_read);
    let source = fixture
        .store()
        .read_citation(&fixture.access, &acknowledgement.source)
        .await
        .expect("original source through recovered read side");
    assert_eq!(source.content, source_content);
    assert_eq!(
        source.observed_at_unix_seconds,
        query.source_observed_at_unix_seconds
    );
    trace(
        "C03",
        json!({"original_checkpoint":original,"before_release":before_release,
        "released_cut":released_cut,"successor_cut_before_read":before_read,"readback":acknowledgement,
        "predecessor_path":predecessor_path,"successor_path":successor_path,"stale_error":stale_error.to_string(),
        "release_wall_ns":release_wall_ns,"close_wall_ns":close_wall_ns,
        "stale_recovery_wall_ns":stale_recovery_wall_ns,"recovery_wall_ns":recovery_wall_ns,
        "reused_token_error":reused_token_error.to_string(),
        "reused_token_recovery_wall_ns":reused_token_recovery_wall_ns,
        "predecessor_authority":predecessor_authority,"successor_authority":successor_authority,
        "authority_expiry_refreshed":false,
        "read_wall_ns":read_wall_ns,"physical_activation_included":true}),
    );
    drop(successor);
    fixture.close().await;
}

#[tokio::test]
async fn c04_absent_original_query_is_read_only() {
    let fixture = OwnerFixture::new().await;
    let observation = capture(INPUT, OUTPUT).await;
    let ingress = fixture.ingress();
    let cut = fixture.cut().await;
    let prepared = ingress
        .prepare(&observation)
        .await
        .expect("prepare without dispatch");
    let query = prepared.query().clone();
    let content = prepared.source_content().to_vec();
    drop(prepared);
    assert_eq!(
        ingress
            .read_commit(&query)
            .await
            .expect("first absent read"),
        None
    );
    assert_eq!(
        ingress
            .read_commit(&query)
            .await
            .expect("second absent read"),
        None
    );
    assert_eq!(fixture.cut().await, cut);
    fixture.assert_no_memory(&query.memory_id).await;
    trace(
        "C04",
        json!({"original_query":query,"content_sha256":Sha256Digest::for_bytes(&content),
        "absence_reads":2,"commit_attempts":0,"unchanged_cut":cut,"absence_authorizes_retry":false}),
    );
    drop(ingress);
    fixture.close().await;
}

#[tokio::test]
async fn c05_concurrent_same_origin_at_most_one_write() {
    let fixture = OwnerFixture::new().await;
    let observation = capture(INPUT, OUTPUT).await;
    let ingress = fixture.ingress();
    let left = ingress.prepare(&observation).await.expect("left prepare");
    let right = ingress.prepare(&observation).await.expect("right prepare");
    let left_query = left.query().clone();
    let right_query = right.query().clone();
    assert_eq!(left_query.memory_id, right_query.memory_id);
    assert_eq!(left_query.source_id, right_query.source_id);
    let (left_result, right_result) = tokio::join!(left.commit(), right.commit());
    let (receipt, winner_query, loser_query, error) = match (left_result, right_result) {
        (Ok(receipt), Err(error)) => (receipt, left_query, right_query, error),
        (Err(error), Ok(receipt)) => (receipt, right_query, left_query, error),
        other => panic!("expected exactly one original commit: {other:?}"),
    };
    assert_eq!(receipt.write.memory.id.revision, 1);
    let cut = fixture.cut().await;
    let original = ingress
        .read_commit(&winner_query)
        .await
        .expect("winner read")
        .expect("winner record");
    let loser_read = ingress
        .read_commit(&loser_query)
        .await
        .expect("loser read cut");
    if winner_query == loser_query {
        assert_eq!(loser_read, Some(original.clone()));
    } else {
        assert_eq!(loser_read, None);
    }
    assert_eq!(fixture.cut().await, cut);
    assert_eq!(
        fixture
            .store()
            .latest_memory(&fixture.access, &receipt.write.memory.id.memory_id)
            .await
            .expect("single actual head"),
        receipt.write.memory
    );
    trace(
        "C05",
        json!({"winner_query":winner_query,"loser_query":loser_query,"winner":original,
        "loser_error":error.to_string(),"same_query":winner_query == loser_query,
        "commit_successes":1,"commit_refusals":1,"head_revision":receipt.write.memory.id.revision}),
    );
    drop(ingress);
    fixture.close().await;
}

#[tokio::test]
async fn c06_same_origin_changed_observation_conflicts() {
    let fixture = OwnerFixture::new().await;
    let first = capture(INPUT, OUTPUT).await;
    let changed = capture(
        INPUT,
        "Different unverified output for the same logical turn.",
    )
    .await;
    assert_eq!(first.origin_id(), changed.origin_id());
    assert_ne!(first.content_digest(), changed.content_digest());
    let ingress = fixture.ingress();
    let prepared = ingress.prepare(&first).await.expect("first prepared");
    let query = prepared.query().clone();
    let receipt = prepared.commit().await.expect("first original");
    let cut = fixture.cut().await;
    let second = ingress
        .prepare(&changed)
        .await
        .expect("changed observation prepared");
    let changed_query = second.query().clone();
    assert_eq!(query.memory_id, changed_query.memory_id);
    assert_eq!(query.source_id, changed_query.source_id);
    assert_ne!(
        query.source_content_sha256,
        changed_query.source_content_sha256
    );
    let refusal = second
        .commit()
        .await
        .expect_err("same-origin changed content must conflict");
    assert_eq!(fixture.cut().await, cut);
    assert_eq!(
        fixture
            .store()
            .latest_memory(&fixture.access, &receipt.write.memory.id.memory_id)
            .await
            .expect("original head"),
        receipt.write.memory
    );
    assert!(
        ingress
            .read_commit(&query)
            .await
            .expect("original read")
            .is_some()
    );
    assert_eq!(
        ingress
            .read_commit(&changed_query)
            .await
            .expect("changed absent cut"),
        None
    );
    trace(
        "C06",
        json!({"first_origin":first.origin_id().to_string(),"changed_origin":changed.origin_id().to_string(),
        "original_query":query,"changed_query":changed_query,"refusal":refusal.to_string(),"unchanged_cut":cut}),
    );
    drop(ingress);
    fixture.close().await;
}
