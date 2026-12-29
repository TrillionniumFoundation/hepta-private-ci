//! Synthetic capture bytes for end-to-end qualification, not a CLIP run.
use super::*;
use codex_hepta_neuron::LoadedTaskHeadV1;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use std::ffi::OsString;
use std::fs;

fn must<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("capture CLI fixture: {error:?}"),
    }
}
fn hash(text: &str) -> Digest32 {
    Digest32::of_bytes(text.as_bytes())
}
fn capture(split: &str, group_tag: &str) -> Vec<u8> {
    let mut rows = Vec::new();
    let mut archive = Vec::new();
    for image in 0..4 {
        let class = if image < 2 { 3 } else { 5 };
        for prompt in 0..2 {
            let mut words = vec![0_u32; 2049];
            let text = if prompt == 0 { 1.0_f32 } else { -1.0_f32 };
            let pixel = if class == 3 { 1.0_f32 } else { -1.0_f32 };
            words[0] = text.to_bits();
            words[512] = pixel.to_bits();
            words[1024] = (text * pixel).to_bits();
            words[1536] = (text - pixel).abs().to_bits();
            words[2048] = words[1024];
            for word in &words {
                archive.extend_from_slice(&word.to_le_bytes());
            }
            rows.push(format!(
                "{{\"sample_id\":\"{split}:{image}:{prompt}\",\"source_digest\":\"{}\",\
\"image_group_sha256\":\"{}\",\"feature_archive_digest\":\"ARCHIVE\",\
\"source_record_index\":{image},\"image_class\":{class},\"prompt_index\":{prompt},\
\"target_class\":{},\"present_mask\":3,\"feature_words_bits\":[{}]}}",
                hash(&format!("source:{split}:{image}:{prompt}")),
                hash(&format!("image:{group_tag}:{image}")),
                u8::from(class == [3, 5][prompt]),
                words
                    .iter()
                    .map(u32::to_string)
                    .collect::<Vec<_>>()
                    .join(","),
            ));
        }
    }
    let archive = Digest32::of_bytes(&archive);
    let batch = if split == "training" {
        "data_batch_1"
    } else {
        "data_batch_2"
    };
    format!(
        "{{\"schema\":\"hepta.native-task-loss.features.v1\",\"split\":\"{split}\",\
\"task_id\":\"cat-dog-image-text-match-v1\",\"feature_identity\":{{\
\"encoder_sha256\":\"{}\",\"checkpoint_revision\":\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\
\"preprocess_sha256\":\"{}\",\"generation\":1,\"scope_id\":\"synthetic-capture-cli\",\
\"purpose\":\"qualification\",\"revocation_epoch\":0}},\
\"feature_layout\":\"concat-text-image-product-absolute-difference-cosine-v1\",\
\"encoder_dimension\":512,\"feature_width\":2049,\"task_count\":2,\
\"source_batch_name\":\"{batch}\",\"source_batch_sha256\":\"{}\",\
\"source_archive_sha256\":\"{}\",\"producer_recipe_sha256\":\"{}\",\
\"feature_archive_digest\":\"{archive}\",\
\"prompts\":[\"a photo of a cat.\",\"a photo of a dog.\"],\"rows\":[{}]}}",
        hash("synthetic-encoder"),
        hash("synthetic-preprocess"),
        hash(batch),
        hash("synthetic-source-archive"),
        hash("synthetic-fixed-recipe"),
        rows.join(",").replace("ARCHIVE", &archive.to_string()),
    )
    .into_bytes()
}
fn fixture(root: &std::path::Path, training: &[u8], validation: &[u8]) -> TaskCaptureRunRequestV1 {
    let training_json = root.join("training.json");
    let validation_json = root.join("validation.json");
    must(fs::write(&training_json, training));
    must(fs::write(&validation_json, validation));
    TaskCaptureRunRequestV1 {
        training_json,
        training_sha256: Digest32::of_bytes(training),
        validation_json,
        validation_sha256: Digest32::of_bytes(validation),
        output_directory: root.join("result"),
    }
}
fn fresh_run() -> Run {
    let account = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(
        must(WorkControlV1::new(10_000, ACCOUNT_CAP)).0,
    );
    let counter = must(account.counter());
    Run {
        account,
        counter,
        quote: None,
        stage: "unit-input",
        output_ready: false,
        input_bytes_read: 0,
        output_bytes_written: 0,
        output_reserved: false,
        output_total: 0,
        outputs: Vec::new(),
        input_summaries: Vec::new(),
        initial: None,
        owner: None,
        first_error: None,
        completed: false,
    }
}

