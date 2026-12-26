//! Concrete exact counting for the qualified Linux x86_64 tokenizer artifact.
//!
//! This adapter does not mint a model profile, CURRENT value, or provider-tokenizer
//! identity. The admitted artifact is a retrieval encoder. A hosted model still
//! requires an independently qualified matching artifact and provider binding.

use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;

use codex_hepta_types::Digest32;
use serde::Deserialize;

use crate::ContextCompilerV2Error;
use crate::ExactTokenizerV2;
use crate::MAX_PROVIDER_FINAL_REQUEST_BYTES_V2;

const PRODUCER_SHA256: &str = "ee765db159a6b3f0d1ee8ad3cd291681963911e295fd3e1a77c04315422e11a7";
const PINS_SHA256: &str = "edf1736e10d94e9718f0533aab6082fbedf266fb1684af16bde066342f3a683c";

/// Explicit executable/artifact locations supplied by the owning host.
/// No PATH search, download, model alias, or fallback tokenizer is performed.
#[derive(Clone, Debug)]
pub struct ExactTokenizerArtifactRuntimeV1 {
    pub python: PathBuf,
    pub python_sha256: Digest32,
    pub producer: PathBuf,
    pub runtime_root: PathBuf,
    pub artifact_root: PathBuf,
}

/// Holds the identity of one actually loaded, qualified tokenizer artifact.
#[derive(Debug)]
pub struct ExactTokenizerArtifactV1 {
    runtime: ExactTokenizerArtifactRuntimeV1,
    model: String,
    revision: String,
    tokenizer_digest: Digest32,
    observation: serde_json::Value,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Inspection {
    tokenizer_digest: String,
    observation: serde_json::Value,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Count {
    schema: String,
    tokenizer_digest: String,
    payload_bytes: usize,
    payload_sha256: String,
    token_count: u64,
    token_ids_sha256: String,
}

fn unavailable(message: impl Into<String>) -> ContextCompilerV2Error {
    ContextCompilerV2Error::Tokenizer(message.into())
}

fn parse_digest(value: &str) -> Result<Digest32, ContextCompilerV2Error> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err(unavailable("invalid exact-tokenizer digest"));
    }
    let mut output = [0_u8; 32];
    for (index, byte) in output.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&value[index * 2..index * 2 + 2], /*radix*/ 16)
            .map_err(|_| unavailable("invalid exact-tokenizer digest"))?;
    }
    let digest = Digest32::from_array(output);
    if digest.is_zero() {
        return Err(unavailable("zero exact-tokenizer digest"));
    }
    Ok(digest)
}

fn read_physical(path: &Path, maximum: u64) -> Result<Vec<u8>, ContextCompilerV2Error> {
    if !path.is_absolute() {
        return Err(unavailable("exact-tokenizer path must be absolute"));
    }
    for parent in path.ancestors() {
        let metadata =
            std::fs::symlink_metadata(parent).map_err(|error| unavailable(error.to_string()))?;
        if metadata.file_type().is_symlink() {
            return Err(unavailable("exact-tokenizer path contains a symlink"));
        }
    }
    let metadata = std::fs::metadata(path).map_err(|error| unavailable(error.to_string()))?;
    if !metadata.is_file() || metadata.len() > maximum {
        return Err(unavailable("invalid bounded exact-tokenizer file"));
    }
    let bytes = std::fs::read(path).map_err(|error| unavailable(error.to_string()))?;
    if u64::try_from(bytes.len()).ok() != Some(metadata.len()) {
        return Err(unavailable("exact-tokenizer file changed during read"));
    }
    Ok(bytes)
}

impl ExactTokenizerArtifactRuntimeV1 {
    fn validate(&self) -> Result<(), ContextCompilerV2Error> {
        let python = read_physical(&self.python, /*maximum*/ 128 * 1024 * 1024)?;
        if self.python_sha256.is_zero() || Digest32::of_bytes(&python) != self.python_sha256 {
            return Err(unavailable("exact-tokenizer Python executable mismatch"));
        }
        if Digest32::of_bytes(&read_physical(&self.producer, /*maximum*/ 128 * 1024)?)
            != parse_digest(PRODUCER_SHA256)?
        {
            return Err(unavailable("exact-tokenizer producer source mismatch"));
        }
        let parent = self
            .producer
            .parent()
            .ok_or_else(|| unavailable("producer parent missing"))?;
        if Digest32::of_bytes(&read_physical(
            &parent.join("exact_tokenizer_pins.json"),
            /*maximum*/ 128 * 1024,
        )?) != parse_digest(PINS_SHA256)?
        {
            return Err(unavailable("exact-tokenizer artifact pins mismatch"));
        }
        Ok(())
    }
}

