//! Linux research host: real public H12 action -> one-shot CJ04 MEM -> next input.
//! No Agentd provider, scorer, training or effect authorization is introduced.

#[path = "native_port.rs"]
mod native_port;
#[path = "owner.rs"]
mod owner;
#[path = "protocol.rs"]
mod protocol;
#[cfg(test)]
#[path = "protocol_tests.rs"]
mod tests;
#[path = "transport.rs"]
mod transport;

use codex_hepta_neuron::CellMemActionV1;
use codex_hepta_neuron::CellMemReceiptV1;
use codex_hepta_neuron::CellMemStepInputV1;
use codex_hepta_types::Digest32;
use native_port::NativePort;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use transport::Bridge;
use transport::Deadline;
use transport::save_json;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq)]
#[serde(rename_all = "snake_case")]
enum Fault {
    Positive,
    StaleOwner,
    CorruptMem,
    TimeoutMem,
    TimeoutPlanner,
    ExpireAfterCommit,
}

#[derive(Deserialize)]
struct Config {
    root: PathBuf,
    python: PathBuf,
    bridge: PathBuf,
    episode: PathBuf,
    episode_budget_ns: u64,
    mode: Fault,
}

fn execute_mem(
    journal: &mut owner::Journal,
    bridge: &Bridge,
    deadline: &Deadline,
    phase: &Path,
    input: CellMemStepInputV1,
    fault: Fault,
) -> Result<CellMemReceiptV1> {
    deadline.check()?;
    let mut native = NativePort {
        bridge,
        deadline,
        root: phase,
        fault,
        digest: owner::library_digest()?,
        attempts: 0,
        confirmed: 0,
        native_ns: 0,
    };
    let outcome = owner::commit(journal, phase, input, &mut native);
    save_json(
        &phase.join("MEM_COST.json"),
        &json!({"IPC_attempts": native.attempts,
        "host_confirmed_returns": native.confirmed, "confirmed_kernel_ns": native.native_ns,
        "unconfirmed_attempts": native.attempts - native.confirmed,
        "unconfirmed_is_not_zero_native": true}),
    )?;
    outcome
}

