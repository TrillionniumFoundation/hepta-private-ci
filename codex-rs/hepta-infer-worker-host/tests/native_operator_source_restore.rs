#![cfg(unix)]
//! Real cold CLI source restoration after native capture/fit; synthetic provider.
//! Grants remain exact original policies. No adoption or utility claim.

use pretty_assertions::assert_eq;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::CellHeadMemoryReplayTargetV1;
use codex_hepta_agentd::HostCurrentCutMemoryErrorV1;
use codex_hepta_agentd::descriptive_calibrated_request_bytes_v1;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_neuron::CellHeadSourceSetTrainingColdRouteV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use core_test_support::responses;
use serde_json::Value;
use serde_json::json;
use tokio::process::Command;
use tokio::time::timeout;

#[path = "support/operator_training_fixture.rs"]
mod fixture;
#[path = "../src/operator_action_sample.rs"]
mod operator_action_sample;
#[path = "../src/operator_private_storage.rs"]
mod operator_private_storage;
#[path = "../src/operator_runtime_config.rs"]
mod operator_runtime_config;
#[path = "../src/operator_runtime_owners.rs"]
mod operator_runtime_owners;
use operator_action_sample::OperatorResult;
use operator_private_storage::PrivateOperatorDirectoryV1;
use operator_runtime_config::OperatorConfigV1;
use operator_runtime_owners::OperatorLearningOwnersV1;
use operator_runtime_owners::new_operator_parent;
use operator_runtime_owners::reopen_operator_clock;

fn binary(name: &str) -> OperatorResult<PathBuf> {
    if name == "codex"
        && let Some(path) = std::env::var_os("HEPTA_COGNITIVE_TEST_CODEX_EXE")
    {
        return Ok(path.into());
    }
    if name == "codex" && codex_utils_cargo_bin::runfiles_available() {
        return Ok(codex_utils_cargo_bin::resolve_bazel_runfile(
            Some("codex-rs/cli"),
            Path::new("codex"),
        )?);
    }
    Ok(codex_utils_cargo_bin::cargo_bin(name)?)
}

async fn invoke(
    executable: &Path,
    flag: &str,
    path: &Path,
) -> OperatorResult<std::process::Output> {
    Ok(timeout(
        Duration::from_secs(120),
        Command::new(executable)
            .arg(flag)
            .arg(path)
            .kill_on_drop(true)
            .output(),
    )
    .await??)
}

fn configuration(
    host: &CognitiveTestHost,
    health: &codex_hepta_agentd::HealthSnapshot,
    root: &Path,
    scope: &str,
    utilities: &[i64],
) -> OperatorResult<Value> {
    let profile = fixture::profile_spec()?;
    let candidates = fixture::options()?
        .map(|option| json!({"id":option.candidate_id.as_str(),"meaning":option.meaning}));
    let tasks = utilities.iter().enumerate().map(|(index, value)| -> OperatorResult<Value> {
        Ok(json!({"split":if index < utilities.len()-1 {"training"} else {"retention"},
            "task_context":format!("Original authored route scenario {index}: use the frozen supplied utilities. It is a synthetic qualification task, not measured usefulness."),
            "request_canonical_json":String::from_utf8(descriptive_calibrated_request_bytes_v1(&fixture::request(index, *value)?)?)?}))
    }).collect::<OperatorResult<Vec<_>>>()?;
    Ok(
        json!({"schema":"hepta.operator.self-imitation.local.v1", "trust_profile":"single-user-host-os-and-retained-custody-v1",
        "input_origin":"operator-authored-structured-input-v1", "control_id":"one-qualification-operator", "run_id":format!("binary-{scope}"),
        "agent_id":host.agent_id().as_str(), "generation":1, "agentd_socket":host.control_socket(),
        "expected_runtime_home":health.home_root, "workspace":health.workspace,
        "model":fixture::MODEL, "model_provider":"cognitive_worker_race", "timeout_seconds":20,
        "run_root":root.join(format!("data-{scope}")), "custody_root":root.join(format!("custody-{scope}")),
        "cell_id":format!("cell-{scope}"), "ordered_candidates":candidates, "instruction":fixture::INSTRUCTION,
        "score_semantics":fixture::SCORE_SEMANTICS, "profile":{
            "policy_digest":profile.policy_digest.to_string(), "policy_generation":profile.policy_generation,
            "objective_class_digest":profile.objective_class_digest.to_string(),
            "maximum_in_domain_ood_score_raw":profile.maximum_in_domain_ood_score.raw(),
            "utility_lower_raw":profile.utility_lower.raw(), "utility_upper_raw":profile.utility_upper.raw()}, "tasks":tasks}),
    )
}

