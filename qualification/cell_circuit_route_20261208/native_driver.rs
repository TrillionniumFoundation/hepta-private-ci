//! Local numerical qualification. No production Fleet grant or model-currentness
//! permission is claimed. Run `prepare` and `resume` in separate OS processes.
mod native_graph;
mod native_profile;

use std::io::Write;
use std::path::Path;
use std::time::Instant;

use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::CircuitActivationStateV2;
use codex_hepta_automation::CircuitRunStateV2;
use serde_json::json;

use native_graph::completion;
use native_graph::definitions;
use native_graph::fence;
use native_graph::layout;
use native_graph::now;
use native_graph::qualification_lease;
use native_graph::route_completion;
use native_profile::digest;
use native_profile::Profile;
use native_profile::Result;

async fn run(phase: &str, profile: Profile, output: &Path) -> Result<()> {
    let started = Instant::now();
    let layout = layout(output, phase, &profile)?;
    let store = AutomationStore::open(&layout).await?;
    let (parent, children) = definitions(&profile)?;
    let owner = fence()?;
    if phase == "prepare" {
        store.register_circuit_definition_v2(&parent, now()).await?;
        for child in &children {
            store.register_circuit_definition_v2(child, now()).await?;
        }
    } else {
        if store
            .circuit_definition_v2(&parent.circuit_id, parent.version)
            .await?
            != Some(parent.clone())
        {
            return Err("recovered parent definition mismatch".into());
        }
        for child in &children {
            if store
                .circuit_definition_v2(&child.circuit_id, child.version)
                .await?
                != Some(child.clone())
            {
                return Err("recovered child definition mismatch".into());
            }
        }
    }
    let mut report = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output.join(format!("{phase}.jsonl")))?;
    let mut child_calls = 0;
    for (index, case) in profile.cases.iter().enumerate() {
        let case_start = Instant::now();
        let features = profile.features(case)?;
        let feature_digest = digest(features.feature_digest());
        let route_start = Instant::now();
        let decision = profile.policy.evaluate_route(&features)?;
        let route_ns = u64::try_from(route_start.elapsed().as_nanos())?;
        let mut route_receipt = route_completion(&profile, &decision, feature_digest.clone())?;
        route_receipt.completion_id = format!("route-{index}");
        let run_id = format!("case-{index}");
        let row = if phase == "prepare" {
            store
                .start_circuit_run_v2(
                    &run_id,
                    &parent,
                    &feature_digest,
                    &qualification_lease(&parent),
                    now(),
                )
                .await?;
            let activation = store
                .claim_next_circuit_activation_v2(&run_id, &owner, now(), 3_600_000)
                .await?
                .ok_or("missing router activation")?;
            if activation.node_id != "router" || activation.input_digest != feature_digest {
                return Err("router activation/input mismatch".into());
            }
            let advance = store
                .complete_circuit_activation_v2(
                    &run_id,
                    activation.activation_id,
                    &owner,
                    &route_receipt,
                    now(),
                )
                .await?;
            let next = advance.next_activation.ok_or("route has no successor")?;
            if next.state != CircuitActivationStateV2::Ready {
                return Err("child must remain ready".into());
            }
            json!({"phase":phase,"case":index,"request_id":case.request_id.to_string(),
                "profile_digest":profile.raw_digest.as_str(),"policy_digest":profile.policy.policy_digest().to_string(),
                "decision_digest":decision.decision_digest().to_string(),"selected_edge":decision.selected_edge().to_string(),
                "router_logits_q24":decision.router_output().action_logits_q24.as_ref(),
                "router_evaluation_ns":route_ns,"child_evaluations":0,"next_node":next.node_id,
                "case_wall_ns":u64::try_from(case_start.elapsed().as_nanos())?})
        } else {
            let saved = store
                .circuit_activation_v2(&run_id, 1)
                .await?
                .ok_or("missing persisted route")?;
            if saved.state != CircuitActivationStateV2::Completed
                || saved.input_digest != feature_digest
                || saved.completion.as_ref() != Some(&route_receipt)
            {
                return Err("recomputed route differs from committed native decision".into());
            }
            let selected = store
                .claim_next_circuit_activation_v2(&run_id, &owner, now(), 3_600_000)
                .await?
                .ok_or("missing selected activation")?;
            let branch = profile
                .branches
                .iter()
                .position(|x| &x.edge_id == decision.selected_edge());
            if let Some(branch) = branch {
                if selected.node_id != format!("child-{branch}")
                    || selected.input_digest != feature_digest
                {
                    return Err("persisted selection/input differs from native selection".into());
                }
                let child_id = format!("case-{index}-child-{branch}");
                let lease = store
                    .circuit_run_v2(&run_id)
                    .await?
                    .ok_or("missing run")?
                    .fleet_lease;
                store
                    .start_circuit_run_v2(
                        &child_id,
                        &children[branch],
                        &feature_digest,
                        &lease,
                        now(),
                    )
                    .await?;
                let child_activation = store
                    .claim_next_circuit_activation_v2(&child_id, &owner, now(), 3_600_000)
                    .await?
                    .ok_or("missing child activation")?;
                if child_activation.node_id != "evaluate"
                    || child_activation.input_digest != feature_digest
                {
                    return Err("child input mismatch".into());
                }
                let child_start = Instant::now();
                let actual = profile
                    .policy
                    .evaluate_selected(&decision, &features)?
                    .ok_or("missing child output")?;
                let child_ns = u64::try_from(child_start.elapsed().as_nanos())?;
                child_calls += 1;
                let out = digest(actual.action_digest);
                let evidence = completion(
                    &format!("child-{index}"),
                    out.clone(),
                    out.clone(),
                    Some("finish".into()),
                );
                store
                    .complete_circuit_activation_v2(
                        &child_id,
                        child_activation.activation_id,
                        &owner,
                        &evidence,
                        now(),
                    )
                    .await?;
                let terminal = store
                    .claim_next_circuit_activation_v2(&child_id, &owner, now(), 3_600_000)
                    .await?
                    .ok_or("missing child exit")?;
                let child_done = completion(
                    &format!("child-exit-{index}"),
                    out.clone(),
                    out.clone(),
                    None,
                );
                let child_advance = store
                    .complete_circuit_activation_v2(
                        &child_id,
                        terminal.activation_id,
                        &owner,
                        &child_done,
                        now(),
                    )
                    .await?;
                if child_advance.run_state != CircuitRunStateV2::Succeeded {
                    return Err("child did not complete".into());
                }
                let mut returned = completion(
                    &format!("return-{index}"),
                    out.clone(),
                    out.clone(),
                    Some(format!("return-{branch}")),
                );
                returned.child_run_id = Some(child_id.clone());
                store
                    .complete_circuit_activation_v2(
                        &run_id,
                        selected.activation_id,
                        &owner,
                        &returned,
                        now(),
                    )
                    .await?;
                let terminal = store
                    .claim_next_circuit_activation_v2(&run_id, &owner, now(), 3_600_000)
                    .await?
                    .ok_or("missing parent exit")?;
                if terminal.input_digest != out {
                    return Err("parent return input mismatch".into());
                }
                let done = completion(&format!("exit-{index}"), out.clone(), out, None);
                let final_state = store
                    .complete_circuit_activation_v2(
                        &run_id,
                        terminal.activation_id,
                        &owner,
                        &done,
                        now(),
                    )
                    .await?
                    .run_state;
                if final_state != CircuitRunStateV2::Succeeded {
                    return Err("parent did not complete".into());
                }
                json!({"phase":phase,"case":index,"selected_edge":decision.selected_edge().to_string(),
                    "decision_digest":decision.decision_digest().to_string(),"recovered_exact_decision":true,
                    "child_run_id":child_id,"child_cell_id":actual.cell_id.to_string(),
                    "child_head_digest":actual.head_digest.to_string(),"child_action_digest":actual.action_digest.to_string(),
                    "child_logits_q24":actual.action_logits_q24.as_ref(),"child_abstain":actual.abstain,
                    "router_replay_evaluation_ns":route_ns,"child_evaluation_ns":child_ns,
                    "child_evaluations":1,"circuit_state":final_state,"task_success_claimed":false,
                    "case_wall_ns":u64::try_from(case_start.elapsed().as_nanos())?})
            } else {
                if decision.selected_edge() != &profile.abstain_edge
                    || selected.node_id != "abstain"
                    || profile
                        .policy
                        .evaluate_selected(&decision, &features)?
                        .is_some()
                {
                    return Err("invalid abstention route".into());
                }
                let done = completion(
                    &format!("abstain-{index}"),
                    feature_digest,
                    digest(decision.decision_digest()),
                    None,
                );
                let final_state = store
                    .complete_circuit_activation_v2(
                        &run_id,
                        selected.activation_id,
                        &owner,
                        &done,
                        now(),
                    )
                    .await?
                    .run_state;
                if final_state != CircuitRunStateV2::Abstained {
                    return Err("abstention not persisted".into());
                }
                json!({"phase":phase,"case":index,"recovered_exact_decision":true,
                    "selected_edge":decision.selected_edge().to_string(),"child_evaluations":0,
                    "router_replay_evaluation_ns":route_ns,"circuit_state":final_state,
                    "case_wall_ns":u64::try_from(case_start.elapsed().as_nanos())?})
            }
        };
        writeln!(report, "{row}")?;
        report.sync_all()?;
        println!("{row}");
    }
    store.close().await;
    println!(
        "{}",
        json!({"phase":phase,"cases":profile.cases.len(),"child_evaluations":child_calls,
        "recorded_feature_reads":profile.cases.len(),"new_encoder_forwards":0,
        "phase_wall_ns":u64::try_from(started.elapsed().as_nanos())?,"production_authority_claimed":false})
    );
    Ok(())
}

fn main() -> Result<()> {
    let args = std::env::args().collect::<Vec<_>>();
    if args.len() != 4 || !matches!(args[1].as_str(), "prepare" | "resume") {
        return Err("usage: native_driver prepare|resume profile.json output-directory".into());
    }
    let profile = Profile::read(Path::new(&args[2]))?;
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?
        .block_on(run(&args[1], profile, Path::new(&args[3])))
}
