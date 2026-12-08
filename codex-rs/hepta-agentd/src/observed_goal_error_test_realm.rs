//! Isolated protocol-test owners. The file frontiers, SQLite Memory, ledger,
//! signatures and leases are real; the separately named source fixtures are
//! artificial and never qualify a model or authorize a production effect.

use crate::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::authority_lease::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

pub(super) type TestResult<T = ()> = SemanticPredictionResultV1<T>;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).unwrap()
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn directory(path: &Path) -> TestResult {
    std::fs::create_dir_all(path)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))?;
    Ok(())
}

fn fresh_key() -> TestResult<SigningKey> {
    let mut bytes = [0; 32];
    File::open("/dev/urandom")?.read_exact(&mut bytes)?;
    let key = SigningKey::from_bytes(&bytes);
    bytes.fill(0);
    Ok(key)
}

struct Role {
    key: Arc<SigningKey>,
    trusted: TrustedLearningSignerV1,
}

impl Role {
    fn new(name: &str, role: LearningEvidenceRoleV1, now: u64) -> TestResult<Self> {
        let key = fresh_key()?;
        let trusted = TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: id(name),
                credential_chain_digest: digest(&format!("{name}-enrollment")),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: digest("observed-test-scope"),
                authority_epoch: 1,
                authenticated_at: now - 1,
                expires_at: now + 600_000,
            },
            controller_id: id(&format!("{name}-component")),
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![role],
            revoked_at: None,
        };
        Ok(Self {
            key: Arc::new(key),
            trusted,
        })
    }
}

pub(super) struct Realm {
    _temp: Option<tempfile::TempDir>,
    pub root: PathBuf,
    pub memory: Arc<HostCurrentCutMemoryV1>,
    pub admin: Arc<AuthorityLeaseRegistry>,
    pub clock: Arc<dyn AuthorityClock>,
    pub access: CognitiveAccess,
    pub consumer: FederationConsumerAccess,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub source: Arc<ObservedGoalErrorSourceOwnerV1>,
    pub now: u64,
    roles: Vec<Role>,
}

