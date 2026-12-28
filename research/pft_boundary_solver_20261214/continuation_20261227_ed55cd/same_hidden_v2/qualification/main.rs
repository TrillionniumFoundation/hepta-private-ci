//! Original hidden-cache qualification through the actual composed Agentd helper.
//! The Agentd helper is compiled verbatim; the Agentd actor is not started.

#[path = "../../hepta-agentd/src/pft_vocabulary_shard_adapter.rs"]
mod adapter;
use adapter as pft_vocabulary_shard_adapter;
#[path = "../../hepta-agentd/src/pft_vocabulary_feature_adapter.rs"]
mod feature_adapter;
use feature_adapter as pft_vocabulary_feature_adapter;
mod feature_rejections;
mod head_rejections;
mod rejections;
#[path = "../../hepta-agentd/src/pft_vocabulary_same_hidden_adapter.rs"]
mod same_hidden;

use std::error::Error;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::str::FromStr;
use std::time::Instant;

use codex_hepta_learning_artifacts::PftBoundaryBindingV1;
use codex_hepta_learning_artifacts::PftParameterShardRetentionReceiptV1;
use codex_hepta_neuron::PFT_HIDDEN_WIDTH_V1;
use codex_hepta_neuron::PFT_VOCABULARY_V1;
use codex_hepta_neuron::PftVocabularyCorrectionPinV1;
use codex_hepta_neuron::PftVocabularyFeatureProducerV1;
use codex_hepta_neuron::PftVocabularyHeadPinV1;
use codex_hepta_neuron::PftVocabularyHeadProducerV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

type Result<T> = std::result::Result<T, Box<dyn Error>>;

fn digest(value: &Value, key: &str) -> Result<Digest32> {
    Ok(Digest32::from_str(
        value[key].as_str().ok_or("missing digest string")?,
    )?)
}

fn checked_read(path: &Path, bytes: u64, expected: Digest32) -> Result<Vec<u8>> {
    let mut file = File::open(path)?;
    if file.metadata()?.len() != bytes || bytes > 96 * 50_304 * 8 {
        return Err("input length rejected".into());
    }
    let mut out = Vec::new();
    Read::by_ref(&mut file)
        .take(bytes + 1)
        .read_to_end(&mut out)?;
    if out.len() as u64 != bytes || Digest32::of_bytes(&out) != expected {
        return Err("input bytes rejected".into());
    }
    Ok(out)
}

