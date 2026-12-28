//! Explicitly ignored real-library integration. No call occurs in ordinary gates.
#![cfg(test)]
#![cfg(target_os = "linux")]
#[path = "mem_credit_native/artifacts.rs"]
mod artifacts;
#[path = "mem_credit_native/definition.rs"]
mod definition;
#[path = "mem_credit_native/episode.rs"]
mod episode;
#[path = "mem_credit_native/evidence.rs"]
mod evidence;
#[path = "mem_credit_native/files.rs"]
mod files;
#[path = "mem_credit_native/outcome.rs"]
mod outcome;
#[path = "mem_credit_native/owner_setup.rs"]
mod owner_setup;
#[path = "mem_credit_native/parameters.rs"]
mod parameters;
#[path = "mem_credit_native/ports.rs"]
mod ports;
#[path = "mem_credit_native/transport.rs"]
mod transport;
use codex_hepta_neuron::CellMemCreditLibrariesV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::path::PathBuf;
use std::sync::Arc;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const Q: i64 = 1 << 24;
const CELL: &str = "direct-quarter-head";
fn checked<T, E: std::fmt::Debug>(value: std::result::Result<T, E>) -> Result<T> {
    value.map_err(|e| format!("original API rejected: {e:?}").into())
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("bounded literal fixture ID")
}
fn generation(value: u64) -> Generation {
    Generation::new(value).expect("fixed fixture generation")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn scope(cell: &str) -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("mem-credit-native-fixture"),
        cell_id: id(cell),
        run_id: id("two-original-parents"),
        principal_digest: digest("fixture-principal"),
    }
}
fn strict_config(config: &files::Config) -> Result<()> {
    if config.value["episode_budget_ns"] != 120_000_000_000_u64
        || config.value["native_call_cap"] != 21
        || config.value["head_bias_q24"] != json!([Q / 2, -Q / 2])
        || config.value["target_q24"] != json!([0, Q / 16])
        || config.value["eta_q24"] != Q / 2
    {
        return Err("fixed first vertical scope differs".into());
    }
    let raw = files::pinned(&config.value["outcomes"], 4096)?;
    let expected = json!({"schema":"hepta.mem-credit.literal-outcomes.v1","rows":[
        {"use_id":"read-first-a","loss_id":"squared-loss","target_q24":0},
        {"use_id":"read-latest-b","loss_id":"squared-loss","target_q24":Q/16}]});
    if serde_json::from_slice::<Value>(&raw)? != expected {
        return Err("outcomes must remain independent predeclared artificial values".into());
    }
    Ok(())
}
#[test]
#[ignore = "requires frozen real-library inputs and a separate root execution decision"]
fn mem_credit_real_two_parent_native_chain() -> Result<()> {
    let path = PathBuf::from(std::env::var("HEPTA_MEM_CREDIT_VERTICAL_CONFIG")?);
    let sha: Digest32 = std::env::var("HEPTA_MEM_CREDIT_VERTICAL_CONFIG_SHA256")?.parse()?;
    let config = Arc::new(files::Config::read(path, sha)?);
    strict_config(&config)?;
    let root = PathBuf::from(files::field(&config.value, "output_root")?);
    if !root.is_absolute() {
        return Err("absolute task-owned output root".into());
    }
    files::create_dir(&root)?;
    files::save(
        &root.join("CONFIG.raw"),
        &files::read_bounded(&config.path, 65536)?,
    )?;
    files::save(
        &root.join("OUTCOMES.raw"),
        &files::pinned(&config.value["outcomes"], 4096)?,
    )?;
    let clock = files::Clock::begin(&root, 120_000_000_000)?;
    let library = |kind: &str| -> Result<Digest32> {
        Ok(files::field(&config.value["libraries"][kind], "sha256")?.parse()?)
    };
    let libraries = checked(CellMemCreditLibrariesV1::new(
        library("memory")?,
        library("quarter")?,
        library("trace")?,
    ))?;
    let store = owner_setup::Store::create(&root.join("owner"), clock.clone(), libraries)?;
    let mut held = Some(store.open()?);
    let bridge = transport::Bridge::new(
        Arc::clone(&config),
        clock.clone(),
        root.join("native-calls"),
    )?;
    let mut ports = ports::Ports::new(bridge)?;
    files::save_json(
        &root.join("EPISODE_BEGIN.json"),
        &json!({
        "config_sha256":sha.to_string(),"scope":evidence::scope(&scope("persistent-memory")),
        "window":evidence::window(clock.window()?),"original_usage":evidence::usage(held.as_ref().ok_or("owner")?)?,
        "call_cap":21,"old_library_qualification_repeated":false,"automatic_retry":false,
        "keys_and_targets_are_explicit_artificial_fixtures":true}),
    )?;
    let actual = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        episode::run(&root, &config, &clock, &store, &mut held, &mut ports)
    }));
    let result: Result<Value> = match actual {
        Ok(value) => value,
        Err(payload) => Err(format!(
            "fixture panic retained; no retry: {}",
            payload
                .downcast_ref::<String>()
                .map(String::as_str)
                .or_else(|| payload.downcast_ref::<&str>().copied())
                .unwrap_or("non-string panic")
        )
        .into()),
    };
    let owner_observation = match held.as_ref() {
        Some(owner) => match evidence::usage(owner) {
            Ok(value) => json!({"available":true,"value":value}),
            Err(error) => json!({"available":false,"error":error.to_string()}),
        },
        None => json!({"available":false,"error":"cold open did not return an owner"}),
    };
    let identity = config.check().and_then(|_| strict_config(&config));
    let result_json = match &result {
        Ok(value) => json!({"schema":"hepta.mem-credit.vertical-episode.v1","result":value}),
        Err(error) => json!({"schema":"hepta.mem-credit.vertical-episode.v1",
            "status":"FAIL","error":error.to_string(),"automatic_retry":false}),
    };
    files::save_json(&root.join("EPISODE_RESULT.json"), &result_json)?;
    let observed = files::monotonic_ns()?;
    let timely = observed < clock.deadline_ns && clock.check().is_ok();
    let counts = ports.shared.borrow().counts();
    let passed = result.is_ok()
        && identity.is_ok()
        && timely
        && counts == (21, 21)
        && owner_observation["value"]["pending"] == false;
    files::save_json(
        &root.join("TERMINAL.json"),
        &json!({
        "schema":"hepta.mem-credit.vertical-terminal.v1",
        "status":if passed {"PASS"}else{"FAIL"},
        "observed_monotonic_ns":observed,"original_deadline_ns":clock.deadline_ns,
        "timely_at_observation":timely,"owner":owner_observation,
        "transport_begun":counts.0,"complete_raw_returns":counts.1,
        "transport_unknown_upper":counts.0-counts.1,
        "identity_error":identity.err().map(|e|e.to_string()),
        "existing_originals_retained":true,"unknown_completion_not_inferred":true,"automatic_retry":false,
        "terminal_write_and_process_exit_tail_require_outer_receipt":true}),
    )?;
    drop(held);
    if passed {
        Ok(())
    } else {
        Err("vertical did not complete its fixed original contract".into())
    }
}
