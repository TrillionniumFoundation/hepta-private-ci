//! Shared native CLI invocation/configuration helpers for the Artifact regression.
use super::*;
pub(super) fn binary(name: &str) -> OperatorResult<PathBuf> {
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

pub(super) async fn invoke(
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

pub(super) fn configuration(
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
