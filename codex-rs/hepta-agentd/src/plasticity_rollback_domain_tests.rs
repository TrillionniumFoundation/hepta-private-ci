#![cfg(test)]

use std::collections::BTreeMap;
use std::fs::File;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;

use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;

use super::Digest32;
use super::PlasticityRollbackDomainReceiptV1;
use super::verify_plasticity_rollback_domain_profile_v1;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn descriptor_value(root: &Path) -> serde_json::Value {
    let digest = Digest32::of_bytes(b"process iteration scope").to_string();
    let principal = json!({
        "principal_id": "owner:process", "credential_chain_digest": digest,
        "signing_key_digest": digest, "scope_digest": digest,
        "authority_epoch": 1, "authenticated_at": 1, "expires_at": 100
    });
    let mut value = json!({
        "schema": "hepta.agentd.plasticity-bootstrap.v1",
        "agent_id": "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12",
        "spawn_generation": 1, "queue_capacity": 8, "objective_digest": digest,
        "artifacts": {
            "path": root.join("artifacts"), "observed_at": 2, "expires_at": 100,
            "update_rule_artifact_id": "artifact:update", "mutation_policy_artifact_id": "artifact:mutation",
            "broadcast_artifact_id": "artifact:broadcast",
            "receipt": {"binding": digest, "head_digest": digest, "file_digest": digest,
                        "records": 1, "encoded_bytes": 1}
        },
        "ledger": {"path": root.join("ledger"), "binding": digest, "max_records": 32,
                   "anchor_sequence": 1, "anchor_chain_digest": digest},
        "dataset": {
            "snapshot": {"snapshot_id": "snapshot:process", "ledger_head_digest": digest,
                         "objective_digest": digest, "eligible_frontier": 1, "outcome_watermark": 1,
                         "source_record_digests": [digest], "pending_outcomes": 0,
                         "censored_outcomes": 0, "dataset_digest": digest},
            "producer": principal, "correction_cut_digest": digest, "revocation_cut_digest": digest,
            "inclusion_policy_digest": digest
        },
        "ndu": {"journal_path": root.join("ndu"), "subject_digest": digest,
                "owner_id": "owner:ndu", "modulator_values_raw_q32": []},
        "neuron": {
            "journal_path": root.join("neuron"), "owner_id": "owner:neuron", "scope_digest": digest,
            "objective_digest": digest, "max_records": 16, "anchor_sequence": 0,
            "anchor_checkpoint_digest": digest,
            "config": {"model_digest": digest, "normalization_digest": digest, "generation": 1,
                       "width": 1, "top_k": 1, "temporal_decay_q24": 0, "inhibition_gain_q24": 0,
                       "inhibition": [], "activity_decay_q24": 0, "target_activity_q24": 0,
                       "threshold_rate_q24": 0, "threshold_min_q24": 0, "threshold_max_q24": 0,
                       "eligibility_decay_q24": 0}
        },
        "signal_bindings": [],
        "trust": {"scope_digest": digest, "objective_digest": digest, "authority_epoch": 1, "signers": []},
        "owner_policy": {
            "dataset_owner_id": "owner:dataset", "update_rule_owner_id": "owner:update",
            "modulator_owner_id": "owner:ndu", "modulator_broadcast_owner_id": "owner:broadcast",
            "eligibility_owner_id": "owner:neuron", "parameter_signal_owner_id": "owner:neuron",
            "mutation_policy_owner_id": "owner:mutation"
        },
        "parameter_registry": {"mode": "bootstrap_new", "registry_path": root.join("parameter"),
                               "anchor_path": root.join("parameter-anchor"), "scope_digest": digest,
                               "maximum_records": 32},
        "topology_registry": {"mode": "bootstrap_new", "registry_path": root.join("topology"),
                              "anchor_path": root.join("topology-anchor"), "scope_digest": digest,
                              "maximum_records": 32},
        "iteration_journal": {"mode": "bootstrap_new", "path": root.join("terminal"),
                              "scope_digest": digest, "writer_fence": 7, "maximum_records": 8}
    });
    value
        .as_object_mut()
        .expect("descriptor object")
        .remove("iteration_journal");
    value
}

struct Fixture {
    _temporary: tempfile::TempDir,
    root: PathBuf,
    descriptor: Value,
    paths: Vec<(String, PathBuf)>,
}

