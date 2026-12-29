//! Explicit test-domain keys/oracle and real isolated Memory owner setup.
//! This is an example fixture, never a deployed independent Observer identity.
use std::fs;
use std::path::Path;
use std::sync::Arc;
use std::sync::RwLock;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde_json::Value;
use serde_json::json;

use super::wire::Result;
use super::wire::canonical;
use super::wire::check;
use super::wire::integer;
use super::wire::rows;
use super::wire::text;
use super::wire::{self};

pub fn now() -> Result<u64> {
    Ok(SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs())
}
pub fn sid(value: &str) -> Result<StableId> {
    Ok(StableId::new(value)?)
}

pub fn root_and_trust(config: &Value) -> Result<ActivatedLearningTrustV1> {
    let begin = integer(&config["issued_at"])?;
    let end = integer(&config["expires_at"])?;
    check(
        begin <= now()? && end > now()? && end - begin <= 3600,
        "fixed finite fixture trust window",
    )?;
    let root_key = SigningKey::from_bytes(&[231; 32]);
    let scope = Digest32::of_bytes(b"test-only-direct-pair-scope-v1");
    let objective = Digest32::of_bytes(b"test-only-direct-pair-objective-v1");
    let mut signers = Vec::new();
    for (role, name, seed) in [
        (LearningEvidenceRoleV1::Generator, "direct-generator", 232),
        (LearningEvidenceRoleV1::Evaluator, "direct-evaluator", 233),
        (LearningEvidenceRoleV1::Observer, "direct-observer", 234),
    ] {
        let key = SigningKey::from_bytes(&[seed; 32]);
        let controller = if config["observer_controller_collision"] == true
            && role == LearningEvidenceRoleV1::Observer
        {
            "direct-generator-controller".to_owned()
        } else {
            format!("{name}-controller")
        };
        signers.push(TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: sid(name)?,
                credential_chain_digest: Digest32::of_bytes(
                    format!("test-credential:{name}").as_bytes(),
                ),
                signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
                scope_digest: scope,
                authority_epoch: 1,
                authenticated_at: begin,
                expires_at: end,
            },
            controller_id: sid(&controller)?,
            verifying_key: key.verifying_key().to_bytes(),
            roles: vec![role],
            revoked_at: None,
        });
    }
    let root = LearningTrustRootV1 {
        root_id: sid("test-only-direct-root")?,
        scope_digest: scope,
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: begin,
        expires_at: end,
        revoked_at: None,
    };
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: sid("test-only-direct-distribution")?,
            generation: 1,
            effective_at: begin,
            trust: LearningEvidenceTrustV1 {
                scope_digest: scope,
                objective_digest: objective,
                authority_epoch: 1,
                signers,
            },
        },
        root_id: root.root_id.clone(),
        issued_at: begin,
        expires_at: end,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&signed.signing_bytes()?).to_bytes();
    Ok(activate_learning_trust(
        &root,
        signed,
        /*previous*/ None,
        now()?,
    )?)
}

pub fn sign(
    config: &Value,
    trust: &ActivatedLearningTrustV1,
    role: LearningEvidenceRoleV1,
    payload: &[u8],
) -> Result<SignedLearningEvidenceV1> {
    let (name, seed) = match role {
        LearningEvidenceRoleV1::Generator => ("direct-generator", 232),
        LearningEvidenceRoleV1::Evaluator => ("direct-evaluator", 233),
        LearningEvidenceRoleV1::Observer => ("direct-observer", 234),
        _ => return Err("fixture does not sign other roles".into()),
    };
    let key = SigningKey::from_bytes(&[seed; 32]);
    let payload_digest = Digest32::of_bytes(payload);
    let mut value = SignedLearningEvidenceV1 {
        evidence_id: sid(&format!("{name}:{payload_digest}"))?,
        principal_id: sid(name)?,
        role,
        trust_digest: trust.verifier().trust_digest(),
        scope_digest: Digest32::of_bytes(b"test-only-direct-pair-scope-v1"),
        objective_digest: Digest32::of_bytes(b"test-only-direct-pair-objective-v1"),
        authority_epoch: 1,
        issued_at: integer(&config["issued_at"])?,
        expires_at: integer(&config["expires_at"])?,
        payload_digest,
        signature: [0; 64],
    };
    value.signature = key.sign(&value.signing_bytes()).to_bytes();
    Ok(value)
}

