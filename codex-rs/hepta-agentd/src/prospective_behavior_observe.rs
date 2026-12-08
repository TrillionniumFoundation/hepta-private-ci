//! The original Python observer independently replays the actual chosen
//! program's reference result. No unchosen target or native qualification is
//! supplied by this bridge. Native Observer signatures are added afterwards.

use super::PreparedProspectiveBehaviorV1;
use super::ProspectiveBehaviorProcessV1;
use crate::RegisteredSoftwareActionObservationV1;
use crate::SemanticPredictionResultV1;
use crate::cell_semantic_process::private_new;
use crate::cell_semantic_process::read_bounded;
use crate::cell_semantic_process::write_new;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::path::Path;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

pub(super) struct OriginalProspectiveObservationV1 {
    pub(super) value: serde_json::Value,
    pub(super) source: Vec<u8>,
}

impl ProspectiveBehaviorProcessV1 {
    pub(super) fn observe_after_actual(
        &self,
        prepared: &PreparedProspectiveBehaviorV1,
        actor_directory: &Path,
        actual: &RegisteredSoftwareActionObservationV1,
    ) -> SemanticPredictionResultV1<OriginalProspectiveObservationV1> {
        if self.recover_completed(&prepared.directory)?.source_bytes() != prepared.source_bytes() {
            return Err("original draw changed before observation".into());
        }
        let request = read_bounded(&actor_directory.join("request.json"), 65536)?;
        let result = read_bounded(&actor_directory.join("result.json"), 256 * 1024)?;
        let decoded: crate::RegisteredSoftwareActionRequestV1 = serde_json::from_slice(&request)?;
        if &decoded != actual.request() {
            return Err("actual actor owner and original Python request differ".into());
        }
        let path = prepared.directory.join("observed-native");
        std::fs::create_dir(&path)?;
        let output = path.join("OBSERVED.json");
        let mut command = Command::new(&self.config.python);
        command
            .args([
                "-B",
                "-m",
                "experiments.verification_cell_verify1.software_behavior",
                "observe",
                "--prepared",
            ])
            .arg(prepared.directory.join("draw/PREPARED.json"))
            .arg("--prepared-sha")
            .arg(Digest32::of_bytes(&prepared.prepared).to_string())
            .arg("--workload")
            .arg(prepared.directory.join("workload.json"))
            .arg("--workload-sha")
            .arg(self.config.workload_digest.to_string())
            .arg("--actor-directory")
            .arg(actor_directory)
            .arg("--actor-request-sha")
            .arg(Digest32::of_bytes(&request).to_string())
            .arg("--actor-result-sha")
            .arg(Digest32::of_bytes(&result).to_string())
            .arg("--output")
            .arg(&output)
            .current_dir(prepared.directory.join("package"))
            .env_remove("PYTHONPATH")
            .stdin(Stdio::null())
            .stdout(Stdio::from(private_new(&path.join("stdout.json"))?))
            .stderr(Stdio::from(private_new(&path.join("stderr.log"))?));
        File::open(&path)?.sync_all()?;
        File::open(&prepared.directory)?.sync_all()?;
        let started_ms = self.clock.now_unix_ms()?;
        let started = Instant::now();
        let mut child = command.spawn()?;
        let mut interrupted = false;
        let status = loop {
            if let Some(status) = child.try_wait()? {
                break status;
            }
            if started.elapsed() > self.config.maximum_elapsed
                || std::fs::metadata(path.join("stdout.json"))?.len() > 1024 * 1024
                || std::fs::metadata(path.join("stderr.log"))?.len() > 65536
            {
                interrupted = true;
                child.kill()?;
                break child.wait()?;
            }
            std::thread::sleep(Duration::from_millis(10));
        };
        let stdout = read_bounded(&path.join("stdout.json"), 1024 * 1024)?;
        let stderr = read_bounded(&path.join("stderr.log"), 65536)?;
        let terminal = serde_json::to_vec(
            &serde_json::json!({"schema":"hepta.agentd.prospective-observe-terminal.v1","exit_code":status.code(),"interrupted":interrupted,
            "stdout_sha256":Digest32::of_bytes(&stdout).to_string(),"stderr_sha256":Digest32::of_bytes(&stderr).to_string(),
            "started_unix_ms":started_ms,"completed_unix_ms":self.clock.now_unix_ms()?,"elapsed_nanos":started.elapsed().as_nanos(),
            "actual_extra_program_attempts":0,"actual_extra_model_forwards":0,"retry_authorized":false}),
        )?;
        write_new(&path.join("terminal.json"), &terminal)?;
        File::open(&path)?.sync_all()?;
        if interrupted || !status.success() {
            return Err("original prospective observation unavailable; preserve actual effect and do not redispatch".into());
        }
        let raw = read_bounded(&output, 1024 * 1024)?;
        if raw != stdout {
            return Err("original prospective observation and stdout differ".into());
        }
        let value: serde_json::Value = serde_json::from_slice(&raw)?;
        if value["schema"] != "hepta.prospective-program-observation.v1"
            || value["authority"] != false
            || value["adoption_status"] != "NO_ADOPTION"
            || value["native_folds_or_future_windows_certified"] != false
            || value["actual_program_attempts"] != 1
            || value["prepared_sha256"] != Digest32::of_bytes(&prepared.prepared).to_string()
            || value["actor_request_sha256"] != Digest32::of_bytes(&request).to_string()
            || value["actor_result_sha256"] != Digest32::of_bytes(&result).to_string()
            || value["owner_context"] != serde_json::to_value(&prepared.request.owner_context)?
            || value["run_id"] != actual.request().run_id
            || value["action_id"] != actual.request().action_id
            || value["chosen_index"].as_u64() != Some(prepared.chosen as u64)
            || value["chosen_candidate_id"] != actual.request().candidate_id
            || value["behavior_probability"] != 0.5
        {
            return Err(
                "original prospective observation source or authority boundary changed".into(),
            );
        }
        let targets = value["targets"]
            .as_array()
            .ok_or("chosen-only target mask absent")?;
        if targets.len() != 2
            || !targets[1 - prepared.chosen].is_null()
            || targets[prepared.chosen].as_bool() != actual.goal_error()
        {
            return Err("unobserved target fabricated or actual target changed".into());
        }
        let rows = value["ope_rows"]
            .as_array()
            .ok_or("paired observation array absent")?;
        match actual.goal_error() {
            None => {
                if value["status"] != "HOLD_NO_QUALIFIED_OUTCOME"
                    || value["completed_qualified_outcomes"] != 0
                    || !rows.is_empty()
                {
                    return Err("UNKNOWN has no binary OPE observation".into());
                }
            }
            Some(error) => {
                if value["status"] != "OBSERVED_CHOSEN_ONLY"
                    || value["completed_qualified_outcomes"] != 1
                    || rows.len() != 2
                {
                    return Err("chosen observation contract mismatch".into());
                }
                for (role, policy) in &prepared.request.policies {
                    let matches = rows
                        .iter()
                        .filter(|r| r["policy_role"] == role.as_str())
                        .collect::<Vec<_>>();
                    if matches.len() != 1 {
                        return Err("one original row per policy required".into());
                    }
                    let row = matches[0];
                    if row["policy_id"] != policy.policy_id
                        || row["policy_source_sha256"] != policy.source_sha256
                        || row["policy_artifact_sha256"] != policy.artifact_sha256
                        || row["chosen_candidate_id"] != actual.request().candidate_id
                        || row["public_evidence_sha256"] != actual.request().public_evidence_sha256
                        || row["outcome_operation_id"]
                            != actual
                                .operation_id()
                                .ok_or("actual operation missing")?
                                .to_string()
                        || row["behavior_probability"] != 0.5
                        || row["evaluation_probability"].as_f64()
                            != Some(policy.action_probabilities[prepared.chosen])
                        || row["observed_goal_error"] != error
                        || row["observed_reward"].as_f64() != Some(if error { 0.0 } else { 1.0 })
                        || row["reward_definition"]
                            != "one_minus_actual_selected_program_goal_error"
                    {
                        return Err("paired OPE source changed behavior, evaluation probability or actual outcome".into());
                    }
                }
            }
        }
        let mut source = b"hepta.native-original-prospective-observation.v1".to_vec();
        for bytes in [
            prepared.source_bytes(),
            request.as_slice(),
            result.as_slice(),
            raw.as_slice(),
            terminal.as_slice(),
            stderr.as_slice(),
        ] {
            source.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
            source.extend_from_slice(bytes);
        }
        Ok(OriginalProspectiveObservationV1 { value, source })
    }
}
