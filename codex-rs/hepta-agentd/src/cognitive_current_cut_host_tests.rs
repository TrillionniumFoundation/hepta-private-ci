//! Authored local qualification using the real registry, protected host clock,
//! durable external file frontiers and SQLite recovery. No teacher/user data.

use super::*;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_contracts::authority_lease::AuthorityLease;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::path::Path;
use std::time::Duration;

type TestResult<T = ()> = std::result::Result<T, Box<dyn std::error::Error>>;
const REGISTRY_OWNER: &str = "current-cut-test-admin";
const CUT_OWNER: &str = "current-cut-test-memory";
const CLOCK_OWNER: &str = "current-cut-test-clock";
const LEASE: &str = "actual-memory-owner-lease";

fn private_dir(path: &Path) -> TestResult<()> {
    std::fs::create_dir_all(path)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))?;
    Ok(())
}

struct Context {
    _temp: tempfile::TempDir,
    root: PathBuf,
    layout: HeptaAgentLayout,
    scope: HostMemoryRecoveryScopeV1,
    clock: Arc<HostAnchoredAuthorityClockV1>,
    admin: AuthorityLeaseRegistry,
    cut: Arc<FileAuthorityFrontierStoreV1<MemoryCurrentCutFrontierV1>>,
}

impl Context {
    fn new() -> TestResult<Self> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        private_dir(&root)?;
        let fleet = root.join("data-domain/fleet");
        private_dir(&fleet)?;
        let agent = AgentId::parse("00000000-0000-4000-8000-000000000123")?;
        let layout = HeptaFleetRoot::parse(fleet)?.layout().agent(&agent);
        private_dir(layout.agent_root())?;
        // These directories are deliberately outside the restored data domain.
        let control = root.join("independent-control-domain");
        for name in ["clock-floor", "registry-floor", "memory-cut"] {
            private_dir(&control.join(name))?;
        }
        let clock_frontier = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("clock-floor"))?,
            CLOCK_OWNER.into(),
            /*initial*/ 0_u64,
        )?);
        let clock = Arc::new(HostAnchoredAuthorityClockV1::from_host(
            CLOCK_OWNER.into(),
            HostAuthorityClockPolicyV1 {
                maximum_anchor_age: Duration::from_secs(600),
                maximum_wall_clock_skew: Duration::from_secs(5),
            },
            clock_frontier,
        )?);
        let registry_frontier = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("registry-floor"))?,
            REGISTRY_OWNER.into(),
            AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 1)?,
        )?);
        let admin = AuthorityLeaseRegistry::open_state_dir_with_trust(
            &control.join("actual-registry"),
            REGISTRY_OWNER.into(),
            clock.clone(),
            registry_frontier,
        )?;
        let scope = HostMemoryRecoveryScopeV1 {
            principal_id: "explicit-test-operator".into(),
            registry_owner_id: REGISTRY_OWNER.into(),
            owner_epoch: 1,
            cut_owner_id: CUT_OWNER.into(),
            independent_custody_digest: Sha256Digest::for_bytes(
                control.as_os_str().as_encoded_bytes(),
            ),
            consumer_workspace_sha256: Sha256Digest::for_bytes(b"one-test-workspace"),
            replay_parameter_scope: "hepta.cell-source-rows.target.v1:authored-test-target".into(),
        };
        let cut = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("memory-cut"))?,
            CUT_OWNER.into(),
            MemoryCurrentCutFrontierV1::uninitialized(&layout, &scope)?,
        )?);
        Ok(Self {
            _temp: temp,
            root,
            layout,
            scope,
            clock,
            admin,
            cut,
        })
    }

    fn issue(&self, revision: u64) -> TestResult<Arc<RegistryMemoryAuthorityV1>> {
        let now = self.clock.now_unix_ms()?;
        self.admin.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: LEASE.into(),
                authority_epoch: 1,
                revision,
                binding: host_memory_recovery_binding_v1(&self.layout, &self.scope)?,
                issued_at_unix_ms: now,
                expires_at_unix_ms: now + 120_000,
            },
            revision - 1,
        )?;
        Ok(Arc::new(RegistryMemoryAuthorityV1::from_registry(
            &self.layout,
            self.scope.clone(),
            self.admin.verifier(),
            self.clock.clone(),
            LEASE,
            revision,
        )?))
    }

    async fn initialize(&self) -> TestResult<HostCurrentCutMemoryV1> {
        Ok(HostCurrentCutMemoryV1::initialize_absent(
            &self.layout,
            self.issue(/*revision*/ 1)?,
            self.cut.clone(),
        )
        .await?)
    }

    fn access(&self) -> CognitiveAccess {
        CognitiveAccess::agent_private(self.layout.agent_id().clone())
    }

    fn source(&self, key: &str) -> TestResult<SourceDraft> {
        Ok(SourceDraft {
            scope: CognitiveScope::AgentPrivate,
            kind: LedgerSourceKind::AssistantConclusion,
            event_key: key.into(),
            content: format!("authored qualification source: {key}").into_bytes(),
            observed_at_unix_seconds: (self.clock.now_unix_ms()? / 1000) as i64,
        })
    }
}

