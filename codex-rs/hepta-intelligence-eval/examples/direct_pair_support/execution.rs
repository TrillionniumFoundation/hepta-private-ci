//! Read original process material and run the test-domain output oracle.
use std::collections::BTreeMap;
use std::os::unix::process::ExitStatusExt;

use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

use super::fixture::Loaded;
use super::fixture::{self};
use super::wire::Result;
use super::wire::amount;
use super::wire::bytes;
use super::wire::canonical;
use super::wire::check;
use super::wire::digest;
use super::wire::integer;
use super::wire::rows;
use super::wire::text;
use super::wire::{self};

pub struct Process {
    pub receipt: Value,
    pub receipt_digest: Digest32,
    pub input: Vec<u8>,
    pub stdout: Vec<u8>,
    pub command: Value,
    pub complete: bool,
    pub cpu: Option<u128>,
    pub wall: Option<u128>,
}

fn ratio(value: &Value) -> Result<(u128, u128)> {
    let parts = rows(value, 2)?;
    check(parts.len() == 2, "original wait4 ratio")?;
    let numerator = amount(&parts[0])?;
    let denominator = amount(&parts[1])?;
    check(
        denominator.is_power_of_two()
            && denominator <= (1_u128 << 96)
            && (denominator == 1 || numerator % 2 == 1)
            && (numerator != 0 || denominator == 1),
        "bounded canonical original float ratio",
    )?;
    Ok((numerator, denominator))
}

fn validate_deadline(wall_ns: u64, budget_ns: u64, timed_out: bool) -> Result<()> {
    check(
        budget_ns > 0 && budget_ns <= 30_000_000_000 && timed_out == (wall_ns >= budget_ns),
        "original observed wall/deadline breach differs",
    )
}

