//! Version 2: nine-feature budget-aware process adapter.
//! Kept separate from the frozen, qualified eight-feature v1 adapter.
//! The configured command owns one local provider scope. This adapter grants
//! no inference.control, effect, or production writer authority.

use codex_hepta_neuron::canonical_shared_encoder_feature_digest_v1;
use codex_hepta_neuron::canonical_shared_encoder_input_digest_v1;
use codex_hepta_neuron::SharedEncoderDriver;
use codex_hepta_neuron::SharedEncoderDriverError;
use codex_hepta_neuron::SharedEncoderOutputV1;
use codex_hepta_neuron::SharedEncoderRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use serde_json::json;
use serde_json::Value;
use std::io::Read;
use std::io::Write;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

const Q24_LIMIT: i64 = 8 * (1_i64 << 24);
const RESPONSE_LIMIT: usize = 64 * 1024;
const STDERR_LIMIT: usize = 16 * 1024;

/// One fixed command/scope and model generation. A started but unverified
/// invocation poisons this adapter; recovery must inspect the original request.
pub struct ProcessSharedEncoderDriver {
    pub argv: Vec<String>,
    pub cwd: PathBuf,
    pub provider_scope: String,
    pub generation: Generation,
    pub encoder_digest: Digest32,
    pub expected_revision: u64,
    pub timeout: Duration,
    pub attempted_calls: u64,
    pub successful_calls: u64,
    pub indeterminate: bool,
    pub receipts: Vec<Value>,
}

fn bounded_read(reader: impl Read, maximum: usize) -> std::io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    reader.take((maximum + 1) as u64).read_to_end(&mut bytes)?;
    if bytes.len() > maximum {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "provider output exceeds declared bound",
        ));
    }
    Ok(bytes)
}