fn copy_tree(source: &Path, destination: &Path) -> TestResult<()> {
    private_dir(destination)?;
    for entry in std::fs::read_dir(source)? {
        let entry = entry?;
        if !entry.file_type()?.is_file() {
            return Err("unexpected cognitive snapshot entry".into());
        }
        std::fs::copy(entry.path(), destination.join(entry.file_name()))?;
    }
    Ok(())
}

#[tokio::test]
async fn current_cut_actual_mutation_then_cold_recovery_uses_retained_anchor() -> TestResult {
    let c = Context::new()?;
    let owner = c.initialize().await?;
    let empty = owner.current_anchor().await?;
    owner
        .append_source(&c.access(), &c.source("first")?)
        .await?;
    let acknowledged = owner.current_anchor().await?;
    assert_ne!(empty, acknowledged);
    assert_eq!(c.cut.load(CUT_OWNER)?.phase_name(), "current");
    assert_eq!(c.cut.load(CUT_OWNER)?.sequence(), 4);
    owner.close().await;
    let resumed =
        HostCurrentCutMemoryV1::open_current(&c.layout, c.issue(/*revision*/ 2)?, c.cut.clone())
            .await?;
    assert_eq!(resumed.current_anchor().await?, acknowledged);
    resumed.close().await;
    Ok(())
}

#[tokio::test]
async fn current_cut_rejects_actual_older_sqlite_image_without_rolling_external_cut() -> TestResult
{
    let c = Context::new()?;
    let owner = c.initialize().await?;
    owner.append_source(&c.access(), &c.source("old")?).await?;
    let old = owner.current_anchor().await?;
    owner.close().await;
    let backup = c.root.join("old-cognitive-image");
    copy_tree(c.layout.cognitive_root(), &backup)?;
    let owner =
        HostCurrentCutMemoryV1::open_current(&c.layout, c.issue(/*revision*/ 2)?, c.cut.clone())
            .await?;
    owner.append_source(&c.access(), &c.source("new")?).await?;
    let current = owner.current_anchor().await?;
    assert_ne!(old, current);
    owner.close().await;
    std::fs::remove_dir_all(c.layout.cognitive_root())?;
    copy_tree(&backup, c.layout.cognitive_root())?;
    let result =
        HostCurrentCutMemoryV1::open_current(&c.layout, c.issue(/*revision*/ 3)?, c.cut.clone())
            .await;
    assert!(matches!(
        result,
        Err(E::Recovery(CognitiveRecoveryError::AccessDenied(_)))
    ));
    assert_eq!(c.cut.load(CUT_OWNER)?.anchor()?, &current);
    Ok(())
}

#[tokio::test]
async fn current_cut_pending_rejects_both_precommit_and_postcommit_crash_states() -> TestResult {
    for commit in [false, true] {
        let c = Context::new()?;
        let owner = c.initialize().await?;
        let guard = owner
            .begin_mutation(hash(&("injected-crash-boundary", commit))?)
            .await?;
        if commit {
            // Simulate a crash after the real SQLite commit but before C1 CAS.
            owner
                .store
                .append_source(&c.access(), &c.source("committed-before-crash")?)
                .await?;
        }
        drop(guard);
        assert!(matches!(owner.current_anchor().await, Err(E::Fenced(_))));
        owner.close().await;
        assert_eq!(c.cut.load(CUT_OWNER)?.phase_name(), "pending");
        assert!(matches!(
            HostCurrentCutMemoryV1::open_current(&c.layout, c.issue(2)?, c.cut.clone(),).await,
            Err(E::Fenced(_))
        ));
        assert_eq!(c.cut.load(CUT_OWNER)?.phase_name(), "pending");
    }
    Ok(())
}