impl Realm {
    pub async fn close(self) -> TestResult {
        let Self {
            _temp,
            memory,
            source,
            ..
        } = self;
        drop(source);
        Arc::try_unwrap(memory)
            .map_err(|_| "test retained an original Memory owner")?
            .close()
            .await;
        drop(_temp);
        Ok(())
    }
    pub async fn new(parent: &ObservedGoalErrorModelV1) -> TestResult<Self> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        Self::initialize(root, Some(temp), parent).await
    }
    pub async fn new_retained(root: &Path, parent: &ObservedGoalErrorModelV1) -> TestResult<Self> {
        if !root.is_absolute() {
            return Err("explicit new retained development realm required".into());
        }
        std::fs::create_dir(root)?;
        Self::initialize(root.to_path_buf(), None, parent).await
    }
    async fn initialize(
        root: PathBuf,
        temp: Option<tempfile::TempDir>,
        parent: &ObservedGoalErrorModelV1,
    ) -> TestResult<Self> {
        directory(&root)?;
        let control = root.join("separate-control");
        for name in ["clock", "registry", "cut", "ledger", "signatures"] {
            directory(&control.join(name))?;
        }
        let clock: Arc<dyn AuthorityClock> = Arc::new(HostAnchoredAuthorityClockV1::from_host(
            "observed-test-clock".into(),
            HostAuthorityClockPolicyV1 {
                maximum_anchor_age: Duration::from_secs(600),
                maximum_wall_clock_skew: Duration::from_secs(5),
            },
            Arc::new(FileAuthorityFrontierStoreV1::create(
                File::open(control.join("clock"))?,
                "observed-test-clock".into(),
                0_u64,
            )?),
        )?);
        let admin = AuthorityLeaseRegistry::open_state_dir_with_trust(
            &control.join("registry-state"),
            "observed-test-admin".into(),
            clock.clone(),
            Arc::new(FileAuthorityFrontierStoreV1::create(
                File::open(control.join("registry"))?,
                "observed-test-admin".into(),
                AuthorityLeaseFrontier::for_empty_epoch(1)?,
            )?),
        )?;
        let agent = AgentId::parse("00000000-0000-4000-8000-000000000763")?;
        let consumer = FederationConsumerAccess::new(
            agent.clone(),
            Sha256Digest::for_bytes(b"observed-test-workspace"),
        );
        let fleet = root.join("data/fleet");
        directory(&fleet)?;
        let layout = HeptaFleetRoot::parse(fleet)?.layout().agent(&agent);
        directory(layout.agent_root())?;
        let scope = HostMemoryRecoveryScopeV1 {
            principal_id: "observed-test-operator".into(),
            registry_owner_id: "observed-test-admin".into(),
            owner_epoch: 1,
            cut_owner_id: "observed-test-cut".into(),
            independent_custody_digest: Sha256Digest::for_bytes(
                control.as_os_str().as_encoded_bytes(),
            ),
            consumer_workspace_sha256: consumer.workspace_sha256().clone(),
            replay_parameter_scope: observed_goal_error_parameter_scope_v1(parent)?,
        };
        let now = clock.now_unix_ms()?;
        admin.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: "observed-test-memory".into(),
                authority_epoch: 1,
                revision: 1,
                binding: host_memory_recovery_binding_v1(&layout, &scope)?,
                issued_at_unix_ms: now,
                expires_at_unix_ms: now + 600_000,
            },
            /*expected_revision*/ 0,
        )?;
        let authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
            &layout,
            scope.clone(),
            admin.verifier(),
            clock.clone(),
            "observed-test-memory",
            /*revision*/ 1,
        )?);
        let cut = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("cut"))?,
            "observed-test-cut".into(),
            MemoryCurrentCutFrontierV1::uninitialized(&layout, &scope)?,
        )?);
        let memory =
            Arc::new(HostCurrentCutMemoryV1::initialize_absent(&layout, authority, cut).await?);
        let roles = [
            ("observed-generator", LearningEvidenceRoleV1::Generator),
            ("observed-observer", LearningEvidenceRoleV1::Observer),
            ("observed-evaluator", LearningEvidenceRoleV1::Evaluator),
        ]
        .into_iter()
        .map(|(name, role)| Role::new(name, role, now))
        .collect::<Result<Vec<_>, _>>()?;
        let root_key = fresh_key()?;
        let root_trust = LearningTrustRootV1 {
            root_id: id("observed-test-root"),
            scope_digest: digest("observed-test-scope"),
            verifying_key: root_key.verifying_key().to_bytes(),
            valid_from: now - 2,
            expires_at: now + 600_000,
            revoked_at: None,
        };
        let mut signed = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id("observed-test-trust"),
                generation: 1,
                effective_at: now - 1,
                trust: LearningEvidenceTrustV1 {
                    scope_digest: digest("observed-test-scope"),
                    objective_digest: digest("observed-test-objective"),
                    authority_epoch: 1,
                    signers: roles.iter().map(|role| role.trusted.clone()).collect(),
                },
            },
            root_id: root_trust.root_id.clone(),
            issued_at: now - 1,
            expires_at: now + 600_000,
            signature: [0; 64],
        };
        signed.signature = root_key.sign(&signed.signing_bytes()?).to_bytes();
        let public = serde_json::json!({"schema":"hepta.isolated-development-learning-trust-evidence.v1", "created_at":now,
            "claim":"actual independently keyed development components; not production deployment or independent scientific evaluation",
            "root_id":root_trust.root_id.as_str(),"root_verifying_key":root_trust.verifying_key.to_vec(),
            "distribution_payload":signed.signing_bytes()?,"distribution_signature":signed.signature.to_vec(),
            "signers":roles.iter().map(|role|serde_json::json!({"principal_id":role.trusted.principal.principal_id.as_str(),
                "controller_id":role.trusted.controller_id.as_str(),"verifying_key":role.trusted.verifying_key.to_vec(),
                "scope_sha256":role.trusted.principal.scope_digest.to_string(),"roles":format!("{:?}",role.trusted.roles)})).collect::<Vec<_>>()});
        std::fs::write(
            control.join("original-learning-trust-public.json"),
            serde_json::to_vec(&public)?,
        )?;
        let trust = activate_learning_trust(&root_trust, signed, None, now)?;
        let binding = digest("observed-test-ledger");
        let file = |name| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(control.join("ledger").join(name))
        };
        let writer = LedgerWriter::from_durable(
            DurableLedger::create(file("events")?, binding, /*max_records*/ 64)?,
            LedgerWitnessStore::create(file("witness")?, binding)?,
            trust,
            &File::open(control.join("ledger"))?,
            &File::open(control.join("ledger"))?,
        )?;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
        let access = CognitiveAccess::agent_private(agent);
        let source = Arc::new(ObservedGoalErrorSourceOwnerV1::new(
            memory.clone(),
            access.clone(),
            learning.clone(),
            clock.clone(),
        )?);
        Ok(Self {
            _temp: temp,
            root,
            memory,
            admin: Arc::new(admin),
            clock,
            access,
            consumer,
            learning,
            source,
            now,
            roles,
        })
    }
    pub fn principal(&self, role: LearningEvidenceRoleV1) -> AuthenticatedPrincipalV1 {
        self.roles
            .iter()
            .find(|r| r.trusted.roles == vec![role])
            .unwrap()
            .trusted
            .principal
            .clone()
    }
    pub fn sign(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
    ) -> TestResult<SignedLearningEvidenceV1> {
        let signer = self
            .roles
            .iter()
            .find(|r| r.trusted.roles == vec![role])
            .unwrap();
        let verifier = self
            .learning
            .with_writer(|writer| writer.verifier().clone())?;
        let mut value = SignedLearningEvidenceV1 {
            evidence_id: id(&format!(
                "observed-test-evidence-{}",
                Digest32::of_bytes(payload)
            )),
            principal_id: signer.trusted.principal.principal_id.clone(),
            role,
            trust_digest: verifier.trust_digest(),
            scope_digest: digest("observed-test-scope"),
            objective_digest: digest("observed-test-objective"),
            authority_epoch: 1,
            issued_at: self.now,
            expires_at: self.now + 300_000,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        value.signature = signer.key.sign(&value.signing_bytes()).to_bytes();
        Ok(value)
    }
}

#[path = "observed_goal_error_test_signers.rs"]
mod signers;
pub(super) use signers::development_final_use;
#[path = "observed_goal_error_prospective_effect_tests.rs"]
mod prospective_effect;
#[path = "observed_goal_error_reopen_tests.rs"]
mod reopen;
pub(super) use prospective_effect::ProspectiveIssuer;
