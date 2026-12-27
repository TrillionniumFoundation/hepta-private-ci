//! Ignored actual retained-prefix evaluation: one new f0, no adoption.
#![cfg(target_os = "linux")]
#[path = "mem_credit_native/evidence.rs"]
#[allow(dead_code)]
mod evidence;
#[path = "mem_credit_native/files.rs"]
#[allow(dead_code)]
mod files;
#[path = "mem_exact_loss_prefix/owner_setup.rs"]
mod owner_setup;
#[path = "mem_exact_loss_prefix/port.rs"]
mod port;
use codex_hepta_infer_worker_host::MemDirectLossInputV1;
use codex_hepta_neuron::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;
use std::path::Path;
use std::path::PathBuf;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;
const Q: i64 = 1 << 24;
const SOURCE: &str = "b3dc75de0a16c46e72d771ea6b85bdb2404d22df5ba57a954bf38b899360222e";
const LIBRARY: &str = "b8dd14e5190c007c8235befba933ff9f8c1b161a9b960765700751b4eaffdd83";
const OLD_CHECK: &str = "9de247d1f42749455c02e94f73979005d2a050d90456699d3ef4cb74a1646294";
fn checked<T, E: std::fmt::Debug>(value: std::result::Result<T, E>) -> Result<T> {
    value.map_err(|e| format!("original API rejected: {e:?}").into())
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixed original ID")
}
fn generation(value: u64) -> Generation {
    Generation::new(value).expect("fixed generation")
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
fn original(config: &Value, role: &str) -> Result<Vec<u8>> {
    files::pinned(&config["originals"][role], 262144)
}
fn original_json(config: &Value, role: &str) -> Result<Value> {
    Ok(serde_json::from_slice(&original(config, role)?)?)
}
pub(crate) fn science_guard(config: &Value) -> Result<()> {
    let manifest = &config["source_manifest"];
    let raw = files::pinned(manifest, 65536)?;
    if manifest["sha256"] != SOURCE {
        return Err("scientific source manifest identity".into());
    }
    let value: Value = serde_json::from_slice(&raw)?;
    let members = value["source_files"]
        .as_array()
        .ok_or("scientific source closure")?;
    if members.len() != 16 {
        return Err("exact sixteen-source closure".into());
    }
    let root = Path::new(files::field(manifest, "path")?)
        .parent()
        .ok_or("scientific source root")?;
    for member in members {
        let relative = Path::new(files::field(member, "path")?);
        if relative.as_os_str().is_empty()
            || relative
                .components()
                .any(|c| !matches!(c, std::path::Component::Normal(_)))
        {
            return Err("relative scientific source member".into());
        }
        let mut actual = member.clone();
        actual["path"] = json!(root.join(relative));
        files::pinned(&actual, 65536)?;
    }
    Ok(())
}
fn checked_inputs(config: &Value) -> Result<()> {
    if config["schema"] != "hepta.mem.exact-loss.retained-prefix-config.v1"
        || config["source_manifest"]["sha256"] != SOURCE
        || config["library"]["sha256"] != LIBRARY
        || config["original_checker"]["sha256"] != OLD_CHECK
        || config["native_call_cap"] != 1
        || config["budget_ns"] != 120_000_000_000_u64
    {
        return Err("fixed prefix dependency contract".into());
    }
    for role in [
        "python",
        "native_child",
        "caller_binary",
        "source_manifest",
        "library",
        "original_checker",
        "frame",
        "qualification",
        "qualification_check",
        "qualification_terminal",
        "qualification_h_terminal",
    ] {
        files::pinned(
            &config[role],
            if role == "caller_binary" {
                256 * 1024 * 1024
            } else {
                16 * 1024 * 1024
            },
        )?;
    }
    science_guard(config)?;
    for role in [
        "clock",
        "config",
        "terminal",
        "episode",
        "owner_manifest",
        "parameter_manifest",
        "parent_head",
        "candidate_head",
        "credit",
        "read",
    ] {
        original(config, role)?;
    }
    let raw = files::pinned(&config["qualification"], 32768)?;
    let q: Value = serde_json::from_slice(&raw)?;
    let check: Value =
        serde_json::from_slice(&files::pinned(&config["qualification_check"], 32768)?)?;
    let terminal: Value =
        serde_json::from_slice(&files::pinned(&config["qualification_terminal"], 8192)?)?;
    let h: Value =
        serde_json::from_slice(&files::pinned(&config["qualification_h_terminal"], 8192)?)?;
    if Digest32::of_bytes(&raw).to_string()
        != "17efd17518149d5350b5b4cffa83bd6590d6196d20e8ecac935a933f986cf57a"
        || q["status"] != "PASS"
        || q["source_manifest_sha256"] != SOURCE
        || q["library_sha256"] != LIBRARY
        || q["application_f0_call_interval"] != json!([14, 14])
        || check["status"] != "PASS"
        || check["native_success"] != 8
        || check["native_refusal"] != 6
        || check["native_unknown_intervals"] != 0
        || terminal["status"] != "PASS"
        || terminal["result_sha256"] != Digest32::of_bytes(&raw).to_string()
        || h["job_id"] != "1a2a84c2e87-d253-1ce03"
        || h["exit_code"] != 0
        || h["output_complete"] != true
        || h["output_durable"] != true
        || h["cancelled"] != false
        || h["timed_out"] != false
    {
        return Err("original numerical14 dependency is not actual completed PASS".into());
    }
    Ok(())
}
fn prefix_view(p: &CellMemCreditAcceptedPrefixV1) -> Value {
    let counts = p.counts_at_observation();
    json!({"prefix_identity":p.identity().to_string(),"owner_identity":p.owner_identity().to_string(),
        "scope":evidence::scope(p.scope()),"credit_anchor":format!("{:?}",p.observed_credit_anchor()),
        "mem_anchor":format!("{:?}",p.observed_mem_anchor()),"N":p.use_count(),
        "sum_y_q24":p.target_sum_q24().to_string(),"sum_y_squared_q48":p.target_square_sum_q48().to_string(),
        "accepted_credit_q24":p.cumulative_credit_q24().to_string(),"eta_q24":p.eta_q24(),
        "counts":{"accepted":counts.accepted(),"expired":counts.expired(),
            "abandoned":counts.abandoned(),"open":counts.open()},
        "accepted_keys":p.candidate().accepted_keys().iter().map(ToString::to_string).collect::<Vec<_>>(),
        "historical_use_ids":p.rows().iter().map(|r|r.outcome().use_id().as_str()).collect::<Vec<_>>(),
        "authority":format!("{:?}",p.authority()),"full_issued_cohort":false,
        "fresh_parameter_CURRENT_observed":false})
}
fn consume(
    root: &Path,
    config: &Value,
    owner: &owner_setup::Owner,
    port: &mut port::Port,
    clock: &owner_setup::Clock,
) -> Result<Value> {
    let prefix = checked(owner.capture_accepted_prefix(&id("read-first-a")))?;
    let candidate = prefix.candidate();
    let credit = original_json(config, "credit")?;
    let read = original_json(config, "read")?;
    let episode = original_json(config, "episode")?;
    let counts = prefix.counts_at_observation();
    if prefix.use_count() != 1
        || counts.accepted() != 1
        || counts.expired() != 0
        || counts.abandoned() != 0
        || counts.open() != 0
        || prefix.authority() != AuthorityPosture::DENY_ALL
        || candidate.parameters().head_bytes() != original(config, "parent_head")?.as_slice()
        || candidate.candidate_head_bytes() != original(config, "candidate_head")?.as_slice()
        || candidate.parameters().identity().to_string() != episode["result"]["a_parent"]
        || episode["result"]["a_parent"] == episode["result"]["b_parent"]
        || candidate.outcome().use_id().as_str() != "read-first-a"
        || candidate.outcome().target_q24() != 0
        || candidate.outcome().target_q24() != read_target(&credit)?
        || candidate.consumption_key().to_string() != credit["consumption_key"]
        || candidate.use_material().value_q24()
            != i32::try_from(read["value_q24"].as_i64().ok_or("original read value")?)?
        || !candidate.captured_within_settlement_window()
        || !candidate.use_material().captured_within_original_window()
    {
        return Err("original actual first-parent accepted prefix binding".into());
    }
    files::save(&root.join("PREFIX.canonical"), prefix.canonical_bytes())?;
    files::save(
        &root.join("PARENT_HEAD.raw"),
        candidate.parameters().head_bytes(),
    )?;
    files::save(
        &root.join("PARENT_SOURCE.raw"),
        candidate.parameters().source_material(),
    )?;
    files::save(
        &root.join("CANDIDATE_HEAD.raw"),
        candidate.candidate_head_bytes(),
    )?;
    let input = MemDirectLossInputV1::from_accepted_prefix(prefix, LIBRARY.parse()?)?;
    checked(owner.require_accepted_prefix_current(input.prefix()))?;
    files::save_json(
        &root.join("PREFIX_BEFORE.json"),
        &prefix_view(input.prefix()),
    )?;
    clock.check()?;
    let raw = checked(input.request().dispatch(port))?;
    files::save_json(
        &root.join("NATIVE_RETURN.json"),
        &json!({"status":raw.status,
        "input_before":raw.input_before,"input_after":raw.input_after,
        "output_before":raw.output_before,"output_after":raw.output_after,
        "workspace_before":raw.workspace_before,"workspace_after":raw.workspace_after}),
    )?;
    checked(owner.require_accepted_prefix_current(input.prefix()))?;
    let after = checked(owner.capture_accepted_prefix(&id("read-first-a")))?;
    if &after != input.prefix() {
        return Err("owner prefix changed across one dispatch".into());
    }
    files::save_json(&root.join("PREFIX_AFTER.json"), &prefix_view(&after))?;
    let receipt = input.validate_return(&raw)?;
    if receipt.authority() != AuthorityPosture::DENY_ALL {
        return Err("numerical authority".into());
    }
    clock.check()?;
    Ok(json!({"prefix":prefix_view(input.prefix()),
        "full_head_decoder":true,"actual_candidate_encoder_bytes_equal":true,
        "before_loss_numerator_q48":input.before_loss_numerator_q48().to_string(),
        "after_loss_numerator_q48":input.after_loss_numerator_q48().to_string(),
        "actual_delta_numerator_q48":receipt.numerical().numerator_q48(),
        "decreased_on_this_exact_prefix":receipt.numerical().decreased_on_exact_set(),
        "authority":format!("{:?}",receipt.authority()),"candidate_adoptions":0,
        "independent_task_benefit":false,"NDU":false,"RSI":false}))
}
fn read_target(credit: &Value) -> Result<i32> {
    Ok(i32::try_from(
        credit["target_q24"].as_i64().ok_or("original target")?,
    )?)
}
#[test]
#[ignore = "one actual retained prefix requires a separate root GO and fixed original artifacts"]
fn mem_exact_loss_one_retained_accepted_prefix() -> Result<()> {
    let clock = owner_setup::Clock::begin()?;
    let config_path = PathBuf::from(std::env::var("HEPTA_MEM_EXACT_PREFIX_CONFIG")?);
    let config_sha: Digest32 = std::env::var("HEPTA_MEM_EXACT_PREFIX_CONFIG_SHA256")?.parse()?;
    let go_path = PathBuf::from(std::env::var("HEPTA_MEM_EXACT_PREFIX_GO")?);
    let go_sha: Digest32 = std::env::var("HEPTA_MEM_EXACT_PREFIX_GO_SHA256")?.parse()?;
    let config_raw = files::read_bounded(&config_path, 65536)?;
    let go_raw = files::read_bounded(&go_path, 32768)?;
    if Digest32::of_bytes(&config_raw) != config_sha || Digest32::of_bytes(&go_raw) != go_sha {
        return Err("actual input/GO FilePin".into());
    }
    let config: Value = serde_json::from_slice(&config_raw)?;
    let go: Value = serde_json::from_slice(&go_raw)?;
    checked_inputs(&config)?;
    let binary = files::read_bounded(&std::env::current_exe()?, 256 * 1024 * 1024)?;
    if go["schema"] != "hepta.mem.exact-loss.prefix-go.v1"
        || go["decision"] != "GO"
        || go["config_sha256"] != config_sha.to_string()
        || go["caller_binary_sha256"] != Digest32::of_bytes(&binary).to_string()
        || go["caller_binary_sha256"] != config["caller_binary"]["sha256"]
        || go["native_call_cap"] != 1
        || go["old_kernels"] != 0
        || go["Reader"] != 0
        || go["candidate_adoptions"] != 0
        || go["source_manifest_sha256"] != SOURCE
        || go["library_sha256"] != LIBRARY
    {
        return Err("separate one-prefix actual root GO".into());
    }
    drop(binary);
    let root = PathBuf::from(files::field(&config, "output_root")?);
    if !root.is_absolute() || root.try_exists()? {
        return Err("new absolute evidence root".into());
    }
    files::create_dir(&root)?;
    files::save(&root.join("CONFIG.raw"), &config_raw)?;
    files::save(&root.join("ROOT_GO.raw"), &go_raw)?;
    clock.retain(&root)?;
    let owner_path = PathBuf::from(files::field(&config, "original_owner")?);
    let parameter_path = PathBuf::from(files::field(&config, "original_parameter_artifacts")?);
    let owner_before = evidence::tree(&owner_path)?;
    let parameters_before = evidence::tree(&parameter_path)?;
    if evidence::tree_identity(&owner_before) != original_json(&config, "owner_manifest")?
        || evidence::tree_identity(&parameters_before)
            != original_json(&config, "parameter_manifest")?
        || original_json(&config, "clock")?["epoch"] != clock.epoch
        || original_json(&config, "clock")?["epoch_digest"] != clock.digest.to_string()
        || original_json(&config, "terminal")?["status"] != "PASS"
    {
        return Err("original owner/parameter trees or original epoch differ".into());
    }
    let copied = root.join("owner-copy");
    owner_setup::copy_tree(&copied, &owner_before)?;
    let original_config = original_json(&config, "config")?;
    let library = |kind: &str| -> Result<Digest32> {
        Ok(files::field(&original_config["libraries"][kind], "sha256")?.parse()?)
    };
    let libraries = checked(CellMemCreditLibrariesV1::new(
        library("memory")?,
        library("quarter")?,
        library("trace")?,
    ))?;
    let mut port = port::Port::new(
        config.clone(),
        root.join("one-native"),
        clock.clone(),
        go_sha,
        config_sha,
    )?;
    let mut owner = None;
    files::save_json(
        &root.join("PREFIX_ATTEMPT_BEGIN.json"),
        &json!({
        "original_checker_sha256":OLD_CHECK,"original_tree":evidence::tree_identity(&owner_before),
        "parameter_tree":evidence::tree_identity(&parameters_before),
        "native_call_interval_if_no_terminal":[0,1],"selected_use":"read-first-a",
        "max_new_native_calls":1,"automatic_retry":false,"fresh_parameter_CURRENT_observed":false}),
    )?;
    let actual = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| -> Result<Value> {
        let opened = owner_setup::open(&copied, clock.clone(), libraries)?;
        if evidence::tree(&copied)? != owner_before {
            return Err("cold open changed copied original".into());
        }
        owner = Some(opened);
        let held = owner.as_ref().ok_or("actual reopened owner")?;
        let usage = evidence::usage(held)?;
        if usage["native_lower"] != 21 || usage["native_upper"] != 21 || usage["pending"] != false {
            return Err("original completed native21 owner".into());
        }
        files::save_json(&root.join("OWNER_BEFORE.json"), &usage)?;
        consume(&root, &config, held, &mut port, &clock)
    }));
    let actual: Result<Value> = match actual {
        Ok(value) => value,
        Err(_) => Err("prefix evaluation panicked; originals retained; no retry".into()),
    };
    let state_guard = (|| -> Result<Value> {
        checked_inputs(&config)?;
        if files::read_bounded(&config_path, 65536)? != config_raw
            || files::read_bounded(&go_path, 32768)? != go_raw
            || evidence::tree(&owner_path)? != owner_before
            || evidence::tree(&parameter_path)? != parameters_before
            || evidence::tree(&copied)? != owner_before
        {
            return Err("post-attempt original/copied source frontier differs".into());
        }
        let held = owner.as_ref().ok_or("no actual owner observation")?;
        let prefix = checked(held.capture_accepted_prefix(&id("read-first-a")))?;
        checked(held.require_accepted_prefix_current(&prefix))?;
        let usage = evidence::usage(held)?;
        if usage["native_lower"] != 21 || usage["native_upper"] != 21 || usage["pending"] != false {
            return Err("historical owner native usage changed".into());
        }
        files::save_json(&root.join("OWNER_AFTER.json"), &usage)?;
        Ok(json!({"owner_usage":usage,"prefix":prefix_view(&prefix),
            "original_and_copy_unchanged":true,"parameter_artifact_tree_unchanged":true}))
    })();
    if port.attempted {
        port.observe_child_bound();
    }
    let lower = port.confirmed_lower_bound();
    let upper = if state_guard.is_ok() && !port.source_or_child_bound_unknown {
        Some(u64::from(port.attempted))
    } else {
        None
    };
    let passed = actual.is_ok()
        && state_guard.is_ok()
        && lower == 1
        && upper == Some(1)
        && clock.check().is_ok();
    files::save_json(
        &root.join("RESULT.json"),
        &json!({
        "schema":"hepta.mem.exact-loss.retained-prefix-result.v1","status":if passed{"PASS"}else{"FAIL"},
        "actual":actual.as_ref().ok(),"error":actual.as_ref().err().map(std::string::ToString::to_string),
        "state_after":state_guard.as_ref().ok(),
        "state_error":state_guard.as_ref().err().map(std::string::ToString::to_string),
        "native_call_interval":[Some(lower),upper],"attempted":port.attempted,
        "source_or_child_bound_unknown":port.source_or_child_bound_unknown,
        "source_manifest_sha256":SOURCE,"library_sha256":LIBRARY,
        "new_compiler_f0":0,"old_kernels":0,"Reader":0,"training":0,"candidate_adoptions":0,
        "scope":"one historical accepted prefix of explicit artificial outcomes; no fresh parameter CURRENT",
        "automatic_retry":false,"original_deadline_ns":clock.deadline_ns,
        "wall_ns_before_result":clock.elapsed_ns().to_string(),"parent_cpu_ns":null,
        "cost_scope":"native and child intervals are nested in this observation; outer h covers launch/exit",
        "final_write_tail_unmeasured":true}),
    )?;
    let observed = files::monotonic_ns()?;
    let timely = clock.check().is_ok();
    files::save_json(
        &root.join("TERMINAL.json"),
        &json!({
        "status":if passed&&timely{"PASS"}else{"FAIL"},"original_deadline_ns":clock.deadline_ns,
        "observed_monotonic_ns":observed,"wall_ns_before_terminal":clock.elapsed_ns().to_string(),
        "result_sha256":Digest32::of_bytes(&files::read_bounded(&root.join("RESULT.json"),65536)?).to_string(),
        "native_call_interval":[Some(lower),upper],"automatic_retry":false,
        "terminal_write_and_exit_require_outer_receipt":true}),
    )?;
    drop(owner);
    if passed && timely {
        Ok(())
    } else {
        Err("original one-prefix attempt did not complete".into())
    }
}