#[tokio::test]
async fn current_cut_existing_directory_is_never_bootstrapped_or_silently_retried() -> TestResult {
    let c = Context::new()?;
    private_dir(c.layout.cognitive_root())?;
    std::fs::write(c.layout.cognitive_root().join("original-marker"), b"retain")?;
    let authority = c.issue(/*revision*/ 1)?;
    assert!(matches!(
        HostCurrentCutMemoryV1::initialize_absent(&c.layout, authority.clone(), c.cut.clone(),)
            .await,
        Err(E::Io(_))
    ));
    assert_eq!(c.cut.load(CUT_OWNER)?.phase_name(), "provisioning");
    assert_eq!(
        std::fs::read(c.layout.cognitive_root().join("original-marker"))?,
        b"retain"
    );
    assert!(matches!(
        HostCurrentCutMemoryV1::initialize_absent(&c.layout, authority.clone(), c.cut.clone(),)
            .await,
        Err(E::Fenced(_))
    ));
    assert!(matches!(
        HostCurrentCutMemoryV1::open_current(&c.layout, authority, c.cut.clone(),).await,
        Err(E::Fenced(_))
    ));
    Ok(())
}

#[tokio::test]
async fn current_cut_real_revocation_fences_future_mutations_and_cold_open() -> TestResult {
    let c = Context::new()?;
    let owner = c.initialize().await?;
    let original = c.cut.load(CUT_OWNER)?;
    c.admin.revoke(LEASE, /*expected_revision*/ 1, [7; 32])?;
    assert!(matches!(
        owner.append_source(&c.access(), &c.source("denied")?).await,
        Err(E::Authority(_))
    ));
    assert_eq!(c.cut.load(CUT_OWNER)?, original);
    let retained = owner.authority.clone();
    owner.close().await;
    assert!(matches!(
        HostCurrentCutMemoryV1::open_current(&c.layout, retained, c.cut.clone(),).await,
        Err(E::Authority(_))
    ));
    Ok(())
}

#[test]
fn current_cut_registry_scope_and_private_production_token_are_not_descriptive_metadata()
-> TestResult {
    let c = Context::new()?;
    let actual = c.issue(/*revision*/ 1)?;
    let json = serde_json::to_vec(actual.production_authority())?;
    let cold: ProductionAuthorityLease = serde_json::from_slice(&json)?;
    assert!(actual.verify(&cold, c.layout.agent_id()).is_err());
    assert!(
        actual
            .verify(actual.production_authority(), c.layout.agent_id())
            .is_ok()
    );
    for changed in [
        "owner_epoch",
        "custody",
        "workspace",
        "target",
        "registry_owner",
    ] {
        let mut scope = c.scope.clone();
        match changed {
            "owner_epoch" => scope.owner_epoch += 1,
            "custody" => {
                scope.independent_custody_digest = Sha256Digest::for_bytes(b"other-custody")
            }
            "workspace" => {
                scope.consumer_workspace_sha256 = Sha256Digest::for_bytes(b"other-workspace")
            }
            "target" => scope.replay_parameter_scope.push_str("-changed"),
            "registry_owner" => scope.registry_owner_id.push_str("-changed"),
            _ => return Err("unexpected test case".into()),
        }
        assert!(
            RegistryMemoryAuthorityV1::from_registry(
                &c.layout,
                scope,
                c.admin.verifier(),
                c.clock.clone(),
                LEASE,
                1,
            )
            .is_err()
        );
    }
    Ok(())
}

#[tokio::test]
async fn current_cut_real_memory_grant_and_revocation_each_advance_independent_cut() -> TestResult {
    let c = Context::new()?;
    let owner = c.initialize().await?;
    let citation = owner
        .append_source(&c.access(), &c.source("evidence")?)
        .await?;
    let now = (c.clock.now_unix_ms()? / 1000) as i64;
    let memory = owner
        .create_memory(
            &c.access(),
            &MemoryDraft {
                stable_key: "authored-source-rows".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: "authored row payload".into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: now,
                    valid_to_unix_seconds: Some(now + 60),
                    citations: vec![citation],
                },
            },
        )
        .await?;
    let before = owner.current_anchor().await?;
    let request = SharedExperienceGrantV1 {
        memory_id: memory.id.memory_id,
        memory_revision: memory.id.revision,
        consumer: FederationConsumerAccess::new(
            c.layout.agent_id().clone(),
            c.scope.consumer_workspace_sha256.clone(),
        ),
        purpose: SharedExperiencePurposeV1::Replay {
            parameter_scope: c.scope.replay_parameter_scope.clone(),
            artifact_consumer: c.layout.agent_id().clone(),
        },
        expires_at_unix_seconds: now + 60,
    };
    let usage = owner
        .grant_shared_experience(&c.access(), &request, /*expected_revision*/ 0)
        .await?;
    let granted = owner.current_anchor().await?;
    assert_ne!(before, granted);
    owner.revoke_shared_experience(&c.access(), &usage).await?;
    assert_ne!(granted, owner.current_anchor().await?);
    assert_eq!(c.cut.load(CUT_OWNER)?.sequence(), 10);
    owner.close().await;
    Ok(())
}

