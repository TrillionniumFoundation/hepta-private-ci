//! Real bounded Python transport failures; no observed programme is re-executed.
use super::*;
use crate::cell_semantic_wire::require_digest;
use std::collections::BTreeMap;
use std::time::Duration;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SourceConfig {
    schema: String,
    python: PathBuf,
    python_sha256: String,
    project_root: PathBuf,
    source_pins: BTreeMap<PathBuf, String>,
    runtime_sha256: String,
    maximum_elapsed_seconds: u64,
}

#[test]
#[ignore = "three real pinned Python children; no accepted update or programme execution"]
fn original_child_failures_preserve_exact_input_and_synchronous_exit() -> Result<()> {
    let input = std::env::var("HEPTA_EVENT_MEMORY_SOURCE_CONFIG")?;
    let config: SourceConfig = serde_json::from_slice(&std::fs::read(&input)?)?;
    assert_eq!(config.schema, "hepta.event-memory-host-config.v1");
    let config = EventMemoryProcessConfigV1 {
        python: config.python,
        python_sha256: require_digest(&config.python_sha256)?,
        project_root: config.project_root,
        source_pins: config
            .source_pins
            .into_iter()
            .map(|(p, h)| Ok((p, require_digest(&h)?)))
            .collect::<Result<_>>()?,
        runtime_sha256: require_digest(&config.runtime_sha256)?,
        maximum_elapsed: Duration::from_secs(config.maximum_elapsed_seconds),
    };
    let directory = PathBuf::from(std::env::var("HEPTA_EVENT_MEMORY_PROCESS_TEST_ROOT")?);
    std::fs::create_dir(&directory)?;
    let identity: serde_json::Value = serde_json::from_slice(&std::fs::read(
        Path::new(&input).with_file_name("IDENTITY.json"),
    )?)?;
    // Over one pipe capacity, but invalid empty sources prevent an update.
    let request = serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.event-memory-live-import-request.v1", "transaction_id":"transport-failure-only",
        "mode":"identity", "legacy_checkpoint_sha256":"53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99",
        "expected_source_identity":identity,
        "prior_checkpoint":{"utf8":"x".repeat(200_000),"sha256":"0".repeat(64)}, "sources":[], "operations":[]
    }))?;
    let abandoned = directory.join("no-input");
    let worker = PreparedEventMemoryWorkerV1::prepare(&config, &abandoned)?;
    drop(worker);
    let record: serde_json::Value =
        serde_json::from_slice(&std::fs::read(abandoned.join("ABANDONED.json"))?)?;
    assert!(record["wait"]["Ok"].is_string());
    assert!(!abandoned.join("REQUEST.json").exists());
    assert!(std::fs::read(abandoned.join("stdout.json"))?.is_empty());

    let refused = directory.join("source-refusal");
    let calls = std::cell::Cell::new(0_usize);
    let captured =
        PreparedEventMemoryWorkerV1::prepare(&config, &refused)?.submit(&request, || {
            calls.set(calls.get() + 1);
            if calls.get() >= 3 {
                return Err("actual current-source callback refused".into());
            }
            Ok(())
        })?;
    let terminal: EventMemoryProcessTerminalV1 = serde_json::from_slice(&captured.terminal)?;
    assert!(
        terminal
            .refusal
            .as_deref()
            .is_some_and(|v| v.contains("callback refused"))
    );
    assert!(terminal.input_bytes_sent > 0 && terminal.input_bytes_sent < request.len() as u64 + 65);
    assert_eq!(captured.request, request);
    assert_eq!(std::fs::read(refused.join("REQUEST.json"))?, request);
    assert!(!refused.join("ABANDONED.json").exists());

    let failed = directory.join("child-rejection");
    let captured =
        PreparedEventMemoryWorkerV1::prepare(&config, &failed)?.submit(&request, || Ok(()))?;
    let terminal: EventMemoryProcessTerminalV1 = serde_json::from_slice(&captured.terminal)?;
    assert_eq!(
        (terminal.exit_code, terminal.signal, terminal.refusal),
        (Some(1), None, None)
    );
    assert_eq!(terminal.input_bytes_sent, request.len() as u64 + 65);
    let reply: serde_json::Value = serde_json::from_slice(&captured.stdout)?;
    assert_eq!(reply["status"], "FAILED");
    assert_eq!(reply["native_authority"], false);
    assert_eq!(reply["checkpoint_utf8"], serde_json::Value::Null);
    assert!(PreparedEventMemoryWorkerV1::prepare(&config, &failed).is_err());
    assert_eq!(
        std::fs::read(failed.join("TERMINAL.json"))?,
        captured.terminal
    );
    println!(
        "new_children=3 accepted_updates=0 new_candidate_programs=0 model_forwards=0 rights=DENY_ALL"
    );
    Ok(())
}
