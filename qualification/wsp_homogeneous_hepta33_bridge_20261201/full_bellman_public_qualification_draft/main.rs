//! DRAFT single native executable for the two complete public six-tick cases.
//! One library compile and one evaluate per process; no original checkpoint.
//! The ordinary owner authenticates source, ELF and prepared input whole bytes.
//! Three expected SourcePins are supplied explicitly, never trusted from capsule.
#[path = "../rn85_fee_public_qualification_draft/controls.rs"]
pub mod extras;
#[path = "../fee_cache_bridge_draft/fee_cache_guard.rs"]
pub mod fee_cache_guard;
#[path = "../full_bellman_draft/function_tree.rs"]
pub mod function_tree;
#[path = "../full_bellman_draft/law_adapter_tree.rs"]
pub mod law_adapter;
#[path = "../rn_interface_draft/literal64.rs"]
pub mod literal64;
#[path = "public_capsule_io.rs"]
pub mod public_capsule_io;
#[path = "../rn_interface_draft/public_features43.rs"]
pub mod public_features43;
#[path = "../rn_interface_draft/represent85.rs"]
pub mod represent85;
#[path = "../rn_interface_draft/source_interface.rs"]
pub mod source_interface;
#[path = "../source/wide_dyadic.rs"]
pub mod wide_dyadic;

use function_tree::retention::ReadPrefix;
use function_tree::retention::Snapshot;
use function_tree::retention::WritePrefix;
use function_tree::retention::{self};
use law_adapter::Chart33;
use law_adapter::SourcePins;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

const A: &str = "grid_complete_33";
const B: &str = "nongrid_weighted_alias_complete";