#[tokio::test]
async fn current_cut_failed_real_mutation_does_not_republish_previous_anchor() -> TestResult {
    let c = Context::new()?;
    let owner = c.initialize().await?;
    // The Memory API rejects this empty source after the gate admitted its
    // exact operation. Even a known-looking ordinary error must remain fenced.
    let mut invalid = c.source("invalid-empty")?;
    invalid.content.clear();
    assert!(owner.append_source(&c.access(), &invalid).await.is_err());
    assert_eq!(c.cut.load(CUT_OWNER)?.phase_name(), "pending");
    assert!(
        owner
            .append_source(&c.access(), &c.source("never-retry")?)
            .await
            .is_err()
    );
    owner.close().await;
    Ok(())
}

#[tokio::test]
async fn current_cut_guarded_reads_survive_cold_open_and_reject_foreign_revoked_or_pending()
-> TestResult {
    for failure in ["revoked", "pending"] {
        let c = Context::new()?;
        let owner = c.initialize().await?;
        let draft = c.source("readable-evidence")?;
        let citation = owner.append_source(&c.access(), &draft).await?;
        let record = owner
            .create_memory(
                &c.access(),
                &MemoryDraft {
                    stable_key: "readable-memory".into(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: "exact local source reference".into(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: draft.observed_at_unix_seconds,
                        valid_to_unix_seconds: None,
                        citations: vec![citation.clone()],
                    },
                },
            )
            .await?;
        let expected_source = SourceCitationRecord {
            id: citation.clone(),
            scope: draft.scope.clone(),
            kind: draft.kind,
            content: draft.content.clone(),
            content_sha256: Sha256Digest::for_bytes(&draft.content),
            observed_at_unix_seconds: draft.observed_at_unix_seconds,
        };
        let cut = c.cut.load(CUT_OWNER)?;
        assert_eq!(
            owner
                .read_memory_head(&c.access(), &record.id.memory_id)
                .await?,
            record
        );
        assert_eq!(
            owner.read_citation(&c.access(), &citation).await?,
            expected_source
        );
        let foreign =
            CognitiveAccess::agent_private(AgentId::parse("00000000-0000-4000-8000-000000000124")?);
        assert!(
            owner
                .read_memory_head(&foreign, &record.id.memory_id)
                .await
                .is_err()
        );
        assert!(owner.read_citation(&foreign, &citation).await.is_err());
        assert_eq!(c.cut.load(CUT_OWNER)?, cut);
        let retained = owner.authority.clone();
        owner.close().await;
        let owner =
            HostCurrentCutMemoryV1::open_current(&c.layout, retained, c.cut.clone()).await?;
        let cold = owner
            .read_memory_head(&c.access(), &record.id.memory_id)
            .await?;
        assert_eq!(cold, record);
        assert_eq!(
            owner.read_citation(&c.access(), &cold.citations[0]).await?,
            expected_source
        );
        assert_eq!(c.cut.load(CUT_OWNER)?, cut);
        if failure == "revoked" {
            c.admin.revoke(LEASE, /*expected_revision*/ 1, [9; 32])?;
        } else {
            let mut invalid = c.source("leave-pending")?;
            invalid.content.clear();
            assert!(owner.append_source(&c.access(), &invalid).await.is_err());
            assert_eq!(c.cut.load(CUT_OWNER)?.phase_name(), "pending");
        }
        assert!(
            owner
                .read_memory_head(&c.access(), &record.id.memory_id)
                .await
                .is_err()
        );
        assert!(owner.read_citation(&c.access(), &citation).await.is_err());
        owner.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn current_cut_waiting_read_stays_serialized_then_fences_cancelled_pending() -> TestResult {
    let c = Context::new()?;
    let owner = c.initialize().await?;
    let permit = owner
        .begin_mutation(hash(&("cancelled-operation-with-waiting-reader",))?)
        .await?;
    let observed = {
        let mut read = std::pin::pin!(owner.current_anchor());
        let mut context = std::task::Context::from_waker(std::task::Waker::noop());
        assert!(matches!(
            std::future::Future::poll(read.as_mut(), &mut context),
            std::task::Poll::Pending
        ));
        // Cancelling the admitted operation releases serialization, never
        // rolls back durable Pending or publishes the previous Current cut.
        drop(permit);
        read.await
    };
    assert!(matches!(observed, Err(E::Fenced(_))));
    assert_eq!(c.cut.load(CUT_OWNER)?.phase_name(), "pending");
    assert!(
        owner
            .append_source(&c.access(), &c.source("denied-after-cancellation")?)
            .await
            .is_err()
    );
    assert_eq!(c.cut.load(CUT_OWNER)?.phase_name(), "pending");
    owner.close().await;
    Ok(())
}