pub fn process(value: &Value) -> Result<Process> {
    wire::closed(
        value,
        &[
            "receipt_b64",
            "stdout_b64",
            "stderr_b64",
            "input_b64",
            "collector_request_b64",
            "receipt_sha256",
            "host_command_directory",
        ],
    )?;
    let raw = bytes(&value["receipt_b64"], 32 * 1024)?;
    let receipt = wire::parse(&raw, 32 * 1024)?;
    wire::closed(
        &receipt,
        &[
            "schema",
            "collector_pid",
            "owned_pgid",
            "child_pid",
            "wait4_pid",
            "wait4_status",
            "exit_code",
            "timed_out",
            "kill_requested",
            "launch_or_wait_error",
            "scope_complete",
            "wall_ns",
            "reported_owned_cpu_ns",
            "raw_rusage",
            "cpu_measurement",
            "wall_measurement",
            "input",
            "stdout",
            "stderr",
            "collector_request",
            "collector_before_wall_ns",
            "started_wall_ns",
            "ended_wall_ns",
            "persistence_cost_included",
            "collector_cpu_included",
            "full_lifecycle_net_utility_established",
        ],
    )?;
    check(
        receipt["schema"] == "hepta-direct-owned-wait4-v2"
            && receipt["persistence_cost_included"] == false
            && receipt["collector_cpu_included"] == false
            && receipt["full_lifecycle_net_utility_established"] == false
            && receipt["collector_pid"] == receipt["owned_pgid"]
            && integer(&receipt["collector_pid"])? > 0,
        "actual collector scope",
    )?;
    let input = bytes(&value["input_b64"], 64 * 1024 * 1024)?;
    let stdout = bytes(&value["stdout_b64"], 1024 * 1024)?;
    let stderr = bytes(&value["stderr_b64"], 1024 * 1024)?;
    let command_raw = bytes(&value["collector_request_b64"], 1024 * 1024)?;
    for (name, data) in [
        ("input", &input),
        ("stdout", &stdout),
        ("stderr", &stderr),
        ("collector_request", &command_raw),
    ] {
        wire::closed(&receipt[name], &["sha256", "bytes"])?;
        check(
            digest(&receipt[name]["sha256"])? == Digest32::of_bytes(data)
                && integer(&receipt[name]["bytes"])? == data.len() as u64,
            "exact process payload bytes",
        )?;
    }
    let receipt_digest = Digest32::of_bytes(&raw);
    check(
        receipt_digest == digest(&value["receipt_sha256"])?,
        "original process digest",
    )?;
    let command = wire::parse(&command_raw, 1024 * 1024)?;
    wire::closed(
        &command,
        &[
            "schema",
            "command",
            "wall_budget_ns",
            "output_limit",
            "cwd",
            "env",
        ],
    )?;
    check(
        command["schema"] == "hepta-direct-owned-command-v1",
        "actual command request",
    )?;
    let wall_ns = integer(&receipt["ended_wall_ns"])?
        .checked_sub(integer(&receipt["started_wall_ns"])?)
        .ok_or("monotonic duration")?;
    check(
        wall_ns == integer(&receipt["wall_ns"])?
            && integer(&receipt["collector_before_wall_ns"])?
                <= integer(&receipt["started_wall_ns"])?,
        "original monotonic interval differs",
    )?;
    let timed_out = receipt["timed_out"]
        .as_bool()
        .ok_or("deadline breach must be bool")?;
    let _kill_requested = receipt["kill_requested"]
        .as_bool()
        .ok_or("kill request must be bool")?;
    validate_deadline(wall_ns, integer(&command["wall_budget_ns"])?, timed_out)?;
    let complete = receipt["scope_complete"]
        .as_bool()
        .ok_or("complete must be bool")?;
    let (cpu, wall) = if complete {
        check(
            integer(&receipt["child_pid"])? > 0
                && receipt["wait4_pid"] == receipt["child_pid"]
                && receipt["launch_or_wait_error"].is_null(),
            "actual wait4 child identity",
        )?;
        let raw_status = i32::try_from(integer(&receipt["wait4_status"])?)?;
        let status = std::process::ExitStatus::from_raw(raw_status);
        let exit = status
            .code()
            .or_else(|| status.signal().map(|signal| -signal))
            .ok_or("nonterminal wait4 status")?;
        check(
            receipt["exit_code"].as_i64() == Some(i64::from(exit)),
            "original wait4 exit/status differs",
        )?;
        let usage = &receipt["raw_rusage"];
        wire::closed(
            usage,
            &[
                "user_reported_ratio",
                "system_reported_ratio",
                "maxrss_native",
                "inblock",
                "oublock",
            ],
        )?;
        let (user, user_den) = ratio(&usage["user_reported_ratio"])?;
        let (system, system_den) = ratio(&usage["system_reported_ratio"])?;
        let denominator = user_den.max(system_den);
        let scaled = user
            .checked_mul(denominator / user_den)
            .and_then(|value| {
                system
                    .checked_mul(denominator / system_den)
                    .and_then(|other| value.checked_add(other))
            })
            .and_then(|value| value.checked_mul(1_000_000_000))
            .ok_or("reported CPU arithmetic overflow")?;
        let expected_cpu = (scaled / denominator)
            .checked_add(u128::from(scaled % denominator != 0))
            .ok_or("CPU rounding overflow")?;
        let cpu = u128::from(integer(&receipt["reported_owned_cpu_ns"])?);
        check(
            cpu == expected_cpu
                && receipt["cpu_measurement"]
                    == "ceil-nanoseconds-from-original-wait4-reported-f64-ratios"
                && receipt["wall_measurement"]
                    == "monotonic-before-Popen-to-wait4-return-including-poll-delay",
            "actual named measured cost",
        )?;
        (Some(cpu), Some(u128::from(wall_ns)))
    } else {
        check(
            receipt["reported_owned_cpu_ns"].is_null(),
            "unknown CPU cannot be zero-filled",
        )?;
        (None, None)
    };
    Ok(Process {
        receipt,
        receipt_digest,
        input,
        stdout,
        command,
        complete,
        cpu,
        wall,
    })
}

