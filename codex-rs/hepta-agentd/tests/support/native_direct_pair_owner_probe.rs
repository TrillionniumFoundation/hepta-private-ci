//! A read-only probe around the existing actual policy-adoption CAS.
//! Adds no provider, Observer action, training, publication, or model invocation.
use std::io::Write;

use codex_hepta_agentd::*;
use codex_hepta_intelligence_eval::*;
use pretty_assertions::assert_eq;
use serde_json::json;

#[path = "../../src/direct_pair_owner_test_support.rs"]
mod pair;

use super::TestResult;
use super::host;
use super::owners;

fn record(sequence: u32, phase: &str, details: serde_json::Value) -> TestResult<()> {
    let value = json!({"control":"O12","sequence":sequence,"phase":phase,"details":details});
    if let Some(root) = std::env::var_os("HEPTA_DIRECT_PAIR_OWNER_EVIDENCE_ROOT") {
        let root = std::path::PathBuf::from(root);
        if !root.is_absolute() {
            return Err("absolute evidence root required".into());
        }
        let path = root.join("O12").join(format!("{sequence:04}.json"));
        let mut file = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)?;
        serde_json::to_writer(&mut file, &value)?;
        file.write_all(b"\n")?;
        file.sync_all()?;
    }
    writeln!(
        std::io::stderr().lock(),
        "HEPTA_DIRECT_PAIR_OWNER_V1 {value}"
    )?;
    Ok(())
}

pub fn retain_root(host: &mut host::DriverHost) -> TestResult<()> {
    if let Some(root) = std::env::var_os("HEPTA_DIRECT_PAIR_OWNER_EVIDENCE_ROOT") {
        let root = std::path::PathBuf::from(root);
        if !root.is_absolute() {
            return Err("absolute evidence root required".into());
        }
        std::fs::create_dir(root.join("O12"))?;
        host.root.disable_cleanup(/*disable_cleanup*/ true);
    }
    record(
        0,
        "started",
        json!({"actual_owner_root":host.root.path(),
        "actual_case":"canonical_native_owner_adopts_once_and_next_provider_consumes_changed_prediction",
        "retention_begins_after_existing_driver_startup":true,
        "new_probe_model_or_provider_calls":0,"fixture_pending_records":true,
        "test_executable":std::env::current_exe()?, "test_process_id":std::process::id()}),
    )
}

async fn open(host: &host::DriverHost) -> TestResult<AgentdDirectPairMemoryHostV1> {
    let SharedTerminalRuntimeReplyV1::DirectPairHost(pair) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::OpenDirectPair {
            tasks: vec![AgentdDirectPairTaskRequestV1 {
                task_id: owners::id("owner-adoption-source")?,
                policy_id: host.policy.clone(),
            }],
        })
        .await?
    else {
        return Err("actual runtime did not return direct-pair host".into());
    };
    Ok(*pair)
}

pub struct Probe {
    host: AgentdDirectPairMemoryHostV1,
    compared: DirectPairComparedV1,
}

impl Probe {
    pub async fn before_adoption(host: &host::DriverHost) -> TestResult<Self> {
        let pair_host = open(host).await?;
        let plan = pair::plan(&pair_host);
        let original = pair::original(&plan, owners::now_ms()? / 1_000);
        let signed = pair::attest(&plan, &original, |role, payload| {
            host.signing.sign(role, payload)
        })?;
        pair_host
            .admit(
                &plan,
                pair::artifacts(),
                &signed.generator_plan,
                &signed.evaluator_plan,
            )
            .await?;
        let compared = pair::compare(&pair_host, &plan, &original, &signed)?;
        let current = pair_host.revalidate_after_comparison(&compared).await?;
        assert_eq!(
            compared.readback().usability,
            DirectPairUsabilityV1::MissingQualityAndCost
        );
        record(
            1,
            "pending-before-actual-adoption",
            json!({
                "plan":plan.digest().to_string(),"original":compared.readback().original_digest.to_string(),
                "original_validation_inputs":pair::original_input_readback(&plan,&original,&signed)?,
                "source_binding":current.source_use_binding.to_string(),
                "observation_seconds":current.finished_at_unix_seconds,
                "evidence_milliseconds":current.verification_time.evidence_at(),
                "pending_parent_and_candidate":true,
            }),
        )?;
        Ok(Self {
            host: pair_host,
            compared,
        })
    }

    pub async fn after_actual_adoption(&self, host: &host::DriverHost) -> TestResult<()> {
        let stale = self.host.revalidate_after_comparison(&self.compared).await;
        assert!(matches!(
            stale,
            Err(DirectPairErrorV1::Binding(
                "actual selected Agentd writer refused"
            ))
        ));
        record(
            2,
            "old-host-refused-after-actual-cas",
            json!({
                "error":stale.err().map(|error|error.to_string()),
                "actual_revision":host.policy_owner.as_ref().ok_or("owner absent")?.snapshot()?.revision().revision(),
            }),
        )?;
        let fresh = open(host).await?;
        let plan = pair::plan(&fresh);
        let original = pair::original(&plan, owners::now_ms()? / 1_000);
        let signed = pair::attest(&plan, &original, |role, payload| {
            host.signing.sign(role, payload)
        })?;
        let compared = pair::compare(&fresh, &plan, &original, &signed)?;
        let current = fresh.revalidate_after_comparison(&compared).await?;
        assert_eq!(current.source_use_binding, self.host.source_use_binding());
        record(
            3,
            "complete",
            json!({
                "fresh_actual_selected_host_readback":true,
                "original_validation_inputs":pair::original_input_readback(&plan,&original,&signed)?,
                "source_binding":current.source_use_binding.to_string(),
                "pending_validation_only":true,"additional_provider_calls":0,
                "additional_observer_actions":0,"additional_training_calls":0,
                "production_reward_authorized":false,
                "measured_cost_scope":"entire existing scoped command; probe CPU not subtracted",
            }),
        )
    }
}
