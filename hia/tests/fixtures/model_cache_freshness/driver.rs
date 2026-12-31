//! Six-profile whole-object oracle, calling the complete original cache source.
mod cache;
mod clock;
mod file_observer;
#[cfg(feature = "hia-native")]
mod hia_native_model_cache_freshness;
mod numeric_reference;

use cache::FileModelsCache;
use cache::ModelsCache;
use cache::ModelsCacheEntry;
use clock::Instant;
use serde::Deserialize;
use serde_json::json;
use serde_json::Value;
use std::fs;
use std::io::BufRead;
use std::io::Write;
use std::path::Path;
use std::time::Duration;

#[derive(Debug, Deserialize)]
struct Case {
    id: String,
    operation: String,
    #[serde(default)]
    entry: Value,
    #[serde(default)]
    fetched: Option<Instant>,
    #[serde(default)]
    ttl_seconds: u64,
    #[serde(default)]
    ttl_nanoseconds: u32,
    #[serde(default)]
    expected_version: String,
    #[serde(default)]
    clock: Vec<Instant>,
    #[serde(default)]
    setup: Option<file_observer::Setup>,
    #[serde(default)]
    request_words: Vec<u64>,
}

fn decode_entry(case: &Case) -> ModelsCacheEntry {
    let mut value = case.entry.clone();
    if let Some(fetched) = case.fetched {
        let timestamp =
            codex_utils_time::Timestamp::from_timestamp(fetched.seconds, fetched.nanoseconds)
                .expect("fixture timestamp is supported by the actual Rust type");
        value["fetched_at"] = serde_json::to_value(timestamp).unwrap();
    }
    serde_json::from_value(value).expect("fixture is a complete real ModelsCacheEntry")
}

fn result_error(error: cache::ModelsCacheError) -> Value {
    json!({"kind": "error", "display": error.to_string(), "debug": format!("{error:?}")})
}

fn run_object(case: &Case, root: &Path, runtime: &tokio::runtime::Runtime) -> Value {
    assert!(case.ttl_nanoseconds < 1_000_000_000);
    let entry = decode_entry(case);
    let ttl = Duration::new(case.ttl_seconds, case.ttl_nanoseconds);
    let path = file_observer::prepare(
        root,
        case.setup.as_ref().expect("whole-object setup"),
        &entry,
    );
    let before = file_observer::snapshot(root);
    let cache = FileModelsCache::new(path, ttl);
    let entry_before = serde_json::to_value(&entry).unwrap();
    let cache_before = format!("{cache:?}");
    clock::begin(&case.clock);
    let result = match case.operation.as_str() {
        "freshness" => json!({"kind": "freshness", "value": cache::oracle_is_fresh(&entry, ttl)}),
        "load" => match runtime.block_on(cache.load(&case.expected_version)) {
            Ok(value) => json!({"kind": "ok", "value": value}),
            Err(error) => result_error(error),
        },
        "refresh" => match runtime.block_on(cache.refresh_ttl(&case.expected_version)) {
            Ok(()) => json!({"kind": "ok"}),
            Err(error) => result_error(error),
        },
        "store" => match runtime.block_on(cache.store(&entry)) {
            Ok(()) => json!({"kind": "ok"}),
            Err(error) => result_error(error),
        },
        other => panic!("unsupported object operation {other}"),
    };
    let calls = clock::finish();
    assert_eq!(calls.exhausted_reads, 0, "clock sequence exhausted");
    let after = file_observer::snapshot(root);
    let answer = json!({
        "id": case.id,
        "operation": case.operation,
        "result": result,
        "entry_before": entry_before,
        "entry_after": serde_json::to_value(&entry).unwrap(),
        "cache_before": cache_before,
        "cache_after": format!("{cache:?}"),
        "files_before": before,
        "files_after": after,
        "clock": calls
    });
    fs::remove_dir_all(root).unwrap();
    answer
}

fn main() {
    let arguments: Vec<_> = std::env::args_os().collect();
    assert_eq!(
        arguments.len(),
        4,
        "input, output, and isolated case directory"
    );
    let input = fs::File::open(&arguments[1]).unwrap();
    let mut output = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&arguments[2])
        .unwrap();
    let case_root = Path::new(&arguments[3]);
    assert!(!case_root.exists(), "case directory must be new");
    clock::actual_time_source_probe();
    let runtime = tokio::runtime::Builder::new_current_thread()
        .build()
        .unwrap();
    let mut cases = 0_usize;
    let mut objects = 0_usize;
    let mut numeric = 0_usize;
    for line in std::io::BufReader::new(input).lines() {
        let line = line.unwrap();
        let case: Case = serde_json::from_str(&line).unwrap();
        let answer = if case.operation == "numeric" {
            numeric += 1;
            json!({
                "id": case.id,
                "operation": case.operation,
                "answer": numeric_reference::evaluate(&case.request_words)
            })
        } else {
            objects += 1;
            run_object(&case, case_root, &runtime)
        };
        serde_json::to_writer(&mut output, &answer).unwrap();
        output.write_all(b"\n").unwrap();
        cases += 1;
    }
    output.sync_all().unwrap();
    assert!(objects > 0 && numeric > 0);
    println!(
        "model_cache_whole_object={}",
        json!({
            "passed": true, "cases": cases, "whole_object_cases": objects,
            "numeric_reference_cases": numeric, "actual_realtime_interposition_probed": true,
            "complete_real_object_outputs_written": true
        })
    );
}