#[test]
#[cfg(unix)]
fn pinned_capture_drives_one_step_reload_and_all_validation_forwards() {
    let directory = must(tempfile::tempdir());
    let training = capture("training", "train");
    let validation = capture("validation", "validation");
    let request = fixture(directory.path(), &training, &validation);
    let output = request.output_directory.clone();
    let receipt = run_task_loss_capture_v1(request);
    assert!(receipt.completed, "{receipt:?}");
    assert!(receipt.first_error.is_none());
    let quote = must(build::work_quote());
    let account = must(receipt.account.ok_or("account"));
    assert!(account.spent_units <= quote.whole_upper && quote.whole_upper <= ACCOUNT_CAP);
    let report = must(fs::read(output.join("report.json")));
    assert_eq!(Some(Digest32::of_bytes(&report)), receipt.report_sha256);
    let report = must(String::from_utf8(report));
    assert!(
        report.contains("\"decision\":\"EligibleShadowCandidate\""),
        "{report}"
    );
    assert!(report.contains("\"gradient_parameters\":10249"));
    assert!(report.contains("\"sample_count\":8"));
    assert_eq!(report.matches("\"native\":{").count(), 25);
    assert_eq!(report.matches("\"numeric_completed\":true").count(), 8);
    assert_eq!(receipt.output_files, 7);
    let initial = must(fs::read(output.join("initial-weights.f32le")));
    let candidate = must(fs::read(output.join("candidate-weights.f32le")));
    let manifest = must(fs::read(output.join("candidate-manifest.json")));
    assert_eq!(initial.len(), 40_996);
    assert!(initial.iter().all(|byte| *byte == 0));
    assert_ne!(candidate, initial);
    let reloaded = must(LoadedTaskHeadV1::from_artifact(
        &manifest,
        &candidate,
        Digest32::of_bytes(&manifest),
    ));
    let heldout = must(TaskFeatureCaptureV1::from_json(
        &validation,
        Digest32::of_bytes(&validation),
    ));
    for row in heldout.rows() {
        let native = must(reloaded.predict(row.feature_words(), heldout.feature_identity(), 3));
        assert_eq!(native.predicted_class, usize::from(row.target_class()));
    }
    assert!(receipt.output_bytes_written < MAX_FILE_BYTES as u64);
    println!(
        "CAPTURE_CLI_SIZEOF {:?} WHOLE_UPPER={} ACTUAL_CHARGED={}",
        quote.sizes, quote.whole_upper, account.spent_units
    );
}

#[test]
#[cfg(unix)]
fn cross_split_image_overlap_is_rejected_before_any_head_artifact() {
    let directory = must(tempfile::tempdir());
    let request = fixture(
        directory.path(),
        &capture("training", "same"),
        &capture("validation", "same"),
    );
    let output = request.output_directory.clone();
    let receipt = run_task_loss_capture_v1(request);
    assert!(matches!(
        receipt.first_error,
        Some(TaskCaptureRunErrorV1::Split)
    ));
    assert!(!receipt.completed);
    let report = must(fs::read_to_string(output.join("report.json")));
    assert!(report.contains("\"native\":null"));
    assert!(!output.join("initial-weights.f32le").exists());
    assert!(
        must(receipt.account.ok_or("account"))
            .first_failure
            .is_some()
    );
}

#[test]
#[cfg(unix)]
fn mismatched_whole_pin_retains_paid_read_prefix_and_first_error() {
    let directory = must(tempfile::tempdir());
    let mut request = fixture(
        directory.path(),
        &capture("training", "train"),
        &capture("validation", "val"),
    );
    request.training_sha256 = hash("wrong-whole-pin");
    let receipt = run_task_loss_capture_v1(request);
    assert!(!receipt.completed);
    assert!(matches!(
        receipt.first_error,
        Some(TaskCaptureRunErrorV1::Binding)
    ));
    assert!(receipt.input_bytes_read > 0);
    assert!(must(receipt.account.ok_or("account")).spent_units >= OUTPUT_UNITS);
    assert_eq!(receipt.output_files, 1);
}

