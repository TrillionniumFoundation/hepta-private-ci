//! Read an explicitly pinned data artifact through the native immutable head codec.
//! This example never opens an owner, changes a selector, or runs an action.

use std::error::Error;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_neuron::CELL_HEAD_ARTIFACT_PROFILE_V1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use codex_hepta_types::Digest32;

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() == 1 && args[0] == "--help" {
        println!("cell_head_artifact_readback_v1 ARTIFACT_PATH EXPECTED_SHA256");
        return Ok(());
    }
    let [path, expected] = args.as_slice() else {
        return Err("expected artifact path and independently supplied SHA256".into());
    };
    let expected: Digest32 = expected.to_str().ok_or("digest must be UTF-8")?.parse()?;
    if expected.is_zero() {
        return Err("expected artifact digest is required".into());
    }
    let file = open_artifact(&PathBuf::from(path))?;
    let mut bytes = Vec::new();
    file.take(MAX_CELL_HEAD_ARTIFACT_BYTES_V1 as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > MAX_CELL_HEAD_ARTIFACT_BYTES_V1 {
        return Err("artifact byte limit exceeded".into());
    }
    let observed = Digest32::of_bytes(&bytes);
    if observed != expected {
        return Err("artifact does not match the supplied pin".into());
    }
    let artifact = CellHeadArtifactV1::from_bytes(&bytes)?;
    let head = artifact.head();
    println!(
        "{}",
        serde_json::json!({
            "schema": "hepta-cell-head-native-readback-v1",
            "artifact_sha256": observed.to_string(),
            "artifact_bytes": bytes.len(),
            "profile": CELL_HEAD_ARTIFACT_PROFILE_V1,
            "canonical_codec_accepted": true,
            "cell_id": head.cell_id().as_str(),
            "generation": head.generation().get(),
            "encoder_digest": head.encoder_digest().to_string(),
            "head_digest": head.head_digest().to_string(),
            "input_width": head.input_width(),
            "action_width": head.action_width(),
            "weight_count": head.weights_q24().len(),
            "bias_count": head.bias_q24().len(),
            "owner_opened": false,
            "model_action_executed": false,
            "production_adoption": false
        })
    );
    Ok(())
}

fn open_artifact(path: &Path) -> Result<File, Box<dyn Error>> {
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;

        // Validate the opened object without waiting for a FIFO writer. Checking
        // path metadata before opening would leave a path-replacement race.
        options.custom_flags(libc::O_NONBLOCK);
    }
    let file = options.open(path)?;
    if !file.metadata()?.is_file() {
        return Err("artifact must be a regular file".into());
    }
    Ok(file)
}

#[cfg(test)]
#[path = "cell_head_artifact_readback_v1/readback_tests.rs"]
mod tests;
