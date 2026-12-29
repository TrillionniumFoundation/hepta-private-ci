use crate::support::*;
use codex_hepta_neuron::{
    SharedEncoderDriver, SharedEncoderDriverError, SharedEncoderOutputV1, SharedEncoderRequestV1,
    canonical_shared_encoder_feature_digest_v1,
};
use std::io::Write;
use std::path::PathBuf;
use std::process::{Command, Stdio};

pub struct HiaDriver {
    pub worker_path: PathBuf,
    pub request: Value,
    pub calls: usize,
    pub result: Option<Value>,
    pub error: Option<String>,
}
impl HiaDriver {
    fn forward(&mut self, request: &SharedEncoderRequestV1) -> Result<SharedEncoderOutputV1> {
        self.calls += 1;
        self.request["encoded_input"] = json!(request.input_features_q24);
        let mut child = Command::new("/usr/bin/timeout")
            .arg("20s")
            .arg(text(&self.request, "python")?)
            .arg("-B")
            .arg(&self.worker_path)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        child
            .stdin
            .take()
            .ok_or("missing stdin")?
            .write_all(&serde_json::to_vec(&self.request)?)?;
        let output = child.wait_with_output()?;
        require(
            output.status.success(),
            &format!(
                "HIA worker failed: {}",
                String::from_utf8_lossy(&output.stderr)
            ),
        )?;
        let response: Value = serde_json::from_slice(&output.stdout)?;
        self.result = Some(response.clone());
        require(
            response["ok"] == true,
            &format!("HIA worker rejected: {}", response["error"]),
        )?;
        let features = integers(&response["features_q24"])?;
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
impl SharedEncoderDriver for HiaDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        match self.forward(request) {
            Ok(value) => Ok(value),
            Err(error) => {
                self.error = Some(error.to_string());
                Err(SharedEncoderDriverError::Rejected)
            }
        }
    }
}