pub async fn setup(seed_path: &Path, output: &Path) -> Result<()> {
    check(!output.exists(), "exclusive fixture configuration required")?;
    let mut config = wire::parse(&fs::read(seed_path)?, 1024 * 1024)?;
    check(
        config["schema"] == "hepta-direct-pair-test-host-v1",
        "test-only fixture profile",
    )?;
    let fleet_path = Path::new(text(&config["fleet_root"])?);
    fs::create_dir(fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?;
    let owner = AgentId::parse(text(&config["owner_id"])?)?;
    let consumer_id = AgentId::parse(text(&config["consumer_id"])?)?;
    let store = CognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let access = CognitiveAccess::agent_private(owner);
    let consumer = FederationConsumerAccess::new(
        consumer_id.clone(),
        Sha256Digest::parse(text(&config["workspace_sha256"])?)?,
    );
    let purpose = SharedExperiencePurposeV1::Replay {
        parameter_scope: text(&config["parameter_scope"])?.to_owned(),
        artifact_consumer: consumer_id,
    };
    let mut output_tasks = Vec::new();
    for task in rows(&config["tasks"], 255)? {
        wire::closed(task, &["task_id", "input_b64", "expected_output_b64"])?;
        let input = wire::bytes(&task["input_b64"], 64 * 1024)?;
        let input = String::from_utf8(input)?;
        let task_id = text(&task["task_id"])?;
        let citation = store
            .append_source(
                &access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: format!("direct-fixture-source:{task_id}"),
                    content: input.as_bytes().to_vec(),
                    observed_at_unix_seconds: i64::try_from(integer(&config["issued_at"])?)?,
                },
            )
            .await?;
        let memory = store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: format!("direct-fixture-memory:{task_id}"),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: input,
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: i64::try_from(integer(&config["issued_at"])?)?,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await?;
        let receipt = store
            .grant_shared_experience(
                &access,
                &SharedExperienceGrantV1 {
                    memory_id: memory.id.memory_id.clone(),
                    memory_revision: memory.id.revision,
                    consumer: consumer.clone(),
                    purpose: purpose.clone(),
                    expires_at_unix_seconds: i64::try_from(integer(&config["expires_at"])?)?,
                },
                /*expected_revision*/ 0,
            )
            .await?;
        output_tasks.push(json!({"task_id": task_id, "input_b64": task["input_b64"],
            "expected_output_b64": task["expected_output_b64"], "policy_id": receipt.policy_id().as_str(),
            "policy_revision": receipt.policy_revision(), "source_event_sha256": receipt.source_support_digest().as_str()}));
    }
    config["tasks"] = json!(output_tasks);
    let raw = canonical(&config)?;
    use std::io::Write;
    let mut output = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output)?;
    output.write_all(&raw)?;
    output.sync_all()?;
    Ok(())
}

pub struct Loaded {
    pub config: Value,
    pub store: Arc<CognitiveStore>,
    pub receipts: Vec<SharedExperienceUseV1>,
    pub host: DirectPairMemoryHostV1,
    pub trust: Arc<RwLock<ActivatedLearningTrustV1>>,
    pub parent: Vec<u8>,
    pub candidate: Vec<u8>,
    pub runtime: Digest32,
}

