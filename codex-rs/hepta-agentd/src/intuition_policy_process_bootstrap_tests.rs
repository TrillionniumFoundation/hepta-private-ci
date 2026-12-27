//! Synthetic credentials exercise native file owners, not live product adoption.

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::LedgerRecord;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_learning_ledger::activate_learning_trust;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

use super::*;
use crate::AgentdConfig;

#[path = "native_terminal_owners_test_support.rs"]
mod native_owners;

struct Fixture {
    _directory: tempfile::TempDir,
    config: AgentdConfig,
    path: PathBuf,
    descriptor: Value,
    frontier: LedgerWitnessFrontier,
    records: Vec<LedgerRecord>,
}

impl Fixture {
    fn new() -> anyhow::Result<Self> {
        let directory = tempfile::tempdir()?;
        let root = directory.path().canonicalize()?;
        let fleet_path = root.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000063")?;
        let record = registry.register(AgentManifest::new(
            agent_id.clone(),
            WorkspaceBinding::new(&workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(
            &agent_id,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        let config = AgentdConfig::load(
            fleet_path,
            agent_id.clone(),
            /*spawn_generation*/ 1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )?;
        let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        let digest = |value: &str| Digest32::of_bytes(value.as_bytes());
        let key = SigningKey::from_bytes(&[31; 32]);
        let root_key = SigningKey::from_bytes(&[93; 32]);
        let principal = AuthenticatedPrincipalV1 {
            principal_id: StableId::new("test-generator")?,
            credential_chain_digest: digest("test-credential"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            scope_digest: digest("test-scope"),
            authority_epoch: 1,
            authenticated_at: now - 1_000,
            expires_at: now + 600_000,
        };
        let trust_root = LearningTrustRootV1 {
            root_id: StableId::new("test-root")?,
            scope_digest: principal.scope_digest,
            verifying_key: root_key.verifying_key().to_bytes(),
            valid_from: now - 10_000,
            expires_at: now + 1_200_000,
            revoked_at: None,
        };
        let mut signed = SignedLearningTrustDistributionV1 {
            distribution: LearningTrustDistributionV1 {
                distribution_id: StableId::new("test-distribution")?,
                generation: 1,
                effective_at: now - 500,
                trust: LearningEvidenceTrustV1 {
                    scope_digest: principal.scope_digest,
                    objective_digest: digest("test-objective"),
                    authority_epoch: 1,
                    signers: vec![TrustedLearningSignerV1 {
                        principal: principal.clone(),
                        controller_id: StableId::new("test-controller")?,
                        verifying_key: key.verifying_key().to_bytes(),
                        roles: vec![LearningEvidenceRoleV1::Generator],
                        revoked_at: None,
                    }],
                },
            },
            root_id: trust_root.root_id.clone(),
            issued_at: now - 600,
            expires_at: now + 600_000,
            signature: [0; 64],
        };
        signed.signature = root_key.sign(&signed.signing_bytes()?).to_bytes();
        let active =
            activate_learning_trust(&trust_root, signed.clone(), /*previous*/ None, now)?;
        let distribution_digest = active.distribution_digest();
        let trust_digest = active.verifier().trust_digest();
        let ledger_path = root.join("learning.ledger");
        let witness_path = root.join("learning.witness");
        let create = |path: &Path| {
            OpenOptions::new()
                .create_new(true)
                .read(true)
                .write(true)
                .open(path)
        };
        let binding = digest("test-ledger-binding");
        let ledger =
            DurableLedger::create(create(&ledger_path)?, binding, /*max_records*/ 64)?;
        let witness = LedgerWitnessStore::create(create(&witness_path)?, binding)?;
        let parent = open_parent(&ledger_path)?;
        let mut writer = LedgerWriter::from_durable(ledger, witness, active, &parent, &parent)?;
        let mut request =
            native_owners::decision("bootstrap-recovery").map_err(anyhow::Error::from_boxed)?;
        request.objective_digest = digest("test-objective");
        request.completeness.generator_id = principal.principal_id.clone();
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: StableId::new("bootstrap-decision-evidence")?,
            principal_id: principal.principal_id.clone(),
            role: LearningEvidenceRoleV1::Generator,
            trust_digest,
            scope_digest: principal.scope_digest,
            objective_digest: request.objective_digest,
            authority_epoch: principal.authority_epoch,
            issued_at: now,
            expires_at: now + 30_000,
            payload_digest: Digest32::of_bytes(&decision_signing_payload_v2(&request)?),
            signature: [0; 64],
        };
        evidence.signature = key.sign(&evidence.signing_bytes()).to_bytes();
        let predecessor = writer.snapshot()?.head_digest;
        writer.append_decision(predecessor, request, &evidence, now)?;
        let frontier = writer.witness_frontier()?;
        let records = writer.records()?;
        assert_eq!(frontier.anchor.sequence, 1);
        assert_eq!(records.len(), 1);
        drop(writer);
        let descriptor = json!({
            "schema": SCHEMA,
            "agent_id": agent_id.as_str(),
            "spawn_generation": 1,
            "trust": {
                "required_distribution_digest": distribution_digest.to_string(),
                "root": {
                    "root_id": trust_root.root_id.as_str(),
                    "scope_digest": trust_root.scope_digest.to_string(),
                    "verifying_key_hex": hex(&trust_root.verifying_key),
                    "valid_from": trust_root.valid_from,
                    "expires_at": trust_root.expires_at,
                    "revoked_at": null
                },
                "distribution": {
                    "distribution_id": signed.distribution.distribution_id.as_str(),
                    "generation": 1,
                    "effective_at": signed.distribution.effective_at,
                    "scope_digest": principal.scope_digest.to_string(),
                    "objective_digest": digest("test-objective").to_string(),
                    "authority_epoch": 1,
                    "root_id": signed.root_id.as_str(),
                    "issued_at": signed.issued_at,
                    "expires_at": signed.expires_at,
                    "signature_hex": hex(&signed.signature),
                    "signers": [{
                        "principal_id": principal.principal_id.as_str(),
                        "credential_chain_digest": principal.credential_chain_digest.to_string(),
                        "signing_key_digest": principal.signing_key_digest.to_string(),
                        "scope_digest": principal.scope_digest.to_string(),
                        "authority_epoch": 1,
                        "authenticated_at": principal.authenticated_at,
                        "expires_at": principal.expires_at,
                        "controller_id": "test-controller",
                        "verifying_key_hex": hex(&key.verifying_key().to_bytes()),
                        "roles": ["generator"],
                        "revoked_at": null
                    }]
                }
            },
            "pins": {
                "policy_profile_digest": digest("profile").to_string(),
                "policy_digest": digest("policy").to_string(),
                "policy_generation": 1,
                "objective_class_digest": digest("objective-class").to_string(),
                "model_artifact_digest": digest("model").to_string(),
                "scorer_contract_digest": digest("scorer").to_string(),
                "calibration_artifact_digest": digest("calibration").to_string(),
                "ood_artifact_digest": digest("ood").to_string(),
                "risk_rule_digest": digest("risk").to_string(),
                "rng_owner_digest": null
            },
            "ledger_path": ledger_path,
            "witness_path": witness_path,
            "ledger_binding": binding.to_string(),
            "max_records": 64,
            "required_frontier": {
                "sequence": frontier.anchor.sequence,
                "chain_digest": frontier.anchor.chain_digest.to_string(),
                "sealed": frontier.sealed
            }
        });
        Ok(Self {
            _directory: directory,
            config,
            path: root.join("bootstrap.json"),
            descriptor,
            frontier,
            records,
        })
    }

    fn write(&self) -> anyhow::Result<Digest32> {
        let bytes = serde_json::to_vec(&self.descriptor)?;
        std::fs::write(&self.path, &bytes)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

#[test]
fn reopens_real_files_and_shares_one_writer_with_the_product_host() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let expected = fixture.write()?;
    for _ in 0..2 {
        let bootstrap = load_intuition_policy_process_bootstrap_v1(
            &fixture.path,
            expected,
            fixture.config.identity(),
        )?;
        let (host, learning) = bootstrap.into_parts();
        assert!(host.is_product_ready());
        host.require_learning_sink(&learning)?;
        assert_eq!(
            learning.with_writer(|writer| writer.witness_frontier())??,
            fixture.frontier
        );
        assert_eq!(
            learning.with_writer(|writer| writer.records())??,
            fixture.records
        );
        drop(host);
        drop(learning);
    }
    let bootstrap = load_intuition_policy_process_bootstrap_v1(
        &fixture.path,
        expected,
        fixture.config.identity(),
    )?;
    let configured = fixture
        .config
        .with_intuition_policy_host(bootstrap.into_host())?;
    assert!(configured.intuition_policy_host().is_some());
    Ok(())
}

#[test]
fn missing_witness_does_not_create_replacement_history() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let expected = fixture.write()?;
    let witness = PathBuf::from(fixture.descriptor["witness_path"].as_str().unwrap());
    let ledger = PathBuf::from(fixture.descriptor["ledger_path"].as_str().unwrap());
    let before = std::fs::read(&ledger)?;
    std::fs::remove_file(&witness)?;
    assert!(
        load_intuition_policy_process_bootstrap_v1(
            &fixture.path,
            expected,
            fixture.config.identity()
        )
        .is_err()
    );
    assert!(!witness.exists());
    assert_eq!(std::fs::read(&ledger)?, before);
    Ok(())
}

#[test]
fn host_frontier_and_generation_are_required_on_reopen() -> anyhow::Result<()> {
    let mut fixture = Fixture::new()?;
    fixture.descriptor["required_frontier"]["sequence"] =
        json!(fixture.frontier.anchor.sequence + 1);
    let expected = fixture.write()?;
    assert!(
        load_intuition_policy_process_bootstrap_v1(
            &fixture.path,
            expected,
            fixture.config.identity()
        )
        .is_err()
    );
    fixture.descriptor["required_frontier"]["sequence"] = json!(fixture.frontier.anchor.sequence);
    fixture.descriptor["spawn_generation"] = json!(2);
    let expected = fixture.write()?;
    assert!(matches!(
        load_intuition_policy_process_bootstrap_v1(
            &fixture.path,
            expected,
            fixture.config.identity()
        ),
        Err(AgentdError::GenerationFenced(_))
    ));
    Ok(())
}

#[test]
fn descriptor_and_owner_paths_are_pinned() -> anyhow::Result<()> {
    let mut fixture = Fixture::new()?;
    let expected = fixture.write()?;
    fixture.descriptor["max_records"] = json!(128);
    fixture.write()?;
    assert!(
        load_intuition_policy_process_bootstrap_v1(
            &fixture.path,
            expected,
            fixture.config.identity()
        )
        .is_err()
    );
    fixture.descriptor["witness_path"] = fixture.descriptor["ledger_path"].clone();
    let expected = fixture.write()?;
    assert!(
        load_intuition_policy_process_bootstrap_v1(
            &fixture.path,
            expected,
            fixture.config.identity()
        )
        .is_err()
    );
    Ok(())
}

#[test]
fn invalid_product_pins_leave_existing_owner_files_unchanged() -> anyhow::Result<()> {
    let mut fixture = Fixture::new()?;
    let ledger = PathBuf::from(fixture.descriptor["ledger_path"].as_str().unwrap());
    let witness = PathBuf::from(fixture.descriptor["witness_path"].as_str().unwrap());
    // Native recovery may repair an incomplete final frame. Invalid product
    // configuration must be refused before either owner can perform that work.
    use std::io::Write;
    OpenOptions::new()
        .append(true)
        .open(&witness)?
        .write_all(b"partial")?;
    let before = [std::fs::read(&ledger)?, std::fs::read(&witness)?];
    fixture.descriptor["pins"]["policy_digest"] = json!(Digest32::ZERO.to_string());
    let expected = fixture.write()?;
    assert!(
        load_intuition_policy_process_bootstrap_v1(
            &fixture.path,
            expected,
            fixture.config.identity()
        )
        .is_err()
    );
    assert_eq!([std::fs::read(&ledger)?, std::fs::read(&witness)?], before);
    Ok(())
}