impl ExactTokenizerArtifactV1 {
    pub fn open(
        runtime: ExactTokenizerArtifactRuntimeV1,
        selected_model: &str,
        selected_revision: &str,
    ) -> Result<Self, ContextCompilerV2Error> {
        if !cfg!(all(target_os = "linux", target_arch = "x86_64")) {
            return Err(unavailable(
                "qualified tokenizer runtime requires Linux x86_64",
            ));
        }
        if selected_model.len() > 512 || selected_revision.len() != 40 {
            return Err(unavailable("invalid selected tokenizer model/revision"));
        }
        let inspected = Self::invoke(&runtime, selected_model, selected_revision, "inspect", &[])?;
        let inspected: Inspection =
            serde_json::from_slice(&inspected).map_err(|error| unavailable(error.to_string()))?;
        let tokenizer_digest = parse_digest(&inspected.tokenizer_digest)?;
        Ok(Self {
            runtime,
            model: selected_model.to_owned(),
            revision: selected_revision.to_owned(),
            tokenizer_digest,
            observation: inspected.observation,
        })
    }

    /// Exact observed artifact/runtime/normalization facts, without model CURRENT.
    pub fn observation(&self) -> &serde_json::Value {
        &self.observation
    }

    fn invoke(
        runtime: &ExactTokenizerArtifactRuntimeV1,
        model: &str,
        revision: &str,
        operation: &str,
        payload: &[u8],
    ) -> Result<Vec<u8>, ContextCompilerV2Error> {
        runtime.validate()?;
        let mut child = Command::new(&runtime.python)
            .args(["-I", "-B"])
            .arg(&runtime.producer)
            .arg(operation)
            .arg("--artifact-root")
            .arg(&runtime.artifact_root)
            .arg("--runtime-root")
            .arg(&runtime.runtime_root)
            .arg("--model")
            .arg(model)
            .arg("--revision")
            .arg(revision)
            .env("TOKENIZERS_PARALLELISM", "false")
            .env("HF_HUB_OFFLINE", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|error| unavailable(error.to_string()))?;
        let input = child
            .stdin
            .take()
            .ok_or_else(|| unavailable("tokenizer stdin missing"))?;
        // Drain stdout/stderr concurrently with input. The pinned helper enforces
        // 30 wall seconds, 15 CPU seconds and 1 GiB; it never truncates a payload.
        let (output, written) = std::thread::scope(|scope| {
            let writer = scope.spawn(move || {
                let mut input = input;
                input.write_all(payload)
            });
            (child.wait_with_output(), writer.join())
        });
        let output = output.map_err(|error| unavailable(error.to_string()))?;
        if !output.status.success() {
            return Err(unavailable(format!(
                "exact-tokenizer helper failed: {}",
                output.status
            )));
        }
        written
            .map_err(|_| unavailable("exact-tokenizer writer panicked"))?
            .map_err(|error| unavailable(error.to_string()))?;
        if output.stdout.len() > 16 * 1024 || !output.stderr.is_empty() {
            return Err(unavailable("invalid exact-tokenizer helper response"));
        }
        Ok(output.stdout)
    }
}

impl ExactTokenizerV2 for ExactTokenizerArtifactV1 {
    fn tokenizer_digest(&self) -> Digest32 {
        self.tokenizer_digest
    }

    fn count_tokens(&self, payload: &[u8]) -> Result<u64, ContextCompilerV2Error> {
        if payload.is_empty() || payload.len() > MAX_PROVIDER_FINAL_REQUEST_BYTES_V2 {
            return Err(unavailable(
                "invalid complete exact-tokenizer payload length",
            ));
        }
        let output = Self::invoke(&self.runtime, &self.model, &self.revision, "count", payload)?;
        let output: Count =
            serde_json::from_slice(&output).map_err(|error| unavailable(error.to_string()))?;
        if output.schema != "hepta.exact-tokenizer-artifact-count.v1"
            || parse_digest(&output.tokenizer_digest)? != self.tokenizer_digest
            || output.payload_bytes != payload.len()
            || parse_digest(&output.payload_sha256)? != Digest32::of_bytes(payload)
            || output.token_count == 0
            || output.token_count > 4_000_000
        {
            return Err(unavailable(
                "exact-tokenizer count does not bind complete input",
            ));
        }
        parse_digest(&output.token_ids_sha256)?;
        Ok(output.token_count)
    }
}