pub fn input_manifest(loaded: &Loaded, request: &wire::Request) -> Result<Vec<u8>> {
    let mut inputs = Vec::new();
    for (task, receipt) in request.plan.request().tasks.iter().zip(&loaded.receipts) {
        let raw = receipt.memory().content.as_bytes();
        check(
            Digest32::of_bytes(raw) == task.input_digest,
            "original actual input",
        )?;
        inputs.push(
            json!({"task_id": task.task_id.as_str(), "input_b64": wire::encoded(raw),
                          "input_sha256": task.input_digest.to_string()}),
        );
    }
    canonical(
        &json!({"schema": "hepta-direct-arm-input-v1", "plan_sha256": request.plan.digest().to_string(),
                      "tasks": inputs}),
    )
}

fn check_arm(
    loaded: &Loaded,
    request: &wire::Request,
    role: &str,
    process: &Process,
) -> Result<()> {
    let command = if role == "Parent" {
        &loaded.config["parent_command"]
    } else {
        &loaded.config["candidate_command"]
    };
    check(
        process.command["command"] == *command
            && process.input == input_manifest(loaded, request)?
            && integer(&process.command["wall_budget_ns"])?
                == request.plan.request().arm_wall_budget_ns
            && integer(&process.command["output_limit"])?
                == u64::from(request.plan.request().maximum_output_bytes),
        "same actual input and fixed command/budget",
    )?;
    validate_deadline(
        integer(&process.receipt["wall_ns"])?,
        request.plan.request().arm_wall_budget_ns,
        process.receipt["timed_out"]
            .as_bool()
            .ok_or("deadline breach must be bool")?,
    )?;
    let environment = json!({"env": process.command["env"], "cwd": process.command["cwd"], "runtime_sha256": loaded.runtime.to_string()});
    let environment_digest = Digest32::of_bytes(&canonical(&environment)?);
    for task in &request.plan.request().tasks {
        check(
            task.environment_digest == environment_digest
                && environment_digest == digest(&loaded.config["environment_sha256"])?,
            "actual common execution environment differs",
        )?;
    }
    Ok(())
}

fn outputs(
    process: &Process,
    request: &wire::Request,
    artifact: ProductArtifactIdentityV1,
) -> Result<BTreeMap<String, Vec<u8>>> {
    if !process.complete
        || process.receipt["exit_code"] != 0
        || process.receipt["timed_out"] == true
    {
        return Ok(BTreeMap::new());
    }
    let value = wire::parse(
        &process.stdout,
        request.plan.request().maximum_output_bytes as usize,
    )?;
    wire::closed(
        &value,
        &["schema", "plan_sha256", "artifact_sha256", "tasks"],
    )?;
    check(
        value["schema"] == "hepta-direct-arm-output-v1"
            && digest(&value["plan_sha256"])? == request.plan.digest()
            && digest(&value["artifact_sha256"])? == artifact.payload_digest,
        "actual arm return identity",
    )?;
    let mut outputs = BTreeMap::new();
    for row in rows(&value["tasks"], 256)? {
        wire::closed(row, &["task_id", "output_b64"])?;
        let id = text(&row["task_id"])?;
        check(
            request
                .plan
                .request()
                .tasks
                .iter()
                .any(|task| task.task_id.as_str() == id),
            "extra output task",
        )?;
        check(
            outputs
                .insert(id.to_owned(), bytes(&row["output_b64"], 64 * 1024)?)
                .is_none(),
            "duplicate output task",
        )?;
    }
    Ok(outputs)
}