#[test]
#[cfg(unix)]
fn existing_output_directory_is_never_reused_or_overwritten() {
    let directory = must(tempfile::tempdir());
    let request = fixture(
        directory.path(),
        &capture("training", "train"),
        &capture("validation", "val"),
    );
    must(fs::create_dir(&request.output_directory));
    let sentinel = request.output_directory.join("report.json");
    must(fs::write(&sentinel, b"retained-original"));
    let receipt = run_task_loss_capture_v1(request);
    assert!(!receipt.completed);
    assert_eq!(must(fs::read(&sentinel)), b"retained-original");
    assert_eq!(receipt.input_bytes_read, 0);
    assert_eq!(receipt.output_bytes_written, 0);
}

#[test]
#[cfg(unix)]
fn cancelled_account_cannot_admit_reads_or_start_a_fresh_counter() {
    let directory = must(tempfile::tempdir());
    let request = fixture(
        directory.path(),
        &capture("training", "train"),
        &capture("validation", "val"),
    );
    let (control, cancellation) = must(WorkControlV1::new(10_000, ACCOUNT_CAP));
    cancellation.cancel();
    let account = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(control);
    let receipt = run_with_account(request, account.clone());
    assert!(!receipt.completed);
    assert_eq!(receipt.input_bytes_read, 0);
    assert_eq!(receipt.account, Some(account.snapshot()));
    assert!(account.counter().is_err());
}

#[test]
#[cfg(unix)]
fn file_admission_charges_metadata_then_rejects_oversize_without_payload_read() {
    let directory = must(tempfile::tempdir());
    let path = directory.path().join("large.json");
    let file = must(fs::File::create(&path));
    must(file.set_len(MAX_FILE_BYTES as u64 + 1));
    let mut run = fresh_run();
    let before = run.counter.spent();
    assert!(matches!(
        io::read_input(&mut run, &path, hash("pin")),
        Err(TaskCaptureRunErrorV1::Bounds)
    ));
    assert_eq!(run.counter.spent() - before, 1024);
    assert_eq!(run.input_bytes_read, 0);
}

#[test]
#[cfg(unix)]
fn linked_input_is_rejected_and_existing_first_failure_is_not_replaced() {
    let directory = must(tempfile::tempdir());
    let path = directory.path().join("input.json");
    must(fs::write(&path, b"{}"));
    must(fs::hard_link(&path, directory.path().join("link")));
    let mut run = fresh_run();
    assert!(matches!(
        io::read_input(&mut run, &path, hash("{}")),
        Err(TaskCaptureRunErrorV1::Bounds)
    ));
    let original = EpisodeWorkFailureV1::Consumer("earlier failure");
    run.account.reject(original);
    run.fail(TaskCaptureRunErrorV1::Unwound);
    run.fail(TaskCaptureRunErrorV1::Bounds);
    assert!(matches!(
        run.first_error,
        Some(TaskCaptureRunErrorV1::Unwound)
    ));
    assert_eq!(run.account.snapshot().first_failure, Some(original));
    assert_eq!(run.input_bytes_read, 0);
}

#[test]
fn command_mode_has_fixed_arguments_and_never_accepts_hyperparameter_options() {
    let args: Vec<_> = [
        "train.json",
        &hash("train").to_string(),
        "validation.json",
        &hash("validation").to_string(),
        "output",
    ]
    .into_iter()
    .map(OsString::from)
    .collect();
    let request = must(cli::parse(args.clone()));
    assert_eq!(request.training_json, PathBuf::from("train.json"));
    assert_eq!(request.validation_sha256, hash("validation"));
    let mut changed = args;
    changed.push(OsString::from("--learning-rate=2"));
    assert!(cli::parse(changed).is_err());
    let mut output = Vec::new();
    assert!(cli::run_task_loss_capture_cli_v1(Vec::<OsString>::new(), &mut output).is_err());
    let text = must(String::from_utf8(output));
    assert!(text.contains("\"completed\":false"));
    assert!(text.contains("\"first_error\":\"Arguments\""));
}
