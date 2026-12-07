//! Frozen numerical research CLI; no permission, adoption or PoUW authority.
#[path = "support/native_sparse_cache.rs"]
mod cache;
#[path = "support/native_sparse_deadline.rs"]
mod deadline;
#[path = "support/native_sparse_head.rs"]
mod head;
#[path = "support/native_sparse_learning.rs"]
mod learning;
#[path = "support/native_sparse_types.rs"]
mod schema;
#[path = "support/native_sparse_transport.rs"]
mod transport;

use codex_hepta_types::Digest32;
use schema::Result;
use serde::Serialize;
use serde::de::DeserializeOwned;
use serde_json::json;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

fn read_pinned<T: DeserializeOwned>(path: &Path, expected: &str) -> Result<T> {
    let expected: Digest32 = expected.parse()?;
    if expected.is_zero() || !path.is_absolute() || !std::fs::symlink_metadata(path)?.is_file() {
        return Err("explicit regular input path and content pin required".into());
    }
    let mut bytes = Vec::new();
    File::open(path)?
        .take(64 * 1_048_576 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > 64 * 1_048_576 || Digest32::of_bytes(&bytes) != expected {
        return Err("input content pin or byte bound".into());
    }
    Ok(serde_json::from_slice(&bytes)?)
}
fn write_new<T: Serialize>(root: &Path, name: &str, value: &T) -> Result<Digest32> {
    let bytes = serde_json::to_vec_pretty(value)?;
    let mut file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(root.join(name))?;
    file.write_all(&bytes)?;
    file.write_all(b"\n")?;
    file.sync_all()?;
    let mut exact = bytes;
    exact.push(b'\n');
    Ok(Digest32::of_bytes(&exact))
}
fn output(path: &str) -> Result<PathBuf> {
    let root = PathBuf::from(path);
    if !root.is_absolute() {
        return Err("absolute new output directory".into());
    }
    std::fs::create_dir(&root)?;
    Ok(root)
}
fn main() -> Result<()> {
    let started = Instant::now();
    let args = std::env::args().collect::<Vec<_>>();
    match args.as_slice() {
        [_, phase, input, expected, destination] if phase == "fit" || phase == "fit-cached" => {
            let request: schema::FitRequest = read_pinned(Path::new(input), expected)?;
            let root = output(destination)?;
            let model = if phase == "fit-cached" {
                let cached = cache::fit(request, expected.parse()?)?;
                write_new(&root, "CACHE_RECEIPT.json", &cached.receipt)?;
                cached.model
            } else {
                learning::fit(request, expected.parse()?)?
            };
            let digest = write_new(&root, "model.json", &model)?;
            let chosen = &model.candidates[model.selected];
            let summary = json!({
                "schema":"hepta.native-sparse.fit-result.v1","model_sha256":digest.to_string(),
                "task":model.task,"selected_id":chosen.id,"selected_pair":chosen.pair,
                "validation_eligible":chosen.eligible(),"validation_mse":chosen.validation_mse,
                "validation_mean_bytes":chosen.validation_mean_bytes,"native_fit_calls":model.native_fit_calls,
                "candidate_count":model.candidates.len(),"wall_nanos_before_summary":started.elapsed().as_nanos().to_string(),
                "observation_cache":phase == "fit-cached",
                "backward_calls":0,"external_model_calls":0,"authority":"DENY_ALL","pouw":false
            });
            write_new(&root, "SUMMARY.json", &summary)?;
            println!("{summary}");
        }
        [
            _,
            phase,
            model_path,
            model_sha,
            input,
            input_sha,
            destination,
        ] if phase == "predict" => {
            let model: schema::Model = read_pinned(Path::new(model_path), model_sha)?;
            // This process receives only a source file. Its type has no labels,
            // hidden role map, seeds, filenames or paths to label-owner content.
            let source: schema::Source = read_pinned(Path::new(input), input_sha)?;
            let root = output(destination)?;
            let views = learning::predict(&model, &source)?;
            let summary = json!({
                "schema":"hepta.native-sparse.prediction-result.v1","model_sha256":model_sha,
                "source_sha256":input_sha,"task":source.task,"law":source.law,
                "unique_episodes":source.episodes.len(),"views":views.len(),
                "prediction_rows":views.iter().map(|v|v.prediction_q24.len()).sum::<usize>(),
                "wall_nanos_before_output":started.elapsed().as_nanos().to_string(),
                "label_fields_accepted":false,"model_fit_calls":0,"backward_calls":0,
                "external_model_calls":0,"authority":"DENY_ALL","pouw":false
            });
            let predictions = json!({"binding":summary,"views":views});
            let digest = write_new(&root, "predictions.json", &predictions)?;
            write_new(
                &root,
                "SUMMARY.json",
                &json!({"prediction_sha256":digest.to_string(),"execution":summary}),
            )?;
            println!(
                "{}",
                json!({"prediction_sha256":digest.to_string(),"execution":summary})
            );
        }
        [
            _,
            phase,
            model_path,
            model_sha,
            input,
            input_sha,
            destination,
        ] if phase == "deadline" => {
            let model: schema::Model = read_pinned(Path::new(model_path), model_sha)?;
            let source: schema::Source = read_pinned(Path::new(input), input_sha)?;
            let root = output(destination)?;
            let views = deadline::predict(&model, &source)?;
            let binding = json!({
                "schema":"hepta.native-sparse.deadline-study.v1", "model_sha256":model_sha,
                "source_sha256":input_sha, "task":source.task, "law":source.law,
                "unique_episodes":source.episodes.len(), "model_fit_calls":0,
                "old_deadline":39, "new_deadlines":[39,40,41],
                "unchanged_old_sla_claim":false, "general_stream_freshness_claim":false,
                "authority":"DENY_ALL", "pouw":false
            });
            let digest = write_new(
                &root,
                "predictions.json",
                &json!({"binding":binding,"views":views}),
            )?;
            write_new(
                &root,
                "SUMMARY.json",
                &json!({"prediction_sha256":digest.to_string(),"binding":binding}),
            )?;
            println!(
                "{}",
                json!({"prediction_sha256":digest.to_string(),"binding":binding})
            );
        }
        _ => return Err(
            "usage: fit|fit-cached INPUT SHA OUTPUT | predict|deadline MODEL SHA SOURCE SHA OUTPUT"
                .into(),
        ),
    }
    Ok(())
}

#[cfg(test)]
#[path = "support/native_sparse_tests.rs"]
mod tests;
