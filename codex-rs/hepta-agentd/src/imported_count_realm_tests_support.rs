//! Fresh count-memory DEV owners, independent of GoalError and historical runs.
//! Roles have separate OS-generated keys. Public archives carry no signing keys.
use super::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::HostAnchoredAuthorityClockV1;
use codex_hepta_contracts::HostAuthorityClockPolicyV1;
use codex_hepta_contracts::authority_lease::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_paths::HeptaFleetRoot;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::io::Read;
use std::time::Duration;

fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn digest(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn private(path: &Path) -> ImportResult<()> {
    std::fs::create_dir_all(path)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))?;
    Ok(())
}
fn key() -> ImportResult<SigningKey> {
    let mut secret = [0; 32];
    File::open("/dev/urandom")?.read_exact(&mut secret)?;
    let key = SigningKey::from_bytes(&secret);
    secret.fill(0);
    Ok(key)
}
struct Role {
    key: SigningKey,
    trusted: TrustedLearningSignerV1,
}

pub(super) struct CountRealm {
    pub root: PathBuf,
    pub memory: Arc<HostCurrentCutMemoryV1>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub source: ImportedObservationOwnerV1,
    pub access: CognitiveAccess,
    pub consumer: FederationConsumerAccess,
    pub purpose: SharedExperiencePurposeV1,
    pub admin: AuthorityLeaseRegistry,
    pub clock: Arc<dyn AuthorityClock>,
    roles: Vec<Role>,
}
impl CountRealm {
    pub(super) async fn create(root: &Path, parameter_scope: &str) -> ImportResult<Self> {
        if !root.is_absolute() {
            return Err("explicit new count realm path required".into());
        }
        std::fs::create_dir(root)?;
        private(root)?;
        let control = root.join("independent-control");
        for p in [
            "clock-floor",
            "registry-floor",
            "memory-cut",
            "ledger",
            "signatures",
            "imports",
        ] {
            private(&control.join(p))?;
        }
        let clock: Arc<dyn AuthorityClock> = Arc::new(HostAnchoredAuthorityClockV1::from_host(
            "count-dev-clock".into(),
            HostAuthorityClockPolicyV1 {
                maximum_anchor_age: Duration::from_secs(600),
                maximum_wall_clock_skew: Duration::from_secs(5),
            },
            Arc::new(FileAuthorityFrontierStoreV1::create(
                File::open(control.join("clock-floor"))?,
                "count-dev-clock".into(),
                0_u64,
            )?),
        )?);
        let admin = AuthorityLeaseRegistry::open_state_dir_with_trust(
            &control.join("registry"),
            "count-dev-admin".into(),
            clock.clone(),
            Arc::new(FileAuthorityFrontierStoreV1::create(
                File::open(control.join("registry-floor"))?,
                "count-dev-admin".into(),
                AuthorityLeaseFrontier::for_empty_epoch(1)?,
            )?),
        )?;
        let agent = AgentId::parse("00000000-0000-4000-8000-000000000849")?;
        let consumer = FederationConsumerAccess::new(
            agent.clone(),
            Sha256Digest::for_bytes(b"imported-count-memory-dev-workspace"),
        );
        let fleet = root.join("data/fleet");
        private(&fleet)?;
        let layout = HeptaFleetRoot::parse(fleet)?.layout().agent(&agent);
        private(layout.agent_root())?;
        let scope = HostMemoryRecoveryScopeV1 {
            principal_id: "count-dev-operator".into(),
            registry_owner_id: "count-dev-admin".into(),
            owner_epoch: 1,
            cut_owner_id: "count-dev-memory".into(),
            independent_custody_digest: Sha256Digest::for_bytes(
                control.as_os_str().as_encoded_bytes(),
            ),
            consumer_workspace_sha256: consumer.workspace_sha256().clone(),
            replay_parameter_scope: parameter_scope.into(),
        };
        let now = clock.now_unix_ms()?;
        admin.put_lease(
            AuthorityLease {
                schema_version: 1,
                lease_id: "count-dev-memory-lease".into(),
                authority_epoch: 1,
                revision: 1,
                binding: host_memory_recovery_binding_v1(&layout, &scope)?,
                issued_at_unix_ms: now,
                expires_at_unix_ms: now + 600_000,
            },
            0,
        )?;
        let authority = Arc::new(RegistryMemoryAuthorityV1::from_registry(
            &layout,
            scope.clone(),
            admin.verifier(),
            clock.clone(),
            "count-dev-memory-lease",
            1,
        )?);
        let cut = Arc::new(FileAuthorityFrontierStoreV1::create(
            File::open(control.join("memory-cut"))?,
            "count-dev-memory".into(),
            MemoryCurrentCutFrontierV1::uninitialized(&layout, &scope)?,
        )?);
        let memory =
            Arc::new(HostCurrentCutMemoryV1::initialize_absent(&layout, authority, cut).await?);
        let scope_digest = digest(parameter_scope);
        let roles = [
            ("count-dev-observer", LearningEvidenceRoleV1::Observer),
            ("count-dev-evaluator", LearningEvidenceRoleV1::Evaluator),
        ]
        .into_iter()
        .map(|(name, role)| -> ImportResult<_> {
            let key = key()?;
            let trusted = TrustedLearningSignerV1 {
                principal: AuthenticatedPrincipalV1 {
                    principal_id: id(name),
                    credential_chain_digest: digest(&format!("{name}:local-enrollment")),
                    signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                    scope_digest,
                    authority_epoch: 1,
                    authenticated_at: now - 1,
                    expires_at: now + 600_000,
                },
                controller_id: id(&format!("{name}:separate-component")),
                verifying_key: key.verifying_key().to_bytes(),
                roles: vec![role],
                revoked_at: None,
            };
            Ok(Role { key, trusted })
        })
        .collect::<ImportResult<Vec<_>>>()?;
        let root_key = key()?;
        let root_trust = LearningTrustRootV1 {
            root_id: id("count-dev-root"),
            scope_digest,
            verifying_key: root_key.verifying_key().to_bytes(),
            valid_from: now - 2,
            expires_at: now + 600_000,
            revoked_at: None,
        };
        let mut signed = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: id("count-dev-trust"),
                generation: 1,
                effective_at: now - 1,
                trust: LearningEvidenceTrustV1 {
                    scope_digest,
                    objective_digest: digest("imported-count-memory-external-dev-only"),
                    authority_epoch: 1,
                    signers: roles.iter().map(|r| r.trusted.clone()).collect(),
                },
            },
            root_id: root_trust.root_id.clone(),
            issued_at: now - 1,
            expires_at: now + 600_000,
            signature: [0; 64],
        };
        signed.signature = root_key.sign(&signed.signing_bytes()?).to_bytes();
        let public = serde_json::json!({"schema":"hepta.imported-count-dev-public-trust.v1","parameter_scope":parameter_scope,"native_execution_custody":false,
            "root":{"id":root_trust.root_id.as_str(),"scope":scope_digest.to_string(),"key":root_trust.verifying_key.to_vec(),"valid_from":root_trust.valid_from,"expires_at":root_trust.expires_at,"revoked_at":root_trust.revoked_at},
            "distribution":{"id":signed.distribution.distribution_id.as_str(),"generation":signed.distribution.generation,"effective_at":signed.distribution.effective_at,
                "issued_at":signed.issued_at,"expires_at":signed.expires_at,"objective":signed.distribution.trust.objective_digest.to_string(),"authority_epoch":1,
                "signing_bytes":signed.signing_bytes()?,"signature":signed.signature.to_vec()},
            "signers":roles.iter().map(|r|serde_json::json!({"principal":r.trusted.principal.principal_id.as_str(),"controller":r.trusted.controller_id.as_str(),
                "credential_chain":r.trusted.principal.credential_chain_digest.to_string(),"key":r.trusted.verifying_key.to_vec(),"role":format!("{:?}",r.trusted.roles[0]),
                "authenticated_at":r.trusted.principal.authenticated_at,"expires_at":r.trusted.principal.expires_at,"revoked_at":r.trusted.revoked_at})).collect::<Vec<_>>()});
        crate::cell_semantic_process::write_new(
            &control.join("PUBLIC-TRUST.json"),
            &serde_json::to_vec(&public)?,
        )?;
        let trust = activate_learning_trust(&root_trust, signed, None, now)?;
        let binding = Digest32::of_bytes(root.as_os_str().as_encoded_bytes());
        let file = |name| {
            std::fs::OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(control.join("ledger").join(name))
        };
        let writer = LedgerWriter::from_durable(
            DurableLedger::create(file("events")?, binding, 64)?,
            LedgerWitnessStore::create(file("witness")?, binding)?,
            trust,
            &File::open(control.join("ledger"))?,
            &File::open(control.join("ledger"))?,
        )?;
        let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
        let access = CognitiveAccess::agent_private(agent);
        let source =
            ImportedObservationOwnerV1::new(memory.clone(), access.clone(), learning.clone())?;
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: parameter_scope.into(),
            artifact_consumer: consumer.agent_id().clone(),
        };
        File::open(&control)?.sync_all()?;
        Ok(Self {
            root: root.to_path_buf(),
            memory,
            learning,
            source,
            access,
            consumer,
            purpose,
            admin,
            clock,
            roles,
        })
    }

    pub(super) fn sign(
        &self,
        role: LearningEvidenceRoleV1,
        payload: &[u8],
    ) -> ImportResult<SignedLearningEvidenceV1> {
        let signer = self
            .roles
            .iter()
            .find(|r| r.trusted.roles == vec![role])
            .ok_or("role not enrolled in this count realm")?;
        let now = self.clock.now_unix_ms()?;
        let (trust, scope, objective, epoch) = self.learning.with_writer(|w| {
            (
                w.verifier().trust_digest(),
                w.verifier().scope_digest(),
                w.verifier().objective_digest(),
                w.verifier().authority_epoch(),
            )
        })?;
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: id(&format!(
                "count-dev-evidence:{}",
                Digest32::of_bytes(payload)
            )),
            principal_id: signer.trusted.principal.principal_id.clone(),
            role,
            trust_digest: trust,
            scope_digest: scope,
            objective_digest: objective,
            authority_epoch: epoch,
            issued_at: now,
            expires_at: (now + 300_000).min(signer.trusted.principal.expires_at),
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = signer.key.sign(&evidence.signing_bytes()).to_bytes();
        crate::cell_semantic_process::write_new(
            &self
                .root
                .join("independent-control/signatures")
                .join(format!(
                    "{}-{}.json",
                    evidence.principal_id, evidence.payload_digest
                )),
            &serde_json::to_vec(
                &serde_json::json!({"original_payload":payload,"original_evidence_signing_bytes":evidence.signing_bytes(),"signature":evidence.signature.to_vec(),"public_key":signer.trusted.verifying_key.to_vec()}),
            )?,
        )?;
        Ok(evidence)
    }

    pub(super) async fn close(self) -> ImportResult<()> {
        let Self { memory, source, .. } = self;
        drop(source);
        Arc::try_unwrap(memory)
            .map_err(|_| "count realm Memory still borrowed")?
            .close()
            .await;
        Ok(())
    }
}