async fn check_restore(
    executable: &Path,
    root: &Path,
    config: &Value,
    original_config: &[u8],
    candidate: &[u8],
    name: &str,
    expected: bool,
) -> OperatorResult<Option<Value>> {
    let mut request = json!({
        "schema":"hepta.operator.current-source-restore.v1",
        "original_run_root":config["run_root"],
        "output_root":root.join(format!("restore-{name}")),
        "expected_original_config_sha256":Digest32::of_bytes(original_config).to_string(),
        "expected_candidate_sha256":Digest32::of_bytes(candidate).to_string()
    });
    if name == "wrong-config-pin" {
        request["expected_original_config_sha256"] =
            json!(Digest32::of_bytes(b"other-config").to_string());
    }
    if name == "wrong-candidate-pin" {
        request["expected_candidate_sha256"] =
            json!(Digest32::of_bytes(b"other-candidate").to_string());
    }
    let path = root.join(format!("request-{name}.json"));
    fixture::persist(&path, &serde_json::to_vec(&request)?)?;
    let result = invoke(executable, "--verify-current-source", &path).await?;
    fixture::persist(&root.join(format!("{name}.stdout")), &result.stdout)?;
    fixture::persist(&root.join(format!("{name}.stderr")), &result.stderr)?;
    assert_eq!(result.status.success(), expected, "restore case {name}");
    let report = root.join(format!("restore-{name}/result.json"));
    if expected {
        let value: Value = serde_json::from_slice(&result.stdout)?;
        assert_eq!(value["status"], "original_source_current_at_boundary");
        assert_eq!(value["registry_frontier_unchanged"], true);
        assert_eq!(value["memory_current_anchor_unchanged"], true);
        assert_eq!(value["grant_issued_or_renewed"], false);
        assert_eq!(value["training_calls"], 0);
        assert_eq!(value["current_parent_artifact_verified"], false);
        return Ok(Some(value));
    }
    if report.exists() {
        return Ok(Some(
            serde_json::from_slice::<Value>(&fs::read(report)?)?["result"].clone(),
        ));
    }
    Ok(None)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cold_operator_restores_original_policies_and_refuses_missing_or_revoked_owners()
-> OperatorResult<()> {
    let temporary = fixture::private_tempdir()?;
    fs::set_permissions(temporary.path(), fs::Permissions::from_mode(0o700))?;
    let runtime = temporary.path().canonicalize()?;
    let root = if let Some(path) = std::env::var_os("HEPTA_OPERATOR_RESTORE_TEST_ARTIFACT_ROOT") {
        let path = PathBuf::from(path);
        fixture::private_directory(&path)?;
        path.canonicalize()?
    } else {
        runtime.clone()
    };
    let utilities = [-7, -3, 3, 7, -5, 5];
    let provider = responses::start_mock_server().await;
    let calls = responses::mount_sse_sequence(
        &provider,
        utilities
            .iter()
            .enumerate()
            .map(|(index, value)| {
                fixture::response(
                    index,
                    if *value < 0 {
                        "{\"action_id\":\"route:b\"}"
                    } else {
                        "{\"action_id\":\"route:a\"}"
                    },
                )
            })
            .collect(),
    )
    .await;
    let host = CognitiveTestHost::start(
        runtime.join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2f45")?,
        fixture::MODEL,
        &format!("{}/v1", provider.uri()),
        &binary("codex")?,
    )
    .await?;
    let result: OperatorResult<()> = async {
        let health = AgentdClient::new(host.control_socket().into(),host.agent_id().clone(),1)?
            .health().await?;
        let executable = binary("hepta-operator-self-imitation")?;
        let config = configuration(&host,&health,&root,"cold-restore",&utilities)?;
        let config_bytes = serde_json::to_vec(&config)?;
        let config_path = root.join("original-operator-config.json");
        fixture::persist(&config_path,&config_bytes)?;
        let first = invoke(&executable,"--config",&config_path).await?;
        fixture::persist(&root.join("native-training.stdout"),&first.stdout)?;
        fixture::persist(&root.join("native-training.stderr"),&first.stderr)?;
        assert!(first.status.success(),"original native operator run");
        assert_eq!(calls.requests().len(),utilities.len());
        let data = PathBuf::from(config["run_root"].as_str().ok_or("data root")?);
        let custody = PathBuf::from(config["custody_root"].as_str().ok_or("custody root")?);
        let candidate = fs::read(data.join("candidate-artifact.json"))?;
        let registry = data.join("registry-state/authority-leases.json");
        let original_registry = fs::read(&registry)?;
        let original_journal = fs::read(data.join("training.journal"))?;
        let original_witness = fs::read(custody.join("training.witness"))?;
        // Each invocation is a distinct process after the original runtime exited.
        for name in ["cold-first","cold-second"] {
            check_restore(&executable,&root,&config,&config_bytes,&candidate,name,true).await?;
        }
        for name in ["wrong-config-pin","wrong-candidate-pin"] {
            check_restore(&executable,&root,&config,&config_bytes,&candidate,name,false).await?;
        }
        // Withhold the actual external cut; no empty-store or retained-JSON fallback.
        let cut = custody.join("memory-cut/authority-frontier.v1");
        let withheld = custody.join("memory-cut/withheld-original");
        fs::rename(&cut,&withheld)?;
        let refused = check_restore(&executable,&root,&config,&config_bytes,&candidate,"missing-current-cut",false).await;
        let recreated = cut.exists();
        fs::rename(&withheld,&cut)?;
        refused?;
        assert!(!recreated,"restore must not initialize a replacement current cut");
        let withheld_registry = data.join("registry-state/withheld-original.json");
        fs::rename(&registry,&withheld_registry)?;
        let refused = check_restore(&executable,&root,&config,&config_bytes,&candidate,"missing-registry",false).await;
        let recreated = registry.exists();
        fs::rename(&withheld_registry,&registry)?;
        refused?;
        assert!(!recreated,"restore must not initialize an empty authority registry");
        check_restore(&executable,&root,&config,&config_bytes,&candidate,"cold-after-refusals",true).await?;

        // Use the actual source administrator to revoke one original policy.
        let decoded: OperatorConfigV1 = serde_json::from_slice(&config_bytes)?;
        let actual_data = PrivateOperatorDirectoryV1::open_existing(&data)?;
        let actual_custody = PrivateOperatorDirectoryV1::open_existing(&custody)?;
        let clock = reopen_operator_clock(&decoded,&actual_custody)?;
        let (parent,binding,_) = new_operator_parent(&decoded)?;
        let scope = CellScopeV1 { agent_id:StableId::new(&decoded.agent_id)?,
            cell_id:StableId::new(&decoded.cell_id)?, run_id:StableId::new(&decoded.run_id)?,
            principal_digest:Digest32::of_bytes(decoded.control_id.as_bytes()) };
        let target = CellHeadMemoryReplayTargetV1::new(&parent,&binding,&scope)?;
        let owners = OperatorLearningOwnersV1::open_existing(
            &decoded,&actual_data,&actual_custody,clock,&parent,&binding,&scope,
        ).await?;
        let route = CellHeadSourceSetTrainingColdRouteV1::from_bytes(
            &fs::read(data.join("original-route.json"))?,
        )?;
        let policy_ids = route.owners.sources.iter()
            .map(|source|Sha256Digest::parse(source.authorization_id.as_str()))
            .collect::<Result<Vec<_>,_>>()?;
        let uses = owners.memory.read_current_replay_uses(&owners.consumer,&target,&policy_ids).await?;
        owners.memory.revoke_shared_experience(&owners.access,&uses[0]).await?;
        let actual_denial = owners.memory.read_current_replay_uses(
            &owners.consumer,&target,&policy_ids,
        ).await;
        assert!(matches!(actual_denial,
            Err(HostCurrentCutMemoryErrorV1::Memory(CognitiveStoreError::AccessDenied(ref message)))
                if message == "shared use unavailable"
        ), "the actual revoked policy must fail in the original Memory permission check");
        owners.close().await;
        let refusal = check_restore(&executable,&root,&config,&config_bytes,&candidate,"revoked-source",false)
            .await?.ok_or("revocation report missing")?;
        let error = refusal["error"].as_str().ok_or("revocation diagnostic")?;
        assert_eq!(error,"cognitive scope denied: shared use unavailable");
        assert_eq!(refusal["grant_issued_or_renewed"],false);
        assert_eq!(fs::read(&registry)?,original_registry,"no new or renewed owner/model lease");
        assert_eq!(fs::read(data.join("training.journal"))?,original_journal);
        assert_eq!(fs::read(custody.join("training.witness"))?,original_witness);
        assert_eq!(calls.requests().len(),utilities.len(),"restoration must not call the provider");
        fixture::persist(&root.join("summary.json"),&serde_json::to_vec(&json!({
            "status":"passed","provider_calls":utilities.len(),"authorized_native_fits":1,
            "cold_successes":3,"pin_refusals":2,"missing_owner_refusals":2,
            "actual_policy_revocation_refusals":1,"original_registry_and_journal_unchanged":true,
            "original_source_now_revoked":true,"automatic_retry":false,
            "artifact_current_parent_verified":false,"candidate_adopted":false,"pouw":false
        }))?)?;
        Ok(())
    }.await;
    host.shutdown().await;
    result
}
