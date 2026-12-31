use std::path::Path;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::super::ProductionAuthorityLease;
use super::super::ProductionAuthorityToken;
use super::super::ProductionAuthorityVerifier;
use super::super::ProductionDurableWriter;
use super::super::ProductionWriterError;
use super::super::now_unix_seconds;
use crate::CognitiveStore;
use crate::LocalLeaseHeadDisposition;

struct FixtureVerifier;

impl ProductionAuthorityVerifier for FixtureVerifier {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        authority
            .validate_for_agent(expected_agent)
            .map_err(|error| error.to_string())?;
        if authority.grant_digest != Sha256Digest::for_bytes(b"database-owner-fixture") {
            return Err("different fixture grant".to_string());
        }
        Ok(())
    }
}

async fn store_at(root: &Path, owner_number: u8) -> CognitiveStore {
    let fleet_root = root.join("fleet");
    std::fs::create_dir_all(&fleet_root).expect("fleet directory");
    let fleet = HeptaFleetRoot::parse(fleet_root.canonicalize().expect("canonical fleet"))
        .expect("fleet root");
    let owner = AgentId::parse(format!(
        "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c{owner_number:02x}"
    ))
    .expect("owner identity");
    CognitiveStore::open(&fleet.layout().agent(&owner))
        .await
        .expect("real Cognitive store")
}

fn authority(store: &CognitiveStore) -> ProductionAuthorityLease {
    ProductionAuthorityLease::from_verified_parts(
        store.owner_agent_id().clone(),
        Sha256Digest::for_bytes(b"database-owner-fixture"),
        /*authority_epoch*/ 9,
        /*owner_epoch*/ 4,
        now_unix_seconds().expect("clock") + 3_600,
        ProductionAuthorityToken::from_verified_bytes(b"database-owner-fixture-token".to_vec())
            .expect("fixture token"),
    )
    .expect("fixture authority")
}

async fn open(
    store: &CognitiveStore,
    grant: &ProductionAuthorityLease,
    lease_id: &str,
) -> Result<ProductionDurableWriter, ProductionWriterError> {
    ProductionDurableWriter::open_with_live_verifier(
        store.clone(),
        grant.clone(),
        Arc::new(FixtureVerifier),
        lease_id,
        /*generation*/ 1,
    )
    .await
}

#[tokio::test]
async fn different_lease_ids_share_one_owner_until_last_capability_drops() {
    let root = TempDir::new().expect("private fixture");
    let store = store_at(root.path(), /*owner_number*/ 201).await;
    let grant = authority(&store);
    let first = Arc::new(
        open(&store, &grant, "owner:first")
            .await
            .expect("first owner"),
    );
    let retained = first
        .cognitive_mutation_capability()
        .expect("live production mutation capability");
    let before = store.recovery_anchor().await.expect("before second owner");

    assert!(matches!(
        open(&store, &grant, "owner:second").await,
        Err(ProductionWriterError::WriterBusy)
    ));
    let absent = store
        .inspect_local_lease_head("owner:second")
        .await
        .expect("second lease inspection");
    assert_eq!(absent.disposition, LocalLeaseHeadDisposition::Missing);
    assert_eq!(
        store.recovery_anchor().await.expect("unchanged exact cut"),
        before
    );
    first
        .verify_current_authority()
        .await
        .expect("first remains live");
    drop(first);
    assert!(matches!(
        open(&store, &grant, "owner:second").await,
        Err(ProductionWriterError::WriterBusy)
    ));
    drop(retained);

    let successor = open(&store, &grant, "owner:second")
        .await
        .expect("database ownership released with last capability");
    let queued = successor
        .admit("database-owner:next", "memory.write", "next")
        .await
        .expect("successor can write");
    assert!(!queued.replayed);
    successor
        .verify_current_authority()
        .await
        .expect("successor authority");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn concurrent_different_leases_choose_one_database_owner() {
    let root = TempDir::new().expect("private fixture");
    let store = store_at(root.path(), /*owner_number*/ 202).await;
    let grant = authority(&store);
    let (left, right) = tokio::join!(
        open(&store, &grant, "concurrent:left"),
        open(&store, &grant, "concurrent:right")
    );
    let (winner, losing_id) = match (left, right) {
        (Ok(writer), Err(ProductionWriterError::WriterBusy)) => (writer, "concurrent:right"),
        (Err(ProductionWriterError::WriterBusy), Ok(writer)) => (writer, "concurrent:left"),
        (left, right) => panic!("expected one owner and one refusal: {left:?}, {right:?}"),
    };
    assert_eq!(
        store
            .inspect_local_lease_head(losing_id)
            .await
            .expect("loser inspection")
            .disposition,
        LocalLeaseHeadDisposition::Missing
    );
    winner
        .admit("database-owner:concurrent", "memory.write", "winner")
        .await
        .expect("sole winner writes");
}

#[tokio::test]
async fn independent_databases_keep_independent_owners() {
    let root = TempDir::new().expect("private fixture");
    let left = store_at(root.path(), /*owner_number*/ 203).await;
    let right = store_at(root.path(), /*owner_number*/ 204).await;
    let left_grant = authority(&left);
    let right_grant = authority(&right);
    let first = open(&left, &left_grant, "owner:same-lease-name")
        .await
        .expect("left owner");
    let second = open(&right, &right_grant, "owner:same-lease-name")
        .await
        .expect("right owner");
    first
        .admit("database-owner:left", "memory.write", "left")
        .await
        .expect("left database mutation");
    second
        .admit("database-owner:right", "memory.write", "right")
        .await
        .expect("right database mutation");
    first
        .verify_current_authority()
        .await
        .expect("left remains live");
    second
        .verify_current_authority()
        .await
        .expect("right remains live");
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn database_owner_is_enforced_across_processes() {
    const CHILD_ROOT: &str = "HEPTA_WRITER_LOCK_CHILD_ROOT";
    if let Some(root) = std::env::var_os(CHILD_ROOT) {
        let store = store_at(Path::new(&root), /*owner_number*/ 205).await;
        let grant = authority(&store);
        assert!(matches!(
            open(&store, &grant, "process:child").await,
            Err(ProductionWriterError::WriterBusy)
        ));
        return;
    }

    let root = TempDir::new().expect("private fixture");
    let store = store_at(root.path(), /*owner_number*/ 205).await;
    let grant = authority(&store);
    let owner = open(&store, &grant, "process:parent")
        .await
        .expect("parent owner");
    let before = store.recovery_anchor().await.expect("before child open");
    let module = module_path!().split_once("::").expect("test module").1;
    let test_name = format!("{module}::database_owner_is_enforced_across_processes");
    let child =
        std::process::Command::new(std::env::current_exe().expect("current test executable"))
            .arg("--exact")
            .arg(test_name)
            .arg("--nocapture")
            .env(CHILD_ROOT, root.path())
            .output()
            .expect("independent process");
    assert!(
        child.status.success(),
        "child failed: {}\n{}",
        String::from_utf8_lossy(&child.stdout),
        String::from_utf8_lossy(&child.stderr)
    );
    assert!(
        String::from_utf8_lossy(&child.stdout).contains("1 passed"),
        "child must execute exactly the selected real test"
    );
    assert_eq!(
        store.recovery_anchor().await.expect("cut after child"),
        before
    );
    owner
        .admit(
            "database-owner:after-child",
            "memory.write",
            "parent still owns",
        )
        .await
        .expect("refused child did not disturb parent");
}