impl Loaded {
    pub async fn load(config_path: &Path, selected: Option<&[String]>) -> Result<Self> {
        let mut config = wire::parse(&fs::read(config_path)?, 1024 * 1024)?;
        wire::closed(
            &config,
            &[
                "schema",
                "fleet_root",
                "owner_id",
                "consumer_id",
                "workspace_sha256",
                "parameter_scope",
                "issued_at",
                "expires_at",
                "parent_artifact",
                "candidate_artifact",
                "arm_runtime",
                "parent_command",
                "candidate_command",
                "environment_sha256",
                "tasks",
                "observer_controller_collision",
                "observer_fault",
            ],
        )?;
        check(
            config["schema"] == "hepta-direct-pair-test-host-v1",
            "explicit test-only host required",
        )?;
        let pool = rows(&config["tasks"], 255)?.to_vec();
        let mut unique = std::collections::BTreeSet::new();
        for task in &pool {
            check(
                unique.insert(text(&task["task_id"])?.to_owned()),
                "duplicate configured source task",
            )?;
        }
        if let Some(selected) = selected {
            check(
                !selected.is_empty() && selected.len() <= 255,
                "bounded predeclared source cohort",
            )?;
            let mut ids = std::collections::BTreeSet::new();
            let mut selected_tasks = Vec::new();
            for id in selected {
                check(ids.insert(id.clone()), "duplicate selected source task")?;
                selected_tasks.push(
                    pool.iter()
                        .find(|task| task["task_id"] == *id)
                        .ok_or("source task outside the configured host cohort")?
                        .clone(),
                );
            }
            config["tasks"] = json!(selected_tasks);
        }

        let owner = AgentId::parse(text(&config["owner_id"])?)?;
        let consumer_id = AgentId::parse(text(&config["consumer_id"])?)?;
        let consumer = FederationConsumerAccess::new(
            consumer_id.clone(),
            Sha256Digest::parse(text(&config["workspace_sha256"])?)?,
        );
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: text(&config["parameter_scope"])?.to_owned(),
            artifact_consumer: consumer_id,
        };
        let fleet = HeptaFleetRoot::parse(Path::new(text(&config["fleet_root"])?).canonicalize()?)?;
        let store = Arc::new(CognitiveStore::open(&fleet.layout().agent(&owner)).await?);
        let mut sources = Vec::new();
        let mut receipts = Vec::new();
        for task in rows(&config["tasks"], 255)? {
            wire::closed(
                task,
                &[
                    "task_id",
                    "input_b64",
                    "expected_output_b64",
                    "policy_id",
                    "policy_revision",
                    "source_event_sha256",
                ],
            )?;
            let policy = Sha256Digest::parse(text(&task["policy_id"])?)?;
            let receipt = store
                .read_shared_experience(&consumer, &policy, &purpose)
                .await?;
            check(
                receipt.policy_revision() == integer(&task["policy_revision"])?
                    && receipt.source_support_digest().as_str()
                        == text(&task["source_event_sha256"])?
                    && receipt.memory().content.as_bytes()
                        == wire::bytes(&task["input_b64"], 64 * 1024)?,
                "actual original Memory source differs",
            )?;
            sources.push(DirectPairMemoryTaskSourceV1 {
                task_id: wire::id(&task["task_id"])?,
                owner: Arc::clone(&store),
                original_use: receipt.clone(),
            });
            receipts.push(receipt);
        }
        let trust = Arc::new(RwLock::new(root_and_trust(&config)?));
        let host = DirectPairMemoryHostV1::new(sources, Arc::clone(&trust)).await?;
        let parent = fs::read(text(&config["parent_artifact"])?)?;
        let candidate = fs::read(text(&config["candidate_artifact"])?)?;
        check(
            parent.len() <= 16 * 1024 * 1024 && candidate.len() <= 16 * 1024 * 1024,
            "artifact bound",
        )?;
        let runtime = Digest32::of_bytes(&fs::read(text(&config["arm_runtime"])?)?);
        Ok(Self {
            config,
            store,
            receipts,
            host,
            trust,
            parent,
            candidate,
            runtime,
        })
    }

    pub fn artifacts(&self) -> Result<ProductArtifactPairV1<'_>> {
        let semantics = Digest32::of_bytes(b"test-only-direct-arm-json-v1");
        Ok(ProductArtifactPairV1 {
            baseline: ProductArtifactPayloadV1::new(
                &self.parent,
                Generation::new(1)?,
                self.runtime,
                semantics,
            )?,
            candidate: ProductArtifactPayloadV1::new(
                &self.candidate,
                Generation::new(2)?,
                self.runtime,
                semantics,
            )?,
        })
    }

    pub fn rubric(&self) -> Result<Digest32> {
        let rows: Vec<_> = rows(&self.config["tasks"], 255)?
            .iter()
            .map(|row| json!([row["task_id"], row["expected_output_b64"]]))
            .collect();
        Ok(Digest32::of_bytes(&canonical(&json!(rows))?))
    }

    pub fn source_identities(&self) -> Value {
        let mut rows: Vec<_> = self
            .host
            .source_events()
            .into_iter()
            .map(|value| vec!["source_event_sha256".to_owned(), value])
            .collect();
        rows.sort();
        json!(rows)
    }

    pub async fn revoke_first(&self) -> Result<()> {
        let owner = AgentId::parse(text(&self.config["owner_id"])?)?;
        self.store
            .revoke_shared_experience(&CognitiveAccess::agent_private(owner), &self.receipts[0])
            .await?;
        Ok(())
    }
}

pub fn scope(axis: &str) -> Digest32 {
    Digest32::of_bytes(format!("hepta.direct.owned-command.v1:{axis}:whole-batch:wait4-return:excludes-collector-persistence").as_bytes())
}