fn arm(
    task: &DirectPairTaskV1,
    artifact: ProductArtifactIdentityV1,
    role: DirectPairRoleV1,
    process: &Process,
    output: Option<&Vec<u8>>,
    expected: &[u8],
    rule: DirectPairFailureRuleV1,
) -> Result<DirectPairArmV1> {
    let physical = if !process.complete {
        DirectPairPhysicalStateV1::Indeterminate
    } else if process.receipt["timed_out"] == true {
        DirectPairPhysicalStateV1::TimedOut
    } else {
        match process.receipt["exit_code"]
            .as_i64()
            .ok_or("original process exit code")?
        {
            0 if output.is_some() => DirectPairPhysicalStateV1::Completed,
            0 => DirectPairPhysicalStateV1::Indeterminate,
            value if value > 0 => DirectPairPhysicalStateV1::Failed,
            _ => DirectPairPhysicalStateV1::Cancelled,
        }
    };
    let quality = match physical {
        DirectPairPhysicalStateV1::Completed => DirectPairQualityV1::Observed {
            accepted: output.is_some_and(|value| value.as_slice() == expected),
        },
        DirectPairPhysicalStateV1::Failed | DirectPairPhysicalStateV1::TimedOut
            if rule == DirectPairFailureRuleV1::ObservedDeadlineFailureIsZero =>
        {
            DirectPairQualityV1::Observed { accepted: false }
        }
        _ => DirectPairQualityV1::Pending,
    };
    Ok(DirectPairArmV1 {
        call_id: match role {
            DirectPairRoleV1::Parent => task.parent_call_id.clone(),
            DirectPairRoleV1::Candidate => task.candidate_call_id.clone(),
        },
        input_digest: task.input_digest,
        environment_digest: task.environment_digest,
        artifact,
        physical,
        original_run_digest: Some(process.receipt_digest),
        original_output_digest: output.map(|value| Digest32::of_bytes(value)),
        quality,
    })
}

pub fn observe(
    loaded: &Loaded,
    request: &wire::Request,
    claim: &[u8],
    invocation: &[u8],
    execution: &Value,
) -> Result<Value> {
    wire::closed(
        execution,
        &[
            "schema",
            "request_sha256",
            "execution_claim_sha256",
            "arms",
            "source_processes",
        ],
    )?;
    check(
        execution["schema"] == "hepta-direct-pair-execution-manifest-v1"
            && digest(&execution["request_sha256"])?
                == Digest32::of_bytes(&canonical(&request.value)?)
            && digest(&execution["execution_claim_sha256"])? == Digest32::of_bytes(claim),
        "original execution manifest",
    )?;
    wire::closed(&execution["arms"], &["Parent", "Candidate"])?;
    let parent = process(&execution["arms"]["Parent"])?;
    let candidate = process(&execution["arms"]["Candidate"])?;
    check_arm(loaded, request, "Parent", &parent)?;
    check_arm(loaded, request, "Candidate", &candidate)?;
    let parent_outputs = outputs(&parent, request, request.plan.parent())?;
    let candidate_outputs = outputs(&candidate, request, request.plan.candidate())?;
    check(
        request.plan.request().rubric_digest == loaded.rubric()?,
        "fixed independent task rubric",
    )?;
    let mut tasks = Vec::new();
    for (task, oracle) in request
        .plan
        .request()
        .tasks
        .iter()
        .zip(rows(&loaded.config["tasks"], 255)?)
    {
        check(
            task.task_id.as_str() == text(&oracle["task_id"])?,
            "oracle task manifest",
        )?;
        let expected = bytes(&oracle["expected_output_b64"], 64 * 1024)?;
        tasks.push(DirectPairTaskResultV1 {
            task_id: task.task_id.clone(),
            parent: arm(
                task,
                request.plan.parent(),
                DirectPairRoleV1::Parent,
                &parent,
                parent_outputs.get(task.task_id.as_str()),
                &expected,
                request.plan.request().failure_rule,
            )?,
            candidate: arm(
                task,
                request.plan.candidate(),
                DirectPairRoleV1::Candidate,
                &candidate,
                candidate_outputs.get(task.task_id.as_str()),
                &expected,
                request.plan.request().failure_rule,
            )?,
        });
    }
    let mut original = DirectPairOriginalV1 {
        plan_digest: request.plan.digest(),
        execution_claim_digest: Digest32::of_bytes(claim),
        observer_request_digest: Digest32::of_bytes(invocation),
        execution_manifest_digest: Digest32::of_bytes(&canonical(execution)?),
        observed_at: fixture::now()?,
        parent_batch_call_id: request.plan.request().parent_batch_call_id.clone(),
        candidate_batch_call_id: request.plan.request().candidate_batch_call_id.clone(),
        parent_batch_receipt_digest: Some(parent.receipt_digest),
        candidate_batch_receipt_digest: Some(candidate.receipt_digest),
        tasks,
        parent_costs: Vec::new(),
        candidate_costs: Vec::new(),
        common_costs: Vec::new(),
    };
    // Deliberate signed malformed responses are confined to the named example fixture.
    match text(&loaded.config["observer_fault"])? {
        "none" | "bad-signature" | "revoke-before-final" => {}
        "missing-quality" => original.tasks[0].candidate.quality = DirectPairQualityV1::Pending,
        "wrong-input" => {
            original.tasks[0].candidate.input_digest = Digest32::of_bytes(b"wrong-input")
        }
        "omit-task" => {
            original.tasks.pop();
        }
        "duplicate-task" => original.tasks.push(original.tasks[0].clone()),
        _ => return Err("unknown finite observer fixture fault".into()),
    }
    let payload = direct_pair_observer_signing_payload_v1(&original)?;
    let trust = loaded
        .trust
        .read()
        .map_err(|_| "test trust lock poisoned")?;
    let mut evidence = fixture::sign(
        &loaded.config,
        &trust,
        LearningEvidenceRoleV1::Observer,
        &payload,
    )?;
    if loaded.config["observer_fault"] == "bad-signature" {
        evidence.signature[0] ^= 1;
    }
    Ok(
        json!({"outcome": wire::outcome_wire(&original), "observer_evidence": wire::signed_wire(&evidence)}),
    )
}