fn fixture() -> TestResult<Fixture> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().canonicalize()?;
    let roles = [
        ("artifact_registry", "artifacts"),
        ("learning_ledger", "ledger"),
        ("ndu_journal", "ndu"),
        ("neuron_journal", "neuron"),
        ("parameter_registry", "parameter"),
        ("parameter_anchor", "parameter-anchor"),
        ("topology_registry", "topology"),
        ("topology_anchor", "topology-anchor"),
    ];
    for (_, name) in &roles[..4] {
        std::fs::write(root.join(name), b"enrolled identity")?;
    }
    let paths = roles
        .into_iter()
        .map(|(role, name)| (role.to_string(), root.join(name)))
        .collect();
    let descriptor = descriptor_value(&root);
    Ok(Fixture {
        _temporary: temporary,
        root,
        descriptor,
        paths,
    })
}

fn enrolled_profile(fixture: &Fixture) -> TestResult<Value> {
    let mut paths = Vec::new();
    for (name, path) in &fixture.paths {
        let parent = path.parent().ok_or("parent")?;
        let metadata = File::open(parent)?.metadata()?;
        let device = match std::fs::metadata(path) {
            Ok(file) => file.dev(),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => metadata.dev(),
            Err(error) => return Err(error.into()),
        };
        let mut bytes = b"hepta.agentd.plasticity-mount-identity.v1\0".to_vec();
        bytes.extend_from_slice(&metadata.dev().to_be_bytes());
        bytes.extend_from_slice(&metadata.ino().to_be_bytes());
        bytes.extend_from_slice(parent.as_os_str().as_encoded_bytes());
        // Distinct fixture labels model independently supplied host evidence;
        // these tests do not qualify real filesystem snapshot independence.
        paths.push(json!({
            "logical_name": name,
            "device_id": device,
            "mount_identity_digest": Digest32::of_bytes(&bytes).to_string(),
            "snapshot_identity_digest": Digest32::of_bytes(name.as_bytes()).to_string()
        }));
    }
    let descriptor_bytes = serde_json::to_vec(&fixture.descriptor)?;
    Ok(json!({
        "schema": "hepta.agentd.plasticity-rollback-domain.v1",
        "descriptor_digest": Digest32::of_bytes(&descriptor_bytes).to_string(),
        "paths": paths
    }))
}

fn verify(fixture: &Fixture, profile: &Value) -> TestResult<PlasticityRollbackDomainReceiptV1> {
    let descriptor_bytes = serde_json::to_vec(&fixture.descriptor)?;
    let profile_bytes = serde_json::to_vec(profile)?;
    let descriptor_path = fixture.root.join("descriptor.json");
    let profile_path = fixture.root.join("profile.json");
    std::fs::write(&descriptor_path, &descriptor_bytes)?;
    std::fs::write(&profile_path, &profile_bytes)?;
    Ok(verify_plasticity_rollback_domain_profile_v1(
        &descriptor_path,
        Digest32::of_bytes(&descriptor_bytes),
        &profile_path,
        Digest32::of_bytes(&profile_bytes),
    )?)
}

#[test]
fn exact_profile_binds_current_identities_without_initializing_missing_owners() -> TestResult {
    let fixture = fixture()?;
    let profile = enrolled_profile(&fixture)?;
    let first = verify(&fixture, &profile)?;
    let second = verify(&fixture, &profile)?;
    assert_eq!(first, second);
    assert_eq!(
        (
            first.parameter_domains_independent,
            first.topology_domains_independent
        ),
        (true, true)
    );
    let observed = first
        .paths
        .iter()
        .map(|path| (path.logical_name.as_str(), (path.exists, path.link_count)))
        .collect::<BTreeMap<_, _>>();
    let expected = [
        ("artifact_registry", (true, 1)),
        ("learning_ledger", (true, 1)),
        ("ndu_journal", (true, 1)),
        ("neuron_journal", (true, 1)),
        ("parameter_registry", (false, 0)),
        ("parameter_anchor", (false, 0)),
        ("topology_registry", (false, 0)),
        ("topology_anchor", (false, 0)),
    ]
    .into_iter()
    .collect::<BTreeMap<_, _>>();
    assert_eq!(observed, expected);
    for (_, path) in &fixture.paths[4..] {
        assert!(!path.exists());
    }
    Ok(())
}