fn decode_f64(bytes: &[u8]) -> Result<Vec<f64>> {
    if !bytes.len().is_multiple_of(8) {
        return Err("F64 width rejected".into());
    }
    bytes
        .chunks_exact(8)
        .map(|chunk| Ok(f64::from_le_bytes(chunk.try_into()?)))
        .collect()
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 4 {
        return Err(
            "usage: qualifier PROFILE_DIRECTORY PREPARED_DIRECTORY HEAD_FILE OUTPUT_DIRECTORY"
                .into(),
        );
    }
    let profile_dir = Path::new(&args[0]);
    let data_dir = Path::new(&args[1]);
    let head_file = Path::new(&args[2]);
    let output_dir = Path::new(&args[3]);
    let started = Instant::now();
    let profile: Value = serde_json::from_slice(&std::fs::read(profile_dir.join("PIN.json"))?)?;
    let pin = PftVocabularyCorrectionPinV1 {
        manifest_digest: digest(&profile["pin"], "manifest_digest")?,
        base_checkpoint_digest: digest(&profile["pin"], "base_checkpoint_digest")?,
        feature_contract_digest: digest(&profile["pin"], "feature_contract_digest")?,
        vocabulary_digest: digest(&profile["pin"], "vocabulary_digest")?,
        owner_payload_digests: [
            digest(&profile["pin"], "owner_0_payload_digest")?,
            digest(&profile["pin"], "owner_1_payload_digest")?,
        ],
    };
    for (name, expected) in [
        ("FEATURE_CONTRACT.json", pin.feature_contract_digest),
        ("VOCABULARY_CONTRACT.json", pin.vocabulary_digest),
    ] {
        if Digest32::of_bytes(&std::fs::read(profile_dir.join(name))?) != expected {
            return Err("declared feature or vocabulary identity rejected".into());
        }
    }
    let b = &profile["binding"];
    let binding = PftBoundaryBindingV1 {
        operation_id: StableId::new(b["operation_id"].as_str().ok_or("operation id")?)?,
        request_digest: digest(b, "request_digest")?,
        training_code_digest: digest(b, "training_code_digest")?,
        runtime_tuple_digest: digest(b, "runtime_tuple_digest")?,
        graph_digest: digest(b, "graph_digest")?,
        variable_metric_digest: digest(b, "variable_metric_digest")?,
        residual_metric_digest: digest(b, "residual_metric_digest")?,
        variable_layout_digest: digest(b, "variable_layout_digest")?,
        batch_measure_digest: digest(b, "batch_measure_digest")?,
        base_checkpoint_digest: digest(b, "base_checkpoint_digest")?,
        dataset_digest: digest(b, "dataset_digest")?,
        boundary_digest: digest(b, "boundary_digest")?,
        target_generation: Generation::new(b["target_generation"].as_u64().ok_or("generation")?)?,
        outer_step_budget: b["outer_step_budget"].as_u64().ok_or("step budget")?,
        logical_owners: b["logical_owners"].as_u64().ok_or("owners")?.try_into()?,
        trainable_parameters: b["trainable_parameters"].as_u64().ok_or("parameters")?,
    };
    let manifest = checked_read(
        &profile_dir.join("READER_MANIFEST.bin"),
        /*bytes*/ 342,
        pin.manifest_digest,
    )?;
    let receipt = PftParameterShardRetentionReceiptV1 {
        binding: binding.clone(),
        manifest_digest: pin.manifest_digest,
    };
    let legacy_model = adapter::load_pft_vocabulary_from_authorized_files_v1(
        &binding,
        &pin,
        &manifest,
        &receipt,
        vec![
            File::open(data_dir.join("owner_0.f64le.bin"))?,
            File::open(data_dir.join("owner_1.f64le.bin"))?,
        ],
    )?;
    let head_pin = PftVocabularyHeadPinV1 {
        base_checkpoint_digest: pin.base_checkpoint_digest,
        vocabulary_digest: pin.vocabulary_digest,
        head_tensor_digest: Digest32::from_str(
            "c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6",
        )?,
    };
    let model = same_hidden::load_pft_vocabulary_same_hidden_v1(
        &binding,
        &pin,
        &head_pin,
        &manifest,
        &receipt,
        vec![
            File::open(data_dir.join("owner_0.f64le.bin"))?,
            File::open(data_dir.join("owner_1.f64le.bin"))?,
        ],
        same_hidden::PftVocabularySameHiddenFilesV1 {
            features: feature_adapter::PftVocabularyFeatureFilesV1 {
                feature_contract: File::open(profile_dir.join("FEATURE_CONTRACT.json"))?,
                basis: File::open(profile_dir.join("basis.f64le.bin"))?,
            },
            base_head: File::open(head_file)?,
        },
    )?;
    let load_seconds = started.elapsed().as_secs_f64();
    let prepared: Value = serde_json::from_slice(&std::fs::read(data_dir.join("PREPARED.json"))?)?;
    let base_bytes = checked_read(
        &data_dir.join("base.f64le.bin"),
        /*bytes*/ (96 * PFT_VOCABULARY_V1 * 8) as u64,
        digest(&prepared["files"]["base.f64le.bin"], "sha256")?,
    )?;
    let base_rows = decode_f64(&base_bytes)?;
    let hidden_bytes = checked_read(
        &data_dir.join("hidden.f32le.bin"),
        /*bytes*/ (96 * PFT_HIDDEN_WIDTH_V1 * 4) as u64,
        digest(&prepared["files"]["hidden.f32le.bin"], "sha256")?,
    )?;
    let hidden_rows = hidden_bytes
        .chunks_exact(4)
        .map(|word| Ok(f32::from_le_bytes(word.try_into()?)))
        .collect::<Result<Vec<_>>>()?;
    let mut output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output_dir.join("rust_hidden_logits.f64le.bin"))?;
    let mut phi_output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output_dir.join("rust_phi.f64le.bin"))?;
    let mut base_output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output_dir.join("rust_base.f64le.bin"))?;
    let evaluation = Instant::now();
    let mut row_hidden_digests = Vec::new();
    for (_cached_base, hidden) in base_rows
        .chunks_exact(PFT_VOCABULARY_V1)
        .zip(hidden_rows.chunks_exact(PFT_HIDDEN_WIDTH_V1))
    {
        let output_row = model.forward_hidden(hidden)?;
        if output_row.base().hidden_digest() != output_row.corrected().features.hidden_digest()
            || output_row.base().head_tensor_digest() != head_pin.head_tensor_digest
        {
            return Err("same-hidden binding mismatch".into());
        }
        for value in output_row.base().logits() {
            base_output.write_all(&value.to_le_bytes())?;
        }
        let logits = &output_row.corrected().prediction;
        let features = &output_row.corrected().features;
        if logits.authority != AuthorityPosture::DENY_ALL
            || logits.manifest_digest != pin.manifest_digest
            || logits.input_binding_digest != pin.input_binding_digest()
            || logits.logits.len() != PFT_VOCABULARY_V1
            || features.feature_contract_digest() != pin.feature_contract_digest
            || features.base_checkpoint_digest() != pin.base_checkpoint_digest
        {
            return Err("composed output contract rejected".into());
        }
        for value in &logits.logits {
            output.write_all(&value.to_le_bytes())?;
        }
        for value in features.values() {
            phi_output.write_all(&value.to_le_bytes())?;
        }
        row_hidden_digests.push(features.hidden_digest().to_string());
    }
    output.sync_all()?;
    phi_output.sync_all()?;
    base_output.sync_all()?;
    let evaluation_seconds = evaluation.elapsed().as_secs_f64();
    let checks = rejections::run(&binding, &pin, &manifest, &receipt, data_dir, &legacy_model)?;
    let producer_checks = feature_rejections::run(
        &binding,
        &pin,
        &manifest,
        &receipt,
        profile_dir,
        data_dir,
        &legacy_model,
    )?;
    let document = std::fs::read(profile_dir.join("FEATURE_CONTRACT.json"))?;
    let basis = std::fs::read(profile_dir.join("basis.f64le.bin"))?;
    let producer =
        PftVocabularyFeatureProducerV1::load(&document, pin.feature_contract_digest, &basis)?;
    let mut fixture_output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output_dir.join("rust_fixture_phi.f64le.bin"))?;
    for first in [0.0_f32, 2.0_f32.powi(-10), 1_000_000.0_f32] {
        let mut hidden = [0.0_f32; PFT_HIDDEN_WIDTH_V1];
        hidden[0] = first;
        for value in producer.produce(&hidden)?.values() {
            fixture_output.write_all(&value.to_le_bytes())?;
        }
    }
    fixture_output.sync_all()?;
    let head_checks = head_rejections::run(
        &binding,
        &pin,
        &head_pin,
        &manifest,
        &receipt,
        profile_dir,
        data_dir,
        head_file,
        &model,
    )?;
    let rejections_passed = checks
        .values()
        .chain(producer_checks.values())
        .chain(head_checks.values())
        .all(|value| *value);
    let report = json!({
        "schema": "pft.same-hidden-rust-qualification.v1",
        "head_rejections": head_checks,
        "head_tensor_sha256": head_pin.head_tensor_digest.to_string(),
        "head_numeric_profile_sha256": PftVocabularyHeadProducerV1::schema_digest().to_string(),
        "head_numeric_profile": "F32 weights and hidden, ordered F64 dot",
        "caller_supplied_base_logits": false,
        "rows": 96,
        "vocabulary": PFT_VOCABULARY_V1,
        "features": 9,
        "hidden_width": PFT_HIDDEN_WIDTH_V1,
        "manifest_sha256": pin.manifest_digest.to_string(),
        "input_binding_sha256": pin.input_binding_digest().to_string(),
        "schema_sha256": PftVocabularyCorrectionPinV1::schema_digest().to_string(),
        "rejections": checks,
        "producer_rejections": producer_checks,
        "all_rejections_passed": rejections_passed,
        "row_hidden_digests": row_hidden_digests,
        "producer_schema_sha256": PftVocabularyFeatureProducerV1::schema_digest().to_string(),
        "feature_contract_sha256": pin.feature_contract_digest.to_string(),
        "basis_sha256": Digest32::of_bytes(&basis).to_string(),
        "supplied_hidden_backbone_provenance_attested": false,
        "authority": "DENY_ALL",
        "production_actor_started": false,
        "registry_changed": false,
        "load_seconds": load_seconds,
        "forward_and_output_seconds": evaluation_seconds,
        "elapsed_seconds": started.elapsed().as_secs_f64()
    });
    let mut report_file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output_dir.join("RUST_REPORT.json"))?;
    serde_json::to_writer_pretty(&mut report_file, &report)?;
    report_file.write_all(b"\n")?;
    report_file.sync_all()?;
    println!("{}", serde_json::to_string(&report)?);
    if !rejections_passed {
        return Err("rejection qualification failed; retained report".into());
    }
    Ok(())
}