pub fn measured(
    axes: &[DirectPairCostAxisV1],
    source: &Process,
) -> Result<Vec<DirectPairMeasuredCostV1>> {
    axes.iter()
        .map(|axis| {
            let amount = match axis.axis_id.as_str() {
                "owned_cpu_ns" => source.cpu,
                "owned_wall_ns" => source.wall,
                _ => return Err("unknown actual measurement axis".into()),
            };
            Ok(DirectPairMeasuredCostV1 {
                axis_id: axis.axis_id.clone(),
                amount,
                scope_complete: source.complete,
                original_receipt_digest: Some(source.receipt_digest),
            })
        })
        .collect()
}

pub fn validate_arm_original(
    loaded: &Loaded,
    request: &wire::Request,
    role: &str,
    source: &Process,
) -> Result<()> {
    check_arm(loaded, request, role, source)
}

pub fn validate_observed_execution(
    request: &wire::Request,
    original: &DirectPairOriginalV1,
    parent: &Process,
    candidate: &Process,
) -> Result<()> {
    let old = outputs(parent, request, request.plan.parent())?;
    let new = outputs(candidate, request, request.plan.candidate())?;
    check(
        original.tasks.len() == request.plan.request().tasks.len(),
        "complete observed cohort",
    )?;
    for (task, observed) in request.plan.request().tasks.iter().zip(&original.tasks) {
        check(observed.task_id == task.task_id, "same observed task order")?;
        for (record, expected) in [
            (
                &observed.parent,
                arm(
                    task,
                    request.plan.parent(),
                    DirectPairRoleV1::Parent,
                    parent,
                    old.get(task.task_id.as_str()),
                    &[],
                    request.plan.request().failure_rule,
                )?,
            ),
            (
                &observed.candidate,
                arm(
                    task,
                    request.plan.candidate(),
                    DirectPairRoleV1::Candidate,
                    candidate,
                    new.get(task.task_id.as_str()),
                    &[],
                    request.plan.request().failure_rule,
                )?,
            ),
        ] {
            // No local quality reward is substituted for the independent Observer.
            check(
                record.physical == expected.physical
                    && record.original_run_digest == expected.original_run_digest
                    && record.original_output_digest == expected.original_output_digest,
                "Observer must bind the actual returned execution/output",
            )?;
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::validate_deadline;

    /// Pure receipt-boundary checks: no process, model, Observer, or task action.
    #[test]
    fn observed_deadline_boundary_is_inclusive_and_consistent() {
        let budget = 100_000_000;
        for (wall, expected) in [(budget - 1, false), (budget, true), (budget + 1, true)] {
            assert!(validate_deadline(wall, budget, expected).is_ok());
            assert!(validate_deadline(wall, budget, !expected).is_err());
        }
        assert!(validate_deadline(0, 0, true).is_err());
        assert!(validate_deadline(0, 30_000_000_001, false).is_err());
    }
}