fn live(config: &Config, config_path: &Path) -> Result<Value> {
    fs::create_dir(&config.root)?;
    let bridge = Bridge {
        python: config.python.clone(),
        script: config.bridge.clone(),
        config: config_path.to_owned(),
    };
    let episode: protocol::Episode = serde_json::from_slice(&fs::read(&config.episode)?)?;
    if episode.schema != "hepta.cell.mem-horizon.public-episode.v1" {
        return Err("public episode schema".into());
    }
    let mut journal = owner::open(&config.root, owner::OpenMode::Fresh)?;
    let mut delivered = Vec::new();
    let outcome = (|| -> Result<()> {
        let setup = config.root.join("setup");
        fs::create_dir(&setup)?;
        let deadline = Deadline::begin(&bridge, &setup.join("clock"), config.episode_budget_ns)?;
        let snapshot = journal.mem_snapshot(&owner::scope()?)?;
        let input = CellMemStepInputV1 {
            operation_id: owner::id("explicit-setup-hold")?,
            macro_sequence: 1,
            snapshot,
            action: CellMemActionV1::Hold,
        };
        let mut previous = execute_mem(
            &mut journal,
            &bridge,
            &deadline,
            &setup,
            input,
            Fault::Positive,
        )?;
        deadline.check()?;
        let mut belief = protocol::initial();
        for (index, packet) in episode.packets.into_iter().enumerate() {
            let phase = config.root.join(format!("stage-{index}"));
            fs::create_dir(&phase)?;
            let before = journal.witnessed_mem_checkpoint(
                &owner::scope()?,
                &previous.operation_id,
                previous.operation_digest,
            )?;
            let actual = protocol::actual(before.partition_snapshot.checkpoint.registers()?)?;
            belief = protocol::observe(&belief, packet)?;
            let source = protocol::frame(&belief, actual, packet[1], 2 - index)?;
            let binding = json!({"schema": "hepta.cell.mem-horizon.binding.v1", "stage": index,
                "packet": packet, "visible_prefix": &episode.packets[..=index], "belief": belief,
                "before": owner::witnessed(&before), "deadline_ns": deadline.wire_ns,
                "epoch": deadline.epoch, "source_hex": protocol::hex(&source)});
            let request = json!({"binding": binding, "source_hex": protocol::hex(&source),
                "deadline_ns": deadline.wire_ns, "epoch": deadline.epoch,
                "delay_after_result": config.mode == Fault::TimeoutPlanner && index == 0});
            let reply = bridge.call("planner", &request, &phase.join("planner"), &deadline)?;
            let choice = protocol::action(&request, &reply)?;
            if config.mode == Fault::StaleOwner && index == 0 {
                // Genuine owner transition in the consumption window, not a changed
                // request frontier used to disguise an old checkpoint as current.
                journal.reset_mem_at_frontier(
                    &owner::scope()?,
                    owner::digest("declared-stale-owner-fault"),
                    2,
                )?;
                save_json(
                    &phase.join("HOST_FAULT.json"),
                    &json!({"fault": "owner_reset_before_consumption"}),
                )?;
            }
            deadline.check()?;
            let current = journal.witnessed_mem_checkpoint(
                &owner::scope()?,
                &previous.operation_id,
                previous.operation_digest,
            )?;
            if current != before {
                return Err("complete owner anchor/checkpoint changed during planning".into());
            }
            let action = match choice {
                0 => CellMemActionV1::Hold,
                1 => CellMemActionV1::Write(
                    i32::try_from(packet[1])?
                        .checked_mul(protocol::GRID)
                        .ok_or("grid overflow")?,
                ),
                2 => CellMemActionV1::Reset,
                _ => return Err("unrecognized planner action".into()),
            };
            let identity = Digest32::of_bytes(&serde_json::to_vec(&request)?);
            let input = CellMemStepInputV1 {
                operation_id: owner::id(&format!("h12-{}", protocol::hex(identity.as_array())))?,
                macro_sequence: current
                    .partition_snapshot
                    .checkpoint
                    .macro_sequence()
                    .checked_add(1)
                    .ok_or("macro sequence")?,
                snapshot: current.partition_snapshot,
                action,
            };
            save_json(
                &phase.join("CONSUMPTION.json"),
                &json!({"request": request, "reply": reply,
                "selected_action": choice, "actual_before": actual, "operation_digest": protocol::hex(input.digest().as_array())}),
            )?;
            let fault = if index == 0 {
                config.mode
            } else {
                Fault::Positive
            };
            previous = execute_mem(&mut journal, &bridge, &deadline, &phase, input, fault)?;
            let expected_calls = match choice {
                0 => 2,
                1 => {
                    if actual[2] == 0 {
                        5
                    } else {
                        4
                    }
                }
                2 => 4,
                _ => return Err("unrecognized committed action".into()),
            };
            if previous.native_calls != expected_calls {
                return Err("real MEM calls differ from planner cost semantics".into());
            }
            delivered.push(
                json!({"stage": index, "action": choice, "receipt": owner::receipt(&previous)}),
            );
            if config.mode == Fault::ExpireAfterCommit && index == 0 {
                deadline.expire_for_diagnostic();
            }
            deadline.check()?;
        }
        save_json(
            &config.root.join("ACTIONS_SEALED.json"),
            &json!({"actions": delivered,
            "hidden_truth_read": false, "all_three_stages_completed_before_scoring": true}),
        )?;
        Ok(())
    })();
    let final_state = owner::state(&journal)?;
    save_json(&config.root.join("FINAL_STATE.json"), &final_state)?;
    let result = match outcome {
        Ok(()) => json!({"status": "PASS", "actions": delivered, "final_state": final_state}),
        Err(error) => {
            json!({"status": "FAIL", "error": error.to_string(), "committed_partial_actions": delivered,
            "final_state": final_state, "automatic_retry": false, "unknown_native_total_not_imputed": true})
        }
    };
    save_json(&config.root.join("RESULT.json"), &result)?;
    Ok(result)
}

pub fn run() -> Result<()> {
    if !cfg!(target_os = "linux") {
        return Err("this bounded IPC example is explicitly Linux-only".into());
    }
    let args: Vec<_> = std::env::args_os().collect();
    if args.len() != 3 {
        return Err("usage: mem_horizon_loop live|cold CONFIG.json".into());
    }
    let config_path = Path::new(&args[2]).canonicalize()?;
    let config: Config = serde_json::from_slice(&fs::read(&config_path)?)?;
    let result = match args[1].to_str() {
        Some("live") => live(&config, &config_path)?,
        Some("cold") => {
            let result = owner::cold(&config.root)?;
            save_json(&config.root.join("COLD_RESULT.json"), &result)?;
            result
        }
        _ => return Err("unknown mode".into()),
    };
    println!("{}", serde_json::to_string(&result)?);
    if result["status"] != "PASS" {
        return Err("recorded episode stopped without retry".into());
    }
    Ok(())
}