impl SharedEncoderDriver for ProcessSharedEncoderDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        if self.indeterminate {
            return Err(SharedEncoderDriverError::Indeterminate);
        }
        if self.argv.is_empty()
            || self.argv.len() > 32
            || self.provider_scope.is_empty()
            || self.provider_scope.len() > 128
            || self.timeout.is_zero()
            || self.timeout > Duration::from_secs(60)
            || request.generation != self.generation
            || request.encoder_digest != self.encoder_digest
            || request.input_features_q24.len() != 6
            || request
                .input_features_q24
                .iter()
                .any(|v| !(0..=Q24_LIMIT).contains(v))
            || canonical_shared_encoder_input_digest_v1(&request.input_features_q24)
                != request.input_digest
        {
            return Err(SharedEncoderDriverError::Rejected);
        }
        let next_revision = self
            .expected_revision
            .checked_add(1)
            .ok_or(SharedEncoderDriverError::Rejected)?;
        let wire = json!({"schema":"hcsn.shared-encoder.bridge.v2",
            "request_id":request.request_id.as_str(), "generation":request.generation.get(),
            "encoder_digest":request.encoder_digest.to_string(), "input_digest":request.input_digest.to_string(),
            "input_features_q24":request.input_features_q24, "expected_revision":self.expected_revision});
        let mut input =
            serde_json::to_vec(&wire).map_err(|_| SharedEncoderDriverError::Rejected)?;
        input.push(b'\n');
        let start = Instant::now();
        let mut child = Command::new(&self.argv[0])
            .args(&self.argv[1..])
            .current_dir(&self.cwd)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|_| SharedEncoderDriverError::Unavailable)?;
        self.attempted_calls += 1;
        // The backend may commit as soon as it starts. Clear only after checking
        // its complete response; a failed acknowledgement cannot imply no work.
        self.indeterminate = true;
        let mut stdin = child
            .stdin
            .take()
            .ok_or(SharedEncoderDriverError::Indeterminate)?;
        let stdout = child
            .stdout
            .take()
            .ok_or(SharedEncoderDriverError::Indeterminate)?;
        let stderr = child
            .stderr
            .take()
            .ok_or(SharedEncoderDriverError::Indeterminate)?;
        let (input_tx, input_rx) = mpsc::channel();
        let (out_tx, out_rx) = mpsc::channel();
        let (err_tx, err_rx) = mpsc::channel();
        thread::spawn(move || {
            let _ = input_tx.send(stdin.write_all(&input));
        });
        thread::spawn(move || {
            let _ = out_tx.send(bounded_read(stdout, RESPONSE_LIMIT));
        });
        thread::spawn(move || {
            let _ = err_tx.send(bounded_read(stderr, STDERR_LIMIT));
        });
        let status = loop {
            match child.try_wait() {
                Ok(Some(status)) => break status,
                Ok(None) if start.elapsed() < self.timeout => {
                    thread::sleep(Duration::from_millis(5))
                }
                Ok(None) | Err(_) => {
                    // Only the subprocess owned by this invocation is stopped.
                    let _ = child.kill();
                    let _ = child.wait();
                    self.receipts.push(
                        json!({"request":wire,"status":"indeterminate-timeout-or-wait",
                        "elapsed_micros":start.elapsed().as_micros()}),
                    );
                    return Err(SharedEncoderDriverError::Indeterminate);
                }
            }
        };
        let drain_bound = Duration::from_millis(100);
        let input_ok = matches!(input_rx.recv_timeout(drain_bound), Ok(Ok(())));
        let stdout = out_rx
            .recv_timeout(drain_bound)
            .map_err(|_| SharedEncoderDriverError::Indeterminate)?
            .map_err(|_| SharedEncoderDriverError::Indeterminate)?;
        let stderr = err_rx
            .recv_timeout(drain_bound)
            .map_err(|_| SharedEncoderDriverError::Indeterminate)?
            .map_err(|_| SharedEncoderDriverError::Indeterminate)?;
        let elapsed_micros = start.elapsed().as_micros();
        if !status.success() || !input_ok {
            self.receipts.push(json!({"request":wire,"status":"indeterminate-subprocess", "exit_code":status.code(),
                "elapsed_micros":elapsed_micros,"stderr":String::from_utf8_lossy(&stderr)}));
            return Err(SharedEncoderDriverError::Indeterminate);
        }
        let response: Value =
            serde_json::from_slice(&stdout).map_err(|_| SharedEncoderDriverError::Indeterminate)?;
        let echo_ok = [
            "schema",
            "request_id",
            "generation",
            "encoder_digest",
            "input_digest",
        ]
        .iter()
        .all(|field| response.get(*field) == wire.get(*field));
        let values = response
            .get("feature_vector_q24")
            .and_then(Value::as_array)
            .ok_or(SharedEncoderDriverError::Indeterminate)?;
        let features: Option<Vec<i64>> = values.iter().map(Value::as_i64).collect();
        let features = features.ok_or(SharedEncoderDriverError::Indeterminate)?;
        let identity = self.encoder_digest.to_string();
        if !echo_ok
            || response.get("provider_scope").and_then(Value::as_str)
                != Some(self.provider_scope.as_str())
            || response.get("model_identity").and_then(Value::as_str) != Some(identity.as_str())
            || response.get("provider_revision").and_then(Value::as_u64) != Some(next_revision)
            || features.len() != 9
            || features
                .iter()
                .any(|v| !(-Q24_LIMIT..=Q24_LIMIT).contains(v))
        {
            self.receipts.push(
                json!({"request":wire,"response":response,"status":"indeterminate-binding",
                "elapsed_micros":elapsed_micros}),
            );
            return Err(SharedEncoderDriverError::Indeterminate);
        }
        self.expected_revision = next_revision;
        self.successful_calls += 1;
        self.indeterminate = false;
        self.receipts.push(
            json!({"request":wire,"response":response,"status":"verified",
            "elapsed_micros":elapsed_micros,"stderr_bytes":stderr.len()}),
        );
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&features),
            feature_vector_q24: features,
        })
    }
}
