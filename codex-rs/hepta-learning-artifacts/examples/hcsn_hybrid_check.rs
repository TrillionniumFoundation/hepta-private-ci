//! Read a separately retained host manifest and nine hex-transported V2 blobs.
//! This research-only reader grants no publishing or runtime authority.

use codex_hepta_learning_artifacts::HcsnHybridBindingV2;
use codex_hepta_learning_artifacts::HcsnHybridEvidenceV2;
use codex_hepta_learning_artifacts::validate_hcsn_hybrid_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::error::Error;
use std::fs::File;
use std::io::Read;
use std::path::Path;
use std::process::ExitCode;
use std::str::FromStr;

const NAMES: [&str; 9] = [
    "training_source",
    "solver_source",
    "graph",
    "parameter_layout",
    "dataset",
    "candidate",
    "witness",
    "receipt",
    "handoff",
];

fn bounded(path: &Path, maximum: usize) -> Result<Vec<u8>, Box<dyn Error>> {
    let mut bytes = Vec::new();
    File::open(path)?
        .take(maximum as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > maximum {
        return Err("file exceeds the reader byte limit".into());
    }
    Ok(bytes)
}

fn unhex(bytes: &[u8]) -> Result<Vec<u8>, Box<dyn Error>> {
    if !bytes.len().is_multiple_of(2)
        || bytes
            .iter()
            .any(|b| !(b.is_ascii_digit() || (b'a'..=b'f').contains(b)))
    {
        return Err("noncanonical lowercase hex transport".into());
    }
    bytes
        .chunks_exact(2)
        .map(|pair| {
            Ok(u8::from_str_radix(
                std::str::from_utf8(pair)?,
                /*radix*/ 16,
            )?)
        })
        .collect()
}

fn integer<T: FromStr + ToString>(raw: &str) -> Result<T, Box<dyn Error>> {
    let value = raw.parse::<T>().map_err(|_| "invalid host integer")?;
    if value.to_string() != raw {
        return Err("noncanonical host integer".into());
    }
    Ok(value)
}

fn real(raw: &str) -> Result<f64, Box<dyn Error>> {
    Ok(f64::from_be_bytes(
        unhex(raw.as_bytes())?.as_slice().try_into()?,
    ))
}

fn host_manifest(path: &Path) -> Result<HcsnHybridBindingV2, Box<dyn Error>> {
    let raw = String::from_utf8(bounded(path, /*maximum*/ 4096)?)?;
    if !raw.ends_with('\n') || raw.contains('\r') {
        return Err("noncanonical host text".into());
    }
    let fields: Vec<_> = raw.lines().collect();
    if fields.len() != 22 || fields[0] != "hepta.hcsn.hybrid-host.v2" {
        return Err("host schema, duplicates or trailing fields".into());
    }
    let binding = HcsnHybridBindingV2 {
        operation_id: StableId::new(fields[1])?,
        request_digest: fields[2].parse()?,
        training_code_digest: fields[3].parse()?,
        solver_code_digest: fields[4].parse()?,
        runtime_tuple_digest: fields[5].parse()?,
        graph_digest: fields[6].parse()?,
        parameter_layout_digest: fields[7].parse()?,
        dataset_digest: fields[8].parse()?,
        target_matrix_digest: fields[9].parse()?,
        base_checkpoint_digest: fields[10].parse()?,
        target_generation: Generation::new(integer(fields[11])?)?,
        optimizer_steps: integer(fields[12])?,
        logical_cells: integer(fields[13])?,
        independent_parameters: integer(fields[14])?,
        training_rows: integer(fields[15])?,
        head_features: integer(fields[16])?,
        head_outputs: integer(fields[17])?,
        ridge_lambda: real(fields[18])?,
        stationarity_atol: real(fields[19])?,
        stationarity_rtol: real(fields[20])?,
    };
    if binding.canonical_digest()? != fields[21].parse::<Digest32>()? {
        return Err("Python/Rust admitted binding golden mismatch".into());
    }
    Ok(binding)
}

fn run() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().collect();
    if args.len() != 2 {
        return Err("usage: hcsn_hybrid_check FIXTURE_DIRECTORY".into());
    }
    let root = Path::new(&args[1]);
    let binding = host_manifest(&root.join("host/admitted.txt"))?;
    let worker = root.join("worker");
    let mut names: Vec<_> = std::fs::read_dir(&worker)?
        .map(|entry| entry.map(|value| value.file_name().to_string_lossy().into_owned()))
        .collect::<Result<_, _>>()?;
    let mut expected_names: Vec<_> = NAMES.iter().map(|name| format!("{name}.hex")).collect();
    names.sort();
    expected_names.sort();
    if names != expected_names {
        return Err("expected exactly nine evidence files".into());
    }
    let blobs: Vec<_> = NAMES
        .iter()
        .map(|name| {
            let text = bounded(
                &worker.join(format!("{name}.hex")),
                /*maximum*/ 2 * 1024 * 1024 + 1,
            )?;
            let body = text
                .strip_suffix(b"\n")
                .ok_or("missing canonical transport newline")?;
            unhex(body)
        })
        .collect::<Result<_, Box<dyn Error>>>()?;
    let evidence = HcsnHybridEvidenceV2 {
        training_source: &blobs[0],
        solver_source: &blobs[1],
        graph: &blobs[2],
        parameter_layout: &blobs[3],
        dataset: &blobs[4],
        candidate: &blobs[5],
        witness: &blobs[6],
        receipt: &blobs[7],
        handoff: &blobs[8],
    };
    let result = validate_hcsn_hybrid_v2(&binding, &evidence)?;
    println!(
        concat!(
            "{{\"status\":\"pass\",\"scope\":\"research_fixture_v2_evidence\",",
            "\"binding_sha256\":\"{}\",\"candidate_sha256\":\"{}\",\"witness_sha256\":\"{}\",",
            "\"receipt_sha256\":\"{}\",\"independent\":{},\"derived\":{},\"total\":{},",
            "\"normal_residual_max\":{:e},\"residual_budget_ratio_max\":{:e},\"grants_authority\":{}}}"
        ),
        result.binding_digest,
        result.candidate_digest,
        result.witness_digest,
        result.receipt_digest,
        result.independent_parameters,
        result.derived_parameters,
        result.total_parameters,
        result.normal_residual_max,
        result.residual_budget_ratio_max,
        result.posture.grants_any()
    );
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}
