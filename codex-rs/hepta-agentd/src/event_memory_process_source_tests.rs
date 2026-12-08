use super::*;
use crate::cell_semantic_wire::require_digest;
use serde::Deserialize;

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

fn original_config() -> Result<EventMemoryProcessConfigV1> {
    let path = std::env::var("HEPTA_EVENT_MEMORY_SOURCE_CONFIG")?;
    let config: SourceConfig = serde_json::from_slice(&std::fs::read(path)?)?;
    if config.schema != "hepta.event-memory-host-config.v1" {
        return Err("exact host source configuration required".into());
    }
    Ok(EventMemoryProcessConfigV1 {
        python: config.python,
        python_sha256: require_digest(&config.python_sha256)?,
        project_root: config.project_root,
        source_pins: config
            .source_pins
            .into_iter()
            .map(|(path, sha)| Ok((path, require_digest(&sha)?)))
            .collect::<Result<_>>()?,
        runtime_sha256: require_digest(&config.runtime_sha256)?,
        maximum_elapsed: Duration::from_secs(config.maximum_elapsed_seconds),
    })
}

#[test]
#[ignore = "stages the complete pinned actual Python implementation; executes no child"]
fn private_source_staging_keeps_recovery_independent_and_refuses_replacement() -> Result<()> {
    let mut config = original_config()?;
    let folder = tempfile::tempdir()?;
    let attempt = folder.path().join("original");
    config.stage_new(&attempt)?;
    let original_manifest = std::fs::read(attempt.join("SOURCE.json"))?;
    config.check_original_package(&attempt)?;
    assert!(config.stage_new(&attempt).is_err());
    assert_eq!(
        std::fs::read(attempt.join("SOURCE.json"))?,
        original_manifest
    );

    // A later development checkout is not the source of an already executed attempt.
    config.project_root = folder.path().join("missing-later-checkout");
    config.check_original_package(&attempt)?;
    assert!(
        config
            .stage_new(&folder.path().join("replacement"))
            .is_err()
    );
    assert!(!folder.path().join("replacement").exists());

    // The original private implementation must still match every frozen file.
    let module = attempt
        .join("package")
        .join(PACKAGE)
        .join("event_memory_live_import.py");
    let mut changed = std::fs::read(&module)?;
    changed.extend_from_slice(b"\n# modified after staging\n");
    std::fs::write(&module, changed)?;
    assert!(config.check_original_package(&attempt).is_err());

    config.source_pins.insert(
        PathBuf::from("../outside.py"),
        Digest32::of_bytes(b"unused"),
    );
    assert!(config.validate().is_err());
    println!(
        "complete_private_sources={} new_children=0 new_candidate_programs=0 new_updates=0 rights=DENY_ALL",
        config.source_pins.len() - 1
    );
    Ok(())
}
