//! CLI orchestration only. All scientific execution still needs a separately
//! frozen wrapper, actual artifact pins, resource contract and explicit GO.
use super::clock::Clock;
use super::contract::FilePin;
use super::contract::HeadInput;
use super::contract::Invocation;
use super::contract::Mode;
use super::contract::PRODUCT_HEAD;
use super::contract::SharedProfile;
use super::files;
use super::head::Head;
use super::ledger::Ledger;
use super::owned;
use super::publication;
use super::train;
use anyhow::Result;
use anyhow::anyhow;
use anyhow::ensure;
use codex_hepta_infer_worker_host::SequenceReaderRuntimeV1;
use serde_json::Value;
use serde_json::json;

pub fn run() -> Result<()> {
    let arguments: Vec<_> = std::env::args_os().skip(1).collect();
    ensure!(
        arguments.len() == 4 && arguments[0] == "--input" && arguments[2] == "--input-sha256",
        "usage: learn_r1_a2 --input exact.json --input-sha256 SHA256"
    );
    let path = std::path::PathBuf::from(&arguments[1]);
    let pin = FilePin {
        bytes: std::fs::symlink_metadata(&path)?.len(),
        path,
        sha256: arguments[3]
            .to_str()
            .ok_or_else(|| anyhow!("UTF-8 digest"))?
            .to_owned(),
    };
    let raw = files::read(&pin, 1_048_576)?;
    let input: Invocation = serde_json::from_slice(&raw)?;
    input.validate()?;
    let clock = Clock::bind(input.clock.clone())?;
    let mut ledger = Ledger::create(&input, clock)?;
    ledger.account_read(raw.len() as u64, 0)?;
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        execute(&input, &mut ledger)
    }))
    .unwrap_or_else(|panic| {
        let message = panic
            .downcast_ref::<String>()
            .map(String::as_str)
            .or_else(|| panic.downcast_ref::<&str>().copied())
            .unwrap_or("non-string panic");
        Err(anyhow!("research host panic: {message}; no retry"))
    });
    ledger.finish(result)
}
fn execute(input: &Invocation, ledger: &mut Ledger) -> Result<Value> {
    let profile_raw = files::read(&input.profile, 65_536)?;
    ledger.account_read(profile_raw.len() as u64, 0)?;
    let profile: SharedProfile = serde_json::from_slice(&profile_raw)?;
    profile.validate()?;
    ensure!(
        profile.seeds.contains(&input.seed),
        "one of the eight shared-profile seeds"
    );
    let now = ledger.clock().sample()?;
    ensure!(
        now.unix_ms >= profile.owner_valid_from_unix_ms
            && now.unix_ms < profile.owner_expires_unix_ms,
        "original study artifact horizon"
    );
    files::create(
        &ledger.root().join("SHARED_PROFILE.bytes"),
        &profile_raw,
        65_536,
    )?;
    let producer_source = files::read(&profile.parameter_producer_source, 8 * 1_048_576)?;
    ledger.account_read(producer_source.len() as u64, 0)?;
    let normalizer_receipt = files::read(&profile.normalizer_fit_receipt, 1_048_576)?;
    ledger.account_read(normalizer_receipt.len() as u64, 0)?;
    // This verifies the frozen receipt bytes, not the claimed fit semantics.
    // The independent curator/checker owns T1-only fitting and global reuse.
    let mut sources = Vec::new();
    for selected in profile.encodings.pins() {
        ledger.clock().sample()?;
        let bytes = files::read(selected, 1_048_576)?;
        ledger.account_read(bytes.len() as u64, 0)?;
        sources.push(bytes);
    }
    let source_bytes: [Vec<u8>; 6] = sources
        .try_into()
        .map_err(|_| anyhow!("six original encodings"))?;
    let runtime = SequenceReaderRuntimeV1::bootstrap(input.executable_sha256.parse()?)?;
    files::json(
        &ledger.root().join("RUNTIME_AND_SOURCE.json"),
        &json!({
            "product_source_head":PRODUCT_HEAD,
            "actual_executable_sha256":runtime.executable_digest().to_string(),
            "actual_reader_source_fingerprint":runtime.source_fingerprint().to_string(),
            "runtime_digest":runtime.runtime_digest().to_string(),
            "software_device_profile_digest":runtime.device_profile_digest().to_string(),
            "selected_a2_source_manifest_sha256":input.frozen_source_manifest_sha256,
            "a2_source_pin_validation_owner":"the separately frozen outer execution wrapper",
            "shared_profile_pin":input.profile,"six_encoding_files":profile.encodings,
            "normalizer_fit_receipt_pin":profile.normalizer_fit_receipt,
            "actual_parameter_producer_source_pin":profile.parameter_producer_source,
            "normalizer_fit_semantics_checked_here":false,
            "actual_normalizer_receipt_bytes":normalizer_receipt.len(),
            "raw_dataset_files_or_labels_opened_here":false,
            "preprocessed_training_or_evaluation_features_received":true,
            "upstream_encoder_or_adapter_forward_calls":0,
            "original_clock":ledger.clock().input(),
            "source_kind":profile.source_kind,
        }),
        32_768,
    )?;
    let head = match &input.head {
        HeadInput::File { artifact } => Head::load(artifact, &profile, ledger)?,
        HeadInput::Owner { selection } => {
            let bytes = publication::read_original_head(selection, input, &profile, ledger)?;
            Head::from_owned_bytes(bytes, &profile, ledger)?
        }
    };
    ledger.clock().sample()?;
    match input.mode {
        Mode::TrainBatch => train::run(input, &profile, &head, ledger),
        Mode::OwnedChunk => {
            let runtime_host = tokio::runtime::Builder::new_multi_thread()
                .worker_threads(1)
                .enable_all()
                .max_blocking_threads(1)
                .build()?;
            // Drop waits for the original blocking worker. There is no
            // shutdown_timeout, detached worker, automatic retry or new owner.
            runtime_host.block_on(owned::run(
                input,
                &profile,
                &head,
                &source_bytes,
                &runtime,
                ledger,
            ))
        }
        Mode::OwnerHeadReadback => Ok(json!({
            "scope":"original Artifact Owner CURRENT and exact payload readback; no adoption authority",
            "actual_head_identity":head.identity,"raw_head_path":"SELECTED_HEAD.bytes",
            "reader_calls":0,"native_calls":0,"same_full_json_bytes":true,
            "next_use_requires_a_separate_complete_original_R1_owned_chunk":true,
        })),
    }
}