#[test]
fn descriptor_profile_digests_and_schema_context_must_be_exact() -> TestResult {
    let fixture = fixture()?;
    let profile = enrolled_profile(&fixture)?;
    verify(&fixture, &profile)?;
    let descriptor_bytes = serde_json::to_vec(&fixture.descriptor)?;
    let profile_bytes = serde_json::to_vec(&profile)?;
    let descriptor_path = fixture.root.join("descriptor.json");
    let profile_path = fixture.root.join("profile.json");
    assert!(
        verify_plasticity_rollback_domain_profile_v1(
            &descriptor_path,
            Digest32::ZERO,
            &profile_path,
            Digest32::of_bytes(&profile_bytes),
        )
        .is_err()
    );
    assert!(
        verify_plasticity_rollback_domain_profile_v1(
            &descriptor_path,
            Digest32::of_bytes(&descriptor_bytes),
            &profile_path,
            Digest32::ZERO,
        )
        .is_err()
    );
    let mut changed = profile.clone();
    changed["schema"] = json!("other");
    assert!(verify(&fixture, &changed).is_err());
    let mut changed = profile;
    changed["descriptor_digest"] = json!(Digest32::of_bytes(b"other").to_string());
    assert!(verify(&fixture, &changed).is_err());
    Ok(())
}

#[test]
fn duplicate_missing_unexpected_and_unknown_profile_fields_are_rejected() -> TestResult {
    let fixture = fixture()?;
    let profile = enrolled_profile(&fixture)?;
    let mut changed = profile.clone();
    changed["paths"][1] = changed["paths"][0].clone();
    assert!(verify(&fixture, &changed).is_err());
    let mut changed = profile.clone();
    changed["paths"].as_array_mut().ok_or("paths")?.pop();
    assert!(verify(&fixture, &changed).is_err());
    let mut changed = profile.clone();
    changed["paths"][0]["logical_name"] = json!("unexpected");
    assert!(verify(&fixture, &changed).is_err());
    let mut changed = profile;
    changed["unknown"] = json!(true);
    assert!(verify(&fixture, &changed).is_err());
    Ok(())
}

#[test]
fn observed_device_mount_and_nonzero_snapshot_are_required() -> TestResult {
    let fixture = fixture()?;
    let profile = enrolled_profile(&fixture)?;
    let mut changed = profile.clone();
    let device = changed["paths"][0]["device_id"].as_u64().ok_or("device")?;
    changed["paths"][0]["device_id"] = json!(device.wrapping_add(/*rhs*/ 1));
    assert!(verify(&fixture, &changed).is_err());
    let mut changed = profile.clone();
    changed["paths"][0]["mount_identity_digest"] =
        json!(Digest32::of_bytes(b"other mount").to_string());
    assert!(verify(&fixture, &changed).is_err());
    let mut changed = profile;
    changed["paths"][0]["snapshot_identity_digest"] = json!(Digest32::ZERO.to_string());
    assert!(verify(&fixture, &changed).is_err());
    Ok(())
}

#[test]
fn registry_and_anchor_cannot_claim_the_same_snapshot() -> TestResult {
    let fixture = fixture()?;
    let profile = enrolled_profile(&fixture)?;
    for (registry, anchor) in [(4, 5), (6, 7)] {
        let mut changed = profile.clone();
        changed["paths"][anchor]["snapshot_identity_digest"] =
            changed["paths"][registry]["snapshot_identity_digest"].clone();
        assert!(verify(&fixture, &changed).is_err());
    }
    Ok(())
}

#[test]
fn symbolic_and_hard_linked_inputs_are_rejected_without_touching_owner_files() -> TestResult {
    {
        let fixture = fixture()?;
        let source = fixture.root.join("artifacts");
        let target = fixture.root.join("artifact-target");
        std::fs::rename(&source, &target)?;
        std::os::unix::fs::symlink(&target, &source)?;
        let profile = enrolled_profile(&fixture)?;
        assert!(verify(&fixture, &profile).is_err());
        assert_eq!(std::fs::read(&target)?, b"enrolled identity");
        assert!(!fixture.root.join("parameter").exists());
    }
    {
        let fixture = fixture()?;
        let source = fixture.root.join("artifacts");
        let alias = fixture.root.join("artifact-alias");
        std::fs::hard_link(&source, &alias)?;
        let profile = enrolled_profile(&fixture)?;
        assert!(verify(&fixture, &profile).is_err());
        assert_eq!(std::fs::read(&source)?, b"enrolled identity");
        assert!(!fixture.root.join("parameter").exists());
    }
    Ok(())
}