fn quote(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 32 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
fn stderr_message(label: &str, detail: &str) {
    // At most two such records per native failure. Full primary error remains
    // in NATIVE_RESULT.json when owned storage succeeds; this stream is an
    // explicitly bounded diagnostic prefix, never an artifact substitute.
    let prefix: String = detail.chars().take(1024).collect();
    let complete = prefix.len() == detail.len();
    let record =
        format!(
        "{{\"label\":{},\"detail_utf8_bytes\":{},\"detail_prefix\":{},\"detail_complete\":{}}}\n",
        quote(label),detail.len(),quote(&prefix),complete);
    let mut stderr = std::io::stderr().lock();
    let _ = stderr.write_all(record.as_bytes());
    let _ = stderr.flush();
}
fn sync_parent(path: &Path) -> Result<(), String> {
    let parent = path.parent().ok_or("PARENT_DIRECTORY")?;
    File::open(parent)
        .and_then(|d| d.sync_all())
        .map_err(|e| format!("PARENT_FSYNC:{e}"))
}
fn save(path: &Path, bytes: &[u8]) -> Result<(), String> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(|e| format!("CREATE_ONLY:{e}"))?;
    file.write_all(bytes).map_err(|e| format!("WRITE:{e}"))?;
    file.sync_all().map_err(|e| format!("FSYNC:{e}"))?;
    sync_parent(path)
}
fn text_file(root: &Path, name: &str, text: &str) -> Result<(), String> {
    save(&root.join(name), text.as_bytes())
}
fn result_status<T>(value: &Result<T, impl std::fmt::Debug>) -> String {
    match value {
        Ok(_) => "null".to_owned(),
        Err(e) => quote(&format!("{e:?}")),
    }
}
fn read_public(path: &Path, exact: usize) -> Result<Vec<u8>, String> {
    let metadata = std::fs::symlink_metadata(path).map_err(|e| format!("INPUT_STAT:{e}"))?;
    if !metadata.is_file() || metadata.file_type().is_symlink() || metadata.len() != exact as u64 {
        return Err("INPUT_REGULAR_EXACT_SIZE".into());
    }
    let mut raw = Vec::new();
    File::open(path)
        .map_err(|e| e.to_string())?
        .take(exact as u64 + 1)
        .read_to_end(&mut raw)
        .map_err(|e| e.to_string())?;
    if raw.len() != exact {
        return Err("INPUT_RETURN_SIZE".into());
    }
    Ok(raw)
}
fn hex32(s: &str) -> Result<[u8; 32], String> {
    if s.len() != 64
        || !s
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("EXPECTED_SHA256_LOWERCASE".into());
    }
    let mut out = [0u8; 32];
    for (i, b) in out.iter_mut().enumerate() {
        *b = u8::from_str_radix(&s[2 * i..2 * i + 2], 16).map_err(|e| e.to_string())?;
    }
    Ok(out)
}
fn write_prefix(root: &Path, stem: &str, p: &WritePrefix) -> Result<(), String> {
    save(
        &root.join(format!("{stem}.CURRENT_HEADER.bin")),
        &p.current_header,
    )?;
    save(
        &root.join(format!("{stem}.CURRENT_PAYLOAD.bin")),
        &p.current_payload,
    )?;
    let record = format!(
        "{{\"started\":{},\"complete\":{},\"rejected_reentry\":{},\"phase\":{},\"frame_kind\":{},\"frame_index\":{},\"magic_confirmed\":{},\"current_header_confirmed\":{},\"current_payload_confirmed\":{},\"error\":{},\"work_debug\":{}}}\n",
        p.started,p.complete,p.rejected_reentry,quote(p.phase),p.frame_kind,p.frame_index,
        p.magic_confirmed,p.current_header_confirmed,p.current_payload_confirmed,
        p.error.as_ref().map_or("null".to_owned(), |e| quote(&format!("{e:?}"))),
        quote(&format!("{:?}",p.work)));
    text_file(root, &format!("{stem}.PREFIX.json"), &record)
}
fn read_prefix(root: &Path, stem: &str, p: &ReadPrefix) -> Result<(), String> {
    save(&root.join(format!("{stem}.MAGIC.bin")), &p.magic)?;
    save(
        &root.join(format!("{stem}.CURRENT_HEADER.bin")),
        &p.current_header,
    )?;
    save(
        &root.join(format!("{stem}.CURRENT_PAYLOAD.bin")),
        &p.current_payload,
    )?;
    save(
        &root.join(format!("{stem}.TRAILING.bin")),
        &p.trailing_probe,
    )?;
    // The complete inert current ReadFrame is retained as its original typed
    // payload plus the exact parsed cursor; no scalar is rounded into JSON.
    let frame = p.current_frame.as_ref().map_or("null".to_owned(), |f| {
        format!("{{\"kind\":{},\"index\":{}}}", f.kind, f.index)
    });
    let record = format!(
        "{{\"started\":{},\"complete\":{},\"rejected_reentry\":{},\"phase\":{},\"parsed_bytes_in_current_payload\":{},\"current_frame\":{},\"error\":{},\"work_debug\":{},\"current_frame_encoding\":\"original typed payload; inert; no executable rehydration\"}}\n",
        p.started,p.complete,p.rejected_reentry,quote(p.phase),
        p.parsed_bytes_in_current_payload,frame,
        p.error.as_ref().map_or("null".to_owned(), |e| quote(&format!("{e:?}"))),
        quote(&format!("{:?}",p.work)));
    text_file(root, &format!("{stem}.PREFIX.json"), &record)
}
fn snapshot(root: &Path, stem: &str, value: &Snapshot<'_>) -> Result<(), String> {
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(format!("{stem}.bin")))
        .map_err(|e| e.to_string())?;
    let mut prefix = WritePrefix::default();
    let returned = retention::write_snapshot(&mut file, value, &mut prefix);
    // Sync actual original bytes before any assertion about the return.
    let sync = file.sync_all();
    let parent_sync = sync_parent(&root.join(format!("{stem}.bin")));
    let retained = write_prefix(root, &format!("{stem}.WRITE"), &prefix);
    let record = format!(
        "{{\"codec_error\":{},\"file_fsync_error\":{},\"parent_fsync_error\":{},\"prefix_retention_error\":{},\"complete\":{}}}\n",
        result_status(&returned), result_status(&sync), result_status(&parent_sync), result_status(&retained),
        returned.is_ok() && sync.is_ok() && parent_sync.is_ok() && retained.is_ok());
    text_file(root, &format!("{stem}.WRITE.RESULT.json"), &record)?;
    retained?;
    sync.map_err(|e| e.to_string())?;
    parent_sync?;
    returned.map_err(|e| format!("CODEC_WRITE:{e:?}"))
}
#[derive(Default)]
struct ZeroIo {
    reads: u64,
    writes: u64,
    flushes: u64,
}
impl Read for ZeroIo {
    fn read(&mut self, _: &mut [u8]) -> std::io::Result<usize> {
        self.reads += 1;
        Err(std::io::Error::other("FORBIDDEN_NONFRESH_READ"))
    }
}
impl Write for ZeroIo {
    fn write(&mut self, _: &[u8]) -> std::io::Result<usize> {
        self.writes += 1;
        Err(std::io::Error::other("FORBIDDEN_NONFRESH_WRITE"))
    }
    fn flush(&mut self) -> std::io::Result<()> {
        self.flushes += 1;
        Err(std::io::Error::other("FORBIDDEN_NONFRESH_FLUSH"))
    }
}
fn codec_readbacks(root: &Path, case: &str, value: &Snapshot<'_>) -> Result<(), String> {
    let path = root.join("RETURNED.bin");
    let length = std::fs::metadata(&path).map_err(|e| e.to_string())?.len();
    let mut file = File::open(&path).map_err(|e| e.to_string())?;
    let mut prefix = ReadPrefix::default();
    let mut delivered = Vec::new();
    let returned = retention::read_snapshot(&mut file, &mut prefix, |frame| {
        delivered.push((frame.kind, frame.index));
        Ok(())
    });
    read_prefix(root, "READBACK", &prefix)?;
    let record = format!(
        "{{\"error\":{},\"wire_bytes\":{},\"delivered_frame_identities_debug\":{},\"grammar_only\":true}}\n",
        result_status(&returned),length,quote(&format!("{delivered:?}")));
    text_file(root, "READBACK.RESULT.json", &record)?;
    returned.map_err(|e| format!("CODEC_READ:{e:?}"))?;
    if !prefix.complete
        || prefix.work.bytes_returned != length
        || prefix.work.frames_delivered != delivered.len() as u64
    {
        return Err("COMPLETE_READER_CENSUS".into());
    }
    if case == B {
        let prefix_length = length.checked_sub(1).ok_or("TRUNCATION_LENGTH")?;
        let mut truncated = File::open(&path)
            .map_err(|e| e.to_string())?
            .take(prefix_length);
        let mut partial = ReadPrefix::default();
        let tr = retention::read_snapshot(&mut truncated, &mut partial, |_| Ok(()));
        read_prefix(root, "TRUNCATED", &partial)?;
        text_file(root,"TRUNCATED.RESULT.json",&format!(
            "{{\"original\":\"RETURNED.bin\",\"exact_prefix_length\":{},\"error\":{},\"source_bytes_are_retained\":true}}\n",
            prefix_length,result_status(&tr)))?;
        if !matches!(&tr, Err(retention::CodecError::Truncated))
            || partial.complete
            || partial.work.bytes_returned != prefix_length
        {
            return Err("FIXED_TRUNCATION_REFUSAL".into());
        }
        let mut wp = WritePrefix::default();
        wp.magic_confirmed = 1;
        let wp_before = wp.clone();
        let mut no = ZeroIo::default();
        let wr = retention::write_snapshot(&mut no, value, &mut wp);
        write_prefix(root, "NONFRESH_WRITE", &wp)?;
        text_file(
            root,
            "NONFRESH_WRITE.RESULT.json",
            &format!(
                "{{\"error\":{},\"reads\":{},\"writes\":{},\"flushes\":{}}}\n",
                result_status(&wr),
                no.reads,
                no.writes,
                no.flushes
            ),
        )?;
        text_file(
            root,
            "NONFRESH_WRITE.FULL_PREFIX_PAIR.json",
            &format!(
                "{{\"before_debug\":{},\"after_debug\":{}}}\n",
                quote(&format!("{wp_before:?}")),
                quote(&format!("{wp:?}"))
            ),
        )?;
        let mut wp_without_rejection = wp.clone();
        wp_without_rejection.rejected_reentry = wp_before.rejected_reentry;
        let write_prefix_unchanged =
            format!("{wp_without_rejection:?}") == format!("{wp_before:?}");
        if !write_prefix_unchanged
            || !matches!(&wr, Err(retention::CodecError::Reentry))
            || !wp.rejected_reentry
            || wp.magic_confirmed != 1
            || wp.started
            || no.reads != 0
            || no.writes != 0
            || no.flushes != 0
            || wp.work != retention::CodecWork::default()
        {
            return Err("NONFRESH_WRITE_NO_IO".into());
        }
        let mut rp = ReadPrefix::default();
        rp.parsed_bytes_in_current_payload = 1;
        let rp_before = rp.clone();
        let rr = retention::read_snapshot(&mut no, &mut rp, |_| Ok(()));
        read_prefix(root, "NONFRESH_READ", &rp)?;
        text_file(
            root,
            "NONFRESH_READ.RESULT.json",
            &format!(
                "{{\"error\":{},\"reads\":{},\"writes\":{},\"flushes\":{}}}\n",
                result_status(&rr),
                no.reads,
                no.writes,
                no.flushes
            ),
        )?;
        text_file(
            root,
            "NONFRESH_READ.FULL_PREFIX_PAIR.json",
            &format!(
                "{{\"before_debug\":{},\"after_debug\":{}}}\n",
                quote(&format!("{rp_before:?}")),
                quote(&format!("{rp:?}"))
            ),
        )?;
        let mut rp_without_rejection = rp.clone();
        rp_without_rejection.rejected_reentry = rp_before.rejected_reentry;
        let read_prefix_unchanged = format!("{rp_without_rejection:?}") == format!("{rp_before:?}");
        if !read_prefix_unchanged
            || !matches!(&rr, Err(retention::CodecError::Reentry))
            || !rp.rejected_reentry
            || rp.parsed_bytes_in_current_payload != 1
            || rp.started
            || no.reads != 0
            || no.writes != 0
            || no.flushes != 0
            || rp.work != retention::ReadWork::default()
        {
            return Err("NONFRESH_READ_NO_IO".into());
        }
    }
    Ok(())
}
fn run(args: &[String], root: &Path) -> Result<String, String> {
    let expected_names = [
        "--case",
        "--input",
        "--output",
        "--model-sha256",
        "--public-sha256",
        "--state-sha256",
    ];
    if args.len() != 12
        || expected_names
            .iter()
            .enumerate()
            .any(|(i, k)| args[2 * i] != *k)
    {
        return Err("EXACT_ARGUMENTS".into());
    }
    let case = &args[1];
    if case != A && case != B {
        return Err("UNDECLARED_CASE".into());
    }
    let input = PathBuf::from(&args[3]);
    if !input.is_absolute() || !root.is_absolute() {
        return Err("ABSOLUTE_PUBLIC_PATHS".into());
    }
    let expected = SourcePins {
        model: hex32(&args[7])?,
        public: hex32(&args[9])?,
        state: hex32(&args[11])?,
    };
    let capsule = read_public(&input.join("CAPSULE.bin"), 52894)?;
    save(&root.join("CAPSULE.original.bin"), &capsule)?;
    let words = read_public(&input.join("ROOT_WORDS.bin"), 272)?;
    save(&root.join("ROOT_WORDS.original.bin"), &words)?;
    let law =
        law_adapter::decode_capsule(&capsule, &expected).map_err(|e| format!("CAPSULE:{e:?}"))?;
    let mut mass = [0_u64; 33];
    for (i, v) in mass.iter_mut().enumerate() {
        *v = u64::from_le_bytes(
            words[8 * i..8 * i + 8]
                .try_into()
                .map_err(|_| "ROOT_SLICE")?,
        );
    }
    let b = u64::from_le_bytes(words[264..272].try_into().map_err(|_| "ROOT_B_SLICE")?);
    let chart = Chart33::from_words(mass, b).map_err(|e| format!("CHART:{e:?}"))?;
    text_file(root,"INPUT_ADMISSION.json",&format!(
        "{{\"case\":{},\"capsule_bytes\":52894,\"root_word_bytes\":272,\"expected_model_sha256\":{},\"expected_public_sha256\":{},\"expected_state_sha256\":{},\"whole_input_sha_enforced_by_owner\":true,\"native_did_not_authenticate_sha\":true,\"original_source_authority\":false}}\n",
        quote(case),quote(&args[7]),quote(&args[9]),quote(&args[11])))?;
    let mut budget = function_tree::Budget::new().map_err(|e| format!("BUDGET:{e:?}"))?;
    let mut compile = function_tree::CompilePrefix::default();
    let compiled = function_tree::compile(&law, &mut compile, &mut budget);
    text_file(
        root,
        "COMPILE.RESULT.json",
        &format!(
            "{{\"error\":{},\"returned_program_nodes\":{},\"work_debug\":{}}}\n",
            result_status(&compiled),
            compiled
                .as_ref()
                .map_or("null".into(), |p| p.nodes().len().to_string()),
            quote(&format!("{budget:?}"))
        ),
    )?;
    snapshot(
        root,
        "COMPILE_RETURNED",
        &Snapshot {
            original_capsule: Some(&capsule),
            original_root_chart: Some(&chart),
            compile_prefix: &compile,
            program: compiled.as_ref().ok(),
            evaluation_prefix: None,
            evaluation: None,
            budget: &budget,
        },
    )?;
    let program = compiled.map_err(|e| format!("COMPILE:{e:?}"))?;
    let mut evaluate = function_tree::EvaluationPrefix::default();
    let evaluated = function_tree::evaluate(&program, &chart, &mut evaluate, &mut budget);
    text_file(
        root,
        "EVALUATE.RESULT.json",
        &format!(
            "{{\"error\":{},\"work_debug\":{}}}\n",
            result_status(&evaluated),
            quote(&format!("{budget:?}"))
        ),
    )?;
    snapshot(
        root,
        "RETURNED",
        &Snapshot {
            original_capsule: Some(&capsule),
            original_root_chart: Some(&chart),
            compile_prefix: &compile,
            program: Some(&program),
            evaluation_prefix: Some(&evaluate),
            evaluation: evaluated.as_ref().ok(),
            budget: &budget,
        },
    )?;
    let evaluation = evaluated.map_err(|e| format!("EVALUATE:{e:?}"))?;
    let value = Snapshot {
        original_capsule: Some(&capsule),
        original_root_chart: Some(&chart),
        compile_prefix: &compile,
        program: Some(&program),
        evaluation_prefix: Some(&evaluate),
        evaluation: Some(&evaluation),
        budget: &budget,
    };
    codec_readbacks(root, case, &value)?;
    // Prefix and whole wire are already durable before these finite-case gates.
    if budget.counts.compile_calls_attempted != 1
        || budget.counts.compile_calls_completed != 1
        || budget.counts.evaluation_calls_attempted != 1
        || budget.counts.evaluation_calls_completed != 1
        || program.original_f64_filter_equivalence()
        || program.original_source_identity_authenticated()
        || program.quality_or_production_authority()
        || evaluation.original_f64_value_identity()
        || evaluation.authenticated_original_mass()
        || evaluation.quality_or_production_authority()
    {
        return Err("ONE_CALL_OR_AUTHORITY_GATE".into());
    }
    let extra = extras::run_extras(case, &capsule, &law, &chart, &program, &compile, root);
    text_file(
        root,
        "EXTRAS.RETURN.json",
        &format!(
            "{{\"error\":{},\"returned_summary_debug\":{}}}\n",
            result_status(&extra),
            quote(&format!("{extra:?}"))
        ),
    )?;
    extra.map_err(|e| format!("EXTRAS:{e}"))?;
    Ok(format!(
        "{{\"schema\":\"hepta33-two-public-complete-native-v1\",\"case\":{},\"native_complete\":true,\"independent_reference_accepted\":false,\"compile_calls\":1,\"evaluation_calls\":1,\"nodes\":{},\"edges\":{},\"wide_attempted\":{},\"wide_returned\":{},\"literal_attempted\":{},\"literal_returned\":{},\"original_f64_or_checkpoint_or_quality_authority\":false}}\n",
        quote(case),program.nodes().len(),budget.counts.edges_returned,
        budget.exact.operations_attempted,budget.exact.operations_returned,
        budget.literal_fee.attempted,budget.literal_fee.returned))
}
fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let root = args.get(5).map(PathBuf::from);
    let mut output_owned = false;
    let result: Result<String, String> = (|| {
        let path = root.as_ref().ok_or("MISSING_OUTPUT")?;
        // The strict argument check is repeated before any input or mathematics.
        if args.len() != 12 || args[4] != "--output" || !path.is_absolute() {
            return Err("OUTPUT_ARGUMENT".into());
        }
        std::fs::create_dir(path).map_err(|e| format!("CREATE_ONLY_OUTPUT:{e}"))?;
        output_owned = true;
        File::open(path)
            .and_then(|d| d.sync_all())
            .map_err(|e| format!("OUTPUT_DIRECTORY_FSYNC:{e}"))?;
        sync_parent(path)?;
        run(&args, path)
    })();
    match result {
        Ok(record) => {
            let retained = text_file(
                root.as_ref().expect("created output"),
                "NATIVE_RESULT.json",
                &record,
            );
            if let Err(e) = retained {
                stderr_message("FINAL_RECORD_ERROR", &e);
                std::process::exit(1);
            }
            print!("{record}");
            if std::io::stdout().flush().is_err() {
                std::process::exit(1);
            }
        }
        Err(error) => {
            let record=format!(
                "{{\"schema\":\"hepta33-two-public-complete-native-v1\",\"native_complete\":false,\"error\":{},\"prefix_files_must_be_retained\":true,\"retry_authorized\":false}}\n",quote(&error));
            if output_owned {
                if let Some(root) = root.as_ref() {
                    if let Err(secondary) = text_file(root, "NATIVE_RESULT.json", &record) {
                        stderr_message("FAILURE_RECORD_RETENTION_ERROR", &secondary);
                    }
                }
            }
            // A failed create_new directory never acquires output ownership.
            // It therefore cannot append even a failure receipt to old output.
            stderr_message("NATIVE_FAILED_WITH_PREFIX", &error);
            std::process::exit(1);
        }
    }
}
