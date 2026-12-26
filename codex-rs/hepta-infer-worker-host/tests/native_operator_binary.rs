#![cfg(unix)]
//! Actual operator executable + native AppServer, using a synthetic provider.
//! Formal local issuer/current-cut owners are real; teacher utility is not.

use std::collections::BTreeSet;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::descriptive_calibrated_request_bytes_v1;
use codex_hepta_agentd::test_support::CognitiveTestHost;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use ed25519_dalek::Signature;
use ed25519_dalek::Verifier;
use ed25519_dalek::VerifyingKey;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use tokio::process::Command;
use tokio::time::timeout;

#[path = "support/operator_training_fixture.rs"]
mod fixture;
#[path = "../src/operator_action_sample.rs"]
mod operator_action_sample;
use operator_action_sample::OperatorResult;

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

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_operator_executable_uses_formal_owners_and_refuses_endpoint_replay_and_ambiguous_final()
-> OperatorResult<()> {
    let temporary = fixture::private_tempdir()?;
    fs::set_permissions(temporary.path(), fs::Permissions::from_mode(0o700))?;
    let runtime = temporary.path().canonicalize()?;
    let root = if let Some(path) = std::env::var_os("HEPTA_OPERATOR_BINARY_TEST_ARTIFACT_ROOT") {
        let path = PathBuf::from(path);
        fixture::private_directory(&path)?;
        path.canonicalize()?
    } else {
        runtime.clone()
    };
    let utilities = [-7, -3, 3, 7, -5, 5];
    let provider = responses::start_mock_server().await;
    let mut events = utilities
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
        .collect::<Vec<_>>();
    events.push(responses::sse(vec![
        responses::ev_response_created("ambiguous-response"),
        responses::ev_message_item_added("ambiguous-item", ""),
        responses::ev_output_text_delta("{\"action_id\":\"route:b\"}"),
        responses::ev_assistant_message("ambiguous-item", "{\"action_id\":\"route:b\"}"),
        responses::ev_completed("ambiguous-response"),
    ]));
    let calls = responses::mount_sse_sequence(&provider, events).await;
    let result: OperatorResult<()> = async {
        let host = CognitiveTestHost::start(
            runtime.join("h"),
            AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?,
            fixture::MODEL,
            &format!("{}/v1", provider.uri()),
            &binary("codex")?,
        )
        .await?;
        let health = AgentdClient::new(
            host.control_socket().into(),
            host.agent_id().clone(),
            /*spawn_generation*/ 1,
        )?
        .health()
        .await?;
        let executable = binary("hepta-operator-self-imitation")?;
        let fifo = root.join("explicit-config.fifo");
        assert!(
            std::process::Command::new("mkfifo")
                .arg(&fifo)
                .status()?
                .success()
        );
        fs::set_permissions(&fifo, fs::Permissions::from_mode(0o600))?;
        let invalid_file = timeout(
            Duration::from_secs(5),
            invoke(&executable, "--config", &fifo),
        )
        .await??;
        assert!(
            !invalid_file.status.success(),
            "a FIFO must refuse before a blocking config read"
        );
        assert!(calls.requests().is_empty());
        let duplicate = configuration(&host, &health, &root, "duplicate-input", &[-7, -7])?;
        let duplicate_path = root.join("duplicate-input-config.json");
        fixture::persist(&duplicate_path, &serde_json::to_vec(&duplicate)?)?;
        let duplicate_refusal = invoke(&executable, "--config", &duplicate_path).await?;
        assert!(!duplicate_refusal.status.success());
        let duplicate_result: Value =
            serde_json::from_slice(&fs::read(root.join("data-duplicate-input/result.json"))?)?;
        assert!(
            duplicate_result["result"]["error"]
                .as_str()
                .ok_or("duplicate refusal")?
                .contains("duplicate frozen Q24 input")
        );
        assert_eq!(duplicate_result["result"]["attempted_tasks"], 0);
        assert!(!root.join("custody-duplicate-input").exists());
        assert!(
            calls.requests().is_empty(),
            "duplicate Q24 inputs must refuse before teacher dispatch"
        );
        let oversized = configuration(
            &host,
            &health,
            &root,
            "issuance-capacity",
            &(-16..0).collect::<Vec<_>>(),
        )?;
        let oversized_path = root.join("oversized-config.json");
        fixture::persist(&oversized_path, &serde_json::to_vec(&oversized)?)?;
        let too_large = invoke(&executable, "--config", &oversized_path).await?;
        assert!(!too_large.status.success());
        let capacity: Value =
            serde_json::from_slice(&fs::read(root.join("data-issuance-capacity/result.json"))?)?;
        assert!(
            capacity["result"]["error"]
                .as_str()
                .ok_or("capacity refusal")?
                .contains("frontier record capacity")
        );
        assert_eq!(capacity["result"]["attempted_tasks"], 0);
        assert!(
            calls.requests().is_empty(),
            "whole batch capacity must be checked before any provider call"
        );
        let config = configuration(&host, &health, &root, "success", &utilities)?;
        let config_path = root.join("success-config.json");
        fixture::persist(&config_path, &serde_json::to_vec(&config)?)?;
        let validation = invoke(&executable, "--validate-config", &config_path).await?;
        assert!(validation.status.success());
        let validated: Value = serde_json::from_slice(&validation.stdout)?;
        assert_eq!(validated["distinct_q24_inputs"], 6);
        assert_eq!(validated["authority_created"], false);
        assert!(!root.join("data-success").exists());
        assert!(!root.join("custody-success").exists());
        assert!(calls.requests().is_empty());
        let first = invoke(&executable, "--config", &config_path).await?;
        fixture::persist(&root.join("success.stdout"), &first.stdout)?;
        fixture::persist(&root.join("success.stderr"), &first.stderr)?;
        if !first.status.success() {
            let detail =
                fs::read_to_string(root.join("data-success/result.json")).unwrap_or_default();
            return Err(format!("actual operator executable failed: {detail}").into());
        }
        let report: Value = serde_json::from_slice(&first.stdout)?;
        assert_eq!(report["status"], "completed");
        assert_eq!(report["attempted_tasks"], 6);
        assert_eq!(report["paired_tasks"], 6);
        assert_eq!(report["formal_local_final_use"], true);
        assert_eq!(report["memory_current_cut_reopened"], true);
        assert_eq!(report["candidate_adopted"], false);
        assert_eq!(report["pouw"], false);
        assert_eq!(calls.requests().len(), 6);
        let final_issuance: Value =
            serde_json::from_slice(&fs::read(root.join("data-success/issuance-after-05.json"))?)?;
        let public: [u8; 32] =
            serde_json::from_value(final_issuance["original_issuance"]["verifying_key"].clone())?;
        let key = VerifyingKey::from_bytes(&public)?;
        assert_ne!(
            public,
            ed25519_dalek::SigningKey::from_bytes(&[81; 32])
                .verifying_key()
                .to_bytes()
        );
        let mut nonces = BTreeSet::new();
        for index in 0..6 {
            let id = format!("operator-fixture-{index}");
            let issued = &final_issuance["original_issuance"]["attempts"][id];
            assert_eq!(issued["state"], "issued");
            let signed: SignedFinalUseGrant = serde_json::from_value(issued["signed"].clone())?;
            key.verify(
                &signed.grant.signing_bytes()?,
                &Signature::from_slice(&signed.signature)?,
            )?;
            assert!(nonces.insert(signed.grant.nonce));
            let captured: Value = serde_json::from_slice(&fs::read(
                root.join(format!("data-success/captured-{index:02}.json")),
            )?)?;
            assert_eq!(
                signed.grant.binding.payload_sha256,
                Digest32::of_bytes(
                    captured[1]
                        .as_str()
                        .ok_or("missing request payload")?
                        .as_bytes()
                )
                .into_array()
            );
        }
        let before = fs::read(root.join("data-success/result.json"))?;
        let inspect = invoke(&executable, "--inspect", &root.join("data-success")).await?;
        assert!(inspect.status.success());
        assert_eq!(
            serde_json::from_slice::<Value>(&inspect.stdout)?,
            serde_json::from_slice::<Value>(&before)?
        );
        let replay = invoke(&executable, "--config", &config_path).await?;
        assert!(!replay.status.success());
        assert_eq!(fs::read(root.join("data-success/result.json"))?, before);
        assert_eq!(calls.requests().len(), 6);
        let mut endpoint = configuration(&host, &health, &root, "wrong-endpoint", &utilities[..2])?;
        endpoint["model_provider"] = json!("different-provider");
        let endpoint_path = root.join("wrong-endpoint-config.json");
        fixture::persist(&endpoint_path, &serde_json::to_vec(&endpoint)?)?;
        let refused = invoke(&executable, "--config", &endpoint_path).await?;
        assert!(!refused.status.success());
        assert_eq!(
            calls.requests().len(),
            6,
            "typed endpoint mismatch must precede provider dispatch"
        );
        let refused_issuance_bytes =
            fs::read(root.join("data-wrong-endpoint/issuance-after-00.json")).map_err(|error| {
                let detail = fs::read_to_string(root.join("data-wrong-endpoint/result.json"))
                    .unwrap_or_default();
                format!(
                    "typed endpoint issuer gate was not reached: {error}; original result: {detail}"
                )
            })?;
        let refused_issuance: Value = serde_json::from_slice(&refused_issuance_bytes)?;
        assert!(
            refused_issuance["original_issuance"]["attempts"]
                .as_object()
                .ok_or("issuance map")?
                .is_empty()
        );
        let ambiguous = configuration(&host, &health, &root, "ambiguous-final", &utilities[..2])?;
        let ambiguous_path = root.join("ambiguous-config.json");
        fixture::persist(&ambiguous_path, &serde_json::to_vec(&ambiguous)?)?;
        let refused = invoke(&executable, "--config", &ambiguous_path).await?;
        assert!(!refused.status.success());
        assert_eq!(calls.requests().len(), 7);
        let refusal: Value =
            serde_json::from_slice(&fs::read(root.join("data-ambiguous-final/result.json"))?)?;
        assert_eq!(refusal["result"]["attempted_tasks"], 1);
        assert_eq!(refusal["result"]["paired_tasks"], 0);
        assert_eq!(refusal["result"]["not_attempted_tasks"], 1);
        assert!(root.join("data-ambiguous-final/captured-00.json").is_file());
        assert!(!root.join("data-ambiguous-final/training.journal").exists());
        assert!(
            !root
                .join("data-ambiguous-final/candidate-artifact.json")
                .exists()
        );
        host.shutdown().await;
        Ok(())
    }
    .await;
    if let Err(error) = &result {
        eprintln!("operator binary qualification failed before mock teardown: {error}");
    }
    result
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_operator_failed_terminal_preserves_original_output_without_capture_or_retry()
-> OperatorResult<()> {
    let temporary = fixture::private_tempdir()?;
    fs::set_permissions(temporary.path(), fs::Permissions::from_mode(0o700))?;
    let runtime = temporary.path().canonicalize()?;
    let root = if let Some(path) = std::env::var_os("HEPTA_OPERATOR_FAILURE_TEST_ARTIFACT_ROOT") {
        let path = PathBuf::from(path);
        fixture::private_directory(&path)?;
        path.canonicalize()?
    } else {
        runtime.clone()
    };
    let provider = responses::start_mock_server().await;
    let calls = responses::mount_sse_once(
        &provider,
        responses::sse_failed(
            "synthetic-quota-failure",
            "insufficient_quota",
            "Synthetic provider quota refusal; no label was generated.",
        ),
    )
    .await;
    let host = CognitiveTestHost::start(
        runtime.join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2d23")?,
        fixture::MODEL,
        &format!("{}/v1", provider.uri()),
        &binary("codex")?,
    )
    .await?;
    let result: OperatorResult<()> = async {
        let health = AgentdClient::new(
            host.control_socket().into(),
            host.agent_id().clone(),
            /*spawn_generation*/ 1,
        )?
        .health()
        .await?;
        let executable = binary("hepta-operator-self-imitation")?;
        let config = configuration(&host, &health, &root, "provider-failure", &[-7, 7])?;
        let config_path = root.join("provider-failure-config.json");
        fixture::persist(&config_path, &serde_json::to_vec(&config)?)?;
        let first = invoke(&executable, "--config", &config_path).await?;
        fixture::persist(&root.join("provider-failure.stdout"), &first.stdout)?;
        fixture::persist(&root.join("provider-failure.stderr"), &first.stderr)?;
        assert!(!first.status.success());
        assert_eq!(calls.requests().len(), 1);
        let data = root.join("data-provider-failure");
        let original_bytes = fs::read(data.join("output-00.json"))?;
        let original: Value = serde_json::from_slice(&original_bytes)?;
        assert_eq!(original["terminal_observed"], true);
        assert_eq!(original["status"], "failed");
        assert!(
            original["stop_reason"]
                .as_str()
                .ok_or("missing original provider refusal")?
                .to_ascii_lowercase()
                .contains("quota")
        );
        let result_bytes = fs::read(data.join("result.json"))?;
        let report: Value = serde_json::from_slice(&result_bytes)?;
        let error = report["result"]["error"]
            .as_str()
            .ok_or("missing operator failure diagnostic")?;
        assert!(error.contains("actual native request did not succeed"));
        assert!(error.contains("output-00.json"));
        assert!(!error.contains("capture missing"));
        assert_eq!(report["result"]["attempted_tasks"], 1);
        assert_eq!(report["result"]["paired_tasks"], 0);
        assert_eq!(report["result"]["not_attempted_tasks"], 1);
        for name in [
            "captured-00.json",
            "final-item-00.json",
            "paired-00.json",
            "output-01.json",
            "training.journal",
            "candidate-artifact.json",
        ] {
            assert!(!data.join(name).exists(), "unexpected artifact: {name}");
        }
        let replay = invoke(&executable, "--config", &config_path).await?;
        assert!(!replay.status.success());
        assert_eq!(
            calls.requests().len(),
            1,
            "failed attempts must not be replayed"
        );
        assert_eq!(fs::read(data.join("output-00.json"))?, original_bytes);
        assert_eq!(fs::read(data.join("result.json"))?, result_bytes);
        Ok(())
    }
    .await;
    host.shutdown().await;
    result
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_operator_persists_each_private_sample_before_later_teacher_failure()
-> OperatorResult<()> {
    let temporary = fixture::private_tempdir()?;
    fs::set_permissions(temporary.path(), fs::Permissions::from_mode(0o700))?;
    let runtime = temporary.path().canonicalize()?;
    let root = if let Some(path) = std::env::var_os("HEPTA_OPERATOR_INGRESS_TEST_ARTIFACT_ROOT") {
        let path = PathBuf::from(path);
        fixture::private_directory(&path)?;
        path.canonicalize()?
    } else {
        runtime.clone()
    };
    let provider = responses::start_mock_server().await;
    let calls = responses::mount_sse_sequence(
        &provider,
        vec![
            fixture::response(0, "{\"action_id\":\"route:b\"}"),
            fixture::response(1, "{\"action_id\":\"route:a\"}"),
            responses::sse_failed(
                "third-synthetic-quota-failure",
                "insufficient_quota",
                "Synthetic third request failure; preceding captures must remain in Memory.",
            ),
        ],
    )
    .await;
    let host = CognitiveTestHost::start(
        runtime.join("h"),
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2e34")?,
        fixture::MODEL,
        &format!("{}/v1", provider.uri()),
        &binary("codex")?,
    )
    .await?;
    let result: OperatorResult<()> = async {
        let health = AgentdClient::new(
            host.control_socket().into(),
            host.agent_id().clone(),
            /*spawn_generation*/ 1,
        )?
        .health()
        .await?;
        let executable = binary("hepta-operator-self-imitation")?;
        // The last task is the preassigned retention task. It is not attempted.
        let config = configuration(&host, &health, &root, "partial-memory", &[-7, 3, 7, 5])?;
        let config_path = root.join("partial-memory-config.json");
        fixture::persist(&config_path, &serde_json::to_vec(&config)?)?;
        let first = invoke(&executable, "--config", &config_path).await?;
        fixture::persist(&root.join("partial-memory.stdout"), &first.stdout)?;
        fixture::persist(&root.join("partial-memory.stderr"), &first.stderr)?;
        assert!(!first.status.success());
        assert_eq!(calls.requests().len(), 3);
        let data = root.join("data-partial-memory");
        let result_bytes = fs::read(data.join("result.json"))?;
        let report: Value = serde_json::from_slice(&result_bytes)?;
        assert_eq!(report["result"]["attempted_tasks"], 3);
        assert_eq!(report["result"]["paired_tasks"], 2);
        assert_eq!(report["result"]["memory_ingested_tasks"], 2);
        assert_eq!(report["result"]["not_attempted_tasks"], 1);
        assert!(
            report["result"]["error"]
                .as_str()
                .ok_or("failure diagnostic")?
                .contains("output-02.json")
        );
        let failure: Value = serde_json::from_slice(&fs::read(data.join("output-02.json"))?)?;
        assert_eq!(failure["terminal_observed"], true);
        assert_eq!(failure["status"], "failed");
        let reopened: Value =
            serde_json::from_slice(&fs::read(data.join("memory-ingress-recovery.json"))?)?;
        assert_eq!(
            reopened[0],
            "actual-current-cut-close-reopen-and-citations-v2"
        );
        assert_eq!(
            reopened[1], reopened[2],
            "cold reads must retain the exact acknowledged anchor"
        );
        assert_eq!(
            reopened[3]["samples"]
                .as_array()
                .ok_or("readback samples")?
                .len(),
            2
        );
        for index in 0..2 {
            let receipt: Value = serde_json::from_slice(&fs::read(
                data.join(format!("memory-ingest-{index:02}.json")),
            )?)?;
            assert_eq!(reopened[3]["samples"][index], receipt);
            let raw = fs::read(data.join(format!("paired-{index:02}.json")))?;
            assert_eq!(
                receipt["evidence_sha256"],
                Digest32::of_bytes(&raw).to_string()
            );
            assert_eq!(receipt["training_authority"], false);
        }
        assert_eq!(reopened[3]["source_grants_created"], 0);
        assert_eq!(reopened[3]["model_update_issued"], false);
        for absent in [
            "memory-ingest-02.json",
            "paired-02.json",
            "output-03.json",
            "training.journal",
            "candidate-artifact.json",
            "memory-ingress-recovery-error.json",
        ] {
            assert!(!data.join(absent).exists(), "unexpected artifact: {absent}");
        }
        let before = fs::read(data.join("memory-ingress-recovery.json"))?;
        let replay = invoke(&executable, "--config", &config_path).await?;
        assert!(!replay.status.success());
        assert_eq!(calls.requests().len(), 3);
        assert_eq!(fs::read(data.join("result.json"))?, result_bytes);
        assert_eq!(fs::read(data.join("memory-ingress-recovery.json"))?, before);
        Ok(())
    }
    .await;
    host.shutdown().await;
    result
}