#[test]
fn required_and_resumed_paths_must_already_exist() -> TestResult {
    let mut fixture = fixture()?;
    let profile = enrolled_profile(&fixture)?;
    assert!(verify(&fixture, &profile).is_ok());
    for mode in ["resume_unacknowledged", "reopen_anchored"] {
        fixture.descriptor["parameter_registry"]["mode"] = json!(mode);
        let profile = enrolled_profile(&fixture)?;
        assert!(verify(&fixture, &profile).is_err());
    }
    std::fs::write(
        fixture.root.join("parameter"),
        b"enrolled registry identity",
    )?;
    std::fs::write(
        fixture.root.join("parameter-anchor"),
        b"enrolled anchor identity",
    )?;
    let profile = enrolled_profile(&fixture)?;
    // This read-only receipt checks identities. The real owner still validates
    // the native registry and anchor records before any runtime is returned.
    assert!(verify(&fixture, &profile).is_ok());
    std::fs::remove_file(fixture.root.join("ledger"))?;
    let profile = enrolled_profile(&fixture)?;
    assert!(verify(&fixture, &profile).is_err());
    Ok(())
}

#[test]
fn current_segment_chain_and_optional_terminal_are_fully_covered() -> TestResult {
    let mut fixture = fixture()?;
    let first = fixture.root.join("neuron");
    let second = fixture.root.join("neuron-second");
    let terminal = fixture.root.join("terminal");
    std::fs::write(&second, b"enrolled segment identity")?;
    let neuron = fixture.descriptor["neuron"]
        .as_object_mut()
        .ok_or("neuron")?;
    neuron.remove("journal_path");
    neuron.remove("max_records");
    neuron.insert(
        "segment_chain".to_string(),
        json!([
            {"journal_path": first, "max_records": 16},
            {"journal_path": second, "max_records": 16}
        ]),
    );
    fixture.descriptor["iteration_journal"] = json!({
        "mode": "bootstrap_new", "path": terminal,
        "scope_digest": Digest32::of_bytes(b"terminal scope").to_string(),
        "writer_fence": 7, "maximum_records": 8
    });
    fixture.paths.retain(|(name, _)| name != "neuron_journal");
    fixture.paths.push(("neuron_journal:0".to_string(), first));
    fixture.paths.push(("neuron_journal:1".to_string(), second));
    fixture
        .paths
        .push(("iteration_journal".to_string(), terminal.clone()));
    let profile = enrolled_profile(&fixture)?;
    let receipt = verify(&fixture, &profile)?;
    assert_eq!(receipt.paths.len(), 10);
    let chain = receipt
        .paths
        .iter()
        .filter(|path| path.logical_name.starts_with("neuron_journal:"))
        .map(|path| path.logical_name.as_str())
        .collect::<Vec<_>>();
    assert_eq!(chain, ["neuron_journal:0", "neuron_journal:1"]);
    assert!(!terminal.exists());

    let mut missing = profile.clone();
    missing["paths"]
        .as_array_mut()
        .ok_or("paths")?
        .retain(|path| path["logical_name"].as_str() != Some("neuron_journal:1"));
    assert!(verify(&fixture, &missing).is_err());

    fixture.descriptor["iteration_journal"]["mode"] = json!("reopen");
    let profile = enrolled_profile(&fixture)?;
    assert!(verify(&fixture, &profile).is_err());
    std::fs::write(&terminal, b"enrolled terminal identity")?;
    let profile = enrolled_profile(&fixture)?;
    assert!(verify(&fixture, &profile).is_ok());
    Ok(())
}

#[test]
fn oversized_profile_is_rejected_before_json_parse() -> TestResult {
    let fixture = fixture()?;
    let descriptor_bytes = serde_json::to_vec(&fixture.descriptor)?;
    let profile_bytes = vec![b' '; 262_145];
    let descriptor_path = fixture.root.join("descriptor.json");
    let profile_path = fixture.root.join("profile.json");
    std::fs::write(&descriptor_path, &descriptor_bytes)?;
    std::fs::write(&profile_path, &profile_bytes)?;
    let error = verify_plasticity_rollback_domain_profile_v1(
        &descriptor_path,
        Digest32::of_bytes(&descriptor_bytes),
        &profile_path,
        Digest32::of_bytes(&profile_bytes),
    )
    .expect_err("oversized profile");
    assert!(
        error
            .to_string()
            .contains("size is outside the allowed bound")
    );
    Ok(())
}

#[test]
fn absent_registry_and_anchor_must_have_distinct_paths() -> TestResult {
    let mut fixture = fixture()?;
    let registry = fixture.root.join("parameter");
    fixture.descriptor["parameter_registry"]["anchor_path"] = json!(registry);
    fixture
        .paths
        .iter_mut()
        .find(|(name, _)| name == "parameter_anchor")
        .ok_or("parameter anchor")?
        .1 = registry.clone();
    let profile = enrolled_profile(&fixture)?;
    assert!(verify(&fixture, &profile).is_err());
    assert!(!registry.exists());
    Ok(())
}
