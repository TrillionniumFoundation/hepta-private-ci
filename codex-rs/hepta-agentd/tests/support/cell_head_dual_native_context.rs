//! Actual registry, protected host time, retained external frontier and Current.
use super::numeric::*;
use codex_hepta_agentd::*;
use codex_hepta_contracts::authority_lease::*;
use codex_hepta_contracts::*;
use codex_hepta_memory::*;
use codex_hepta_paths::*;
use std::fs::File;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
pub const ADMIN: &str = "dual-native-original-admin";
pub const CURRENT_LEASE: &str = "dual-native-current-owner-lease";
pub const MODEL_LEASE: &str = "dual-native-model-update-lease";
const CUT_OWNER: &str = "dual-native-original-cut";
const CLOCK_OWNER: &str = "dual-native-protected-clock";
static NEXT: AtomicU64 = AtomicU64::new(0);
pub fn private_dir(path: &Path) -> TestResult {
    std::fs::create_dir_all(path)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))?;
    Ok(())
}
pub struct Context {
    _temporary: Option<tempfile::TempDir>,
    pub root: PathBuf,
    pub layout: HeptaAgentLayout,
    pub scope: HostMemoryRecoveryScopeV1,
    pub clock: Arc<HostAnchoredAuthorityClockV1>,
    pub admin: Arc<AuthorityLeaseRegistry>,
    pub cut: Arc<FileAuthorityFrontierStoreV1<MemoryCurrentCutFrontierV1>>,
}
impl Context {
    pub fn new(name: &str, target: &CellHeadDualMemoryReplayTargetV1) -> TestResult<Self> {
        let (temporary, root) = match std::env::var_os("HEPTA_DUAL_NATIVE_EVIDENCE_ROOT") {
            Some(base) => {
                let base = PathBuf::from(base).canonicalize()?;
                let root = base.join(format!(
                    "{name}-{}-{}",
                    std::process::id(),
                    NEXT.fetch_add(1, Ordering::Relaxed)
                ));
                std::fs::create_dir(&root)?;
                (None, root)
            }
            None => {
                let temp = tempfile::tempdir()?;
                let root = temp.path().canonicalize()?;
                (Some(temp), root)
            }
        };
        private_dir(&root)?;
        let fleet = root.join("data-domain/fleet");
        private_dir(&fleet)?;
        let consumer = consumer()?;
        let layout = HeptaFleetRoot::parse(fleet)?
            .layout()
            .agent(consumer.agent_id());
        private_dir(layout.agent_root())?;
        let control = root.join("retained-control");
        for part in ["clock-floor", "registry-floor", "memory-cut"] {
            private_dir(&control.join(part))?;
        }
        let floor = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("clock-floor"))?,
            CLOCK_OWNER.into(),
            0_u64,
        )?);
        let clock = Arc::new(HostAnchoredAuthorityClockV1::from_host(
            CLOCK_OWNER.into(),
            HostAuthorityClockPolicyV1 {
                maximum_anchor_age: Duration::from_secs(600),
                maximum_wall_clock_skew: Duration::from_secs(5),
            },
            floor,
        )?);
        let registry_floor = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("registry-floor"))?,
            ADMIN.into(),
            AuthorityLeaseFrontier::for_empty_epoch(1)?,
        )?);
        let admin = Arc::new(AuthorityLeaseRegistry::open_state_dir_with_trust(
            &control.join("registry"),
            ADMIN.into(),
            clock.clone(),
            registry_floor,
        )?);
        let SharedExperiencePurposeV1::Replay {
            parameter_scope, ..
        } = target.purpose(&consumer)?
        else {
            return Err("dual purpose is not Replay".into());
        };
        let scope = HostMemoryRecoveryScopeV1 {
            principal_id: "authored-dual-native-operator".into(),
            registry_owner_id: ADMIN.into(),
            owner_epoch: 1,
            cut_owner_id: CUT_OWNER.into(),
            independent_custody_digest: Sha256Digest::for_bytes(
                control.as_os_str().as_encoded_bytes(),
            ),
            consumer_workspace_sha256: consumer.workspace_sha256().clone(),
            replay_parameter_scope: parameter_scope,
        };
        let cut = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("memory-cut"))?,
            CUT_OWNER.into(),
            MemoryCurrentCutFrontierV1::uninitialized(&layout, &scope)?,
        )?);
        Ok(Self {
            _temporary: temporary,
            root,
            layout,
            scope,
            clock,
            admin,
            cut,
        })
    }
    pub async fn initialize(&self) -> TestResult<HostCurrentCutMemoryV1> {
        let now = self.clock.now_unix_ms()?;
        self.admin.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: CURRENT_LEASE.into(),
                authority_epoch: 1,
                revision: 1,
                binding: host_memory_recovery_binding_v1(&self.layout, &self.scope)?,
                issued_at_unix_ms: now,
                expires_at_unix_ms: now + 120_000,
            },
            /*expected_revision*/ 0,
        )?;
        let authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
            &self.layout,
            self.scope.clone(),
            self.admin.verifier(),
            self.clock.clone(),
            CURRENT_LEASE,
            /*revision*/ 1,
        )?);
        Ok(
            HostCurrentCutMemoryV1::initialize_absent(&self.layout, authority, self.cut.clone())
                .await?,
        )
    }
    pub fn issue_model(
        &self,
        binding: AuthorityLeaseBinding,
        lifetime: Duration,
    ) -> TestResult<CellHeadDualModelUpdateLeaseV1> {
        let now = self.clock.now_unix_ms()?;
        self.admin.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: MODEL_LEASE.into(),
                authority_epoch: 1,
                revision: 1,
                binding,
                issued_at_unix_ms: now,
                expires_at_unix_ms: now + u64::try_from(lifetime.as_millis())?,
            },
            /*expected_revision*/ 0,
        )?;
        Ok(CellHeadDualModelUpdateLeaseV1::new(
            self.admin.verifier(),
            id(MODEL_LEASE)?,
            /*revision*/ 1,
        )?)
    }
    pub fn access(&self) -> CognitiveAccess {
        CognitiveAccess::agent_private(self.layout.agent_id().clone())
    }
    pub fn record(&self, name: &str, value: &impl serde::Serialize) -> TestResult {
        std::fs::write(self.root.join(name), serde_json::to_vec_pretty(value)?)?;
        Ok(())
    }
}
