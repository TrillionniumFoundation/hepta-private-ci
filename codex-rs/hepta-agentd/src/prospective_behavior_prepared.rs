use super::wire::*;
use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::cell_semantic_process::read_bounded;
use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::cell_semantic_wire::require_digest;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;

/// Complete source bytes from one actual create-only producer invocation.
/// Its private constructor checks transport and entropy arithmetic, not native
/// principal/fold independence. Effect admission remains a separate owner.
pub struct PreparedProspectiveBehaviorV1 {
    pub(super) directory: PathBuf,
    pub(super) request: ProspectiveBehaviorRequestV1,
    pub(super) public: SoftwareInferenceRequestV1,
    pub(super) prepared: Vec<u8>,
    pub(super) source: Vec<u8>,
    pub(super) chosen: usize,
    pub(super) started_ms: u64,
    pub(super) completed_ms: u64,
}

impl PreparedProspectiveBehaviorV1 {
    pub fn source_bytes(&self) -> &[u8] {
        &self.source
    }
    pub fn source_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.source)
    }
    pub fn chosen_candidate_id(&self) -> &str {
        &self.public.candidates[self.chosen].candidate_id
    }
    pub fn request(&self) -> &ProspectiveBehaviorRequestV1 {
        &self.request
    }
    pub fn public_request(&self) -> &SoftwareInferenceRequestV1 {
        &self.public
    }
    pub fn preparation_directory(&self) -> &Path {
        &self.directory
    }
}

pub(super) fn recover(
    path: &Path,
    request: ProspectiveBehaviorRequestV1,
    public: SoftwareInferenceRequestV1,
    workload: Digest32,
    sources: &BTreeMap<PathBuf, Digest32>,
) -> SemanticPredictionResultV1<PreparedProspectiveBehaviorV1> {
    request.validate(&public)?;
    let terminal = read_bounded(&path.join("terminal.json"), 65536)?;
    let t: serde_json::Value = serde_json::from_slice(&terminal)?;
    if t["schema"] != "hepta.agentd.prospective-prepare-terminal.v1"
        || t["exit_code"] != 0
        || t["interrupted"] != false
        || t["request_sha256"] != Digest32::of_bytes(&request.bytes()?).to_string()
    {
        return Err("original prospective producer did not finish successfully".into());
    }
    let started_ms = t["started_unix_ms"]
        .as_u64()
        .ok_or("original start clock missing")?;
    let completed_ms = t["completed_unix_ms"]
        .as_u64()
        .ok_or("original completion clock missing")?;
    if started_ms == 0 || completed_ms < started_ms || completed_ms - started_ms > 31_000 {
        return Err("bounded actual draw clock required".into());
    }
    let stdout = read_pinned(
        &path.join("stdout.json"),
        require_digest(t["stdout_sha256"].as_str().ok_or("stdout pin")?)?,
        65536,
    )?;
    let stderr = read_pinned(
        &path.join("stderr.log"),
        require_digest(t["stderr_sha256"].as_str().ok_or("stderr pin")?)?,
        65536,
    )?;
    let summary: serde_json::Value = serde_json::from_slice(&stdout)?;
    let prepared = read_pinned(
        &path.join("draw/PREPARED.json"),
        require_digest(summary["prepared_sha256"].as_str().ok_or("prepared pin")?)?,
        1024 * 1024,
    )?;
    let value: serde_json::Value = serde_json::from_slice(&prepared)?;
    let original_request = read_pinned(
        &path.join("draw/REQUEST.json"),
        require_digest(value["request_sha256"].as_str().ok_or("request pin")?)?,
        65536,
    )?;
    let sample = read_pinned(
        &path.join("draw/SAMPLE.json"),
        require_digest(value["sample_sha256"].as_str().ok_or("sample pin")?)?,
        65536,
    )?;
    let s: serde_json::Value = serde_json::from_slice(&sample)?;
    if serde_json::from_slice::<ProspectiveBehaviorRequestV1>(&original_request)? != request
        || value["request"] != serde_json::to_value(&request)?
        || value["sample"] != s
        || value["public_request"] != serde_json::to_value(&public)?
        || value["workload_sha256"] != workload.to_string()
        || value["public_request_sha256"]
            != Digest32::of_bytes(&public.canonical_bytes()?).to_string()
    {
        return Err(
            "prospective producer changed original public request or source binding".into(),
        );
    }
    let hex = s["random_bytes_hex"]
        .as_str()
        .ok_or("actual entropy bytes missing")?;
    if hex.len() != 16
        || !hex
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    {
        return Err("exact eight entropy bytes required".into());
    }
    let mut raw = [0_u8; 8];
    for (i, b) in raw.iter_mut().enumerate() {
        *b = u8::from_str_radix(&hex[2 * i..2 * i + 2], 16)?;
    }
    let entropy = u64::from_le_bytes(raw);
    let chosen = (entropy & 1) as usize;
    let began = s["started_unix_ns"].as_u64().ok_or("draw start clock")?;
    let sampled = s["sampled_unix_ns"].as_u64().ok_or("draw clock")?;
    let finished = value["prepared_unix_ns"].as_u64().ok_or("prepared clock")?;
    let candidate = &public.candidates[chosen];
    let view = Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(
        &candidate.view,
    )?)?)
    .to_string();
    if s["schema"] != "hepta.prospective-behavior-sample.v1"
        || s["generator"] != "os.urandom"
        || s["u64_le"].as_u64() != Some(entropy)
        || s["rule"] != "u64_le & 1"
        || s["chosen_index"].as_u64() != Some(chosen as u64)
        || s["request_sha256"] != value["request_sha256"]
        || s["behavior_probabilities"] != serde_json::json!([0.5, 0.5])
        || s["behavior_probability"] != 0.5
        || !(started_ms <= began / 1_000_000
            && began <= sampled
            && sampled <= finished
            && finished / 1_000_000 <= completed_ms)
        || value["schema"] != "hepta.prospective-program-prepared.v1"
        || value["chosen_index"].as_u64() != Some(chosen as u64)
        || value["chosen_candidate_id"] != candidate.candidate_id
        || value["chosen_public_sha256"] != view
        || value["actual_program_attempts"] != 0
        || value["outcome_labels_consumed"] != 0
        || value["effect_authority"] != false
        || value["adoption_status"] != "NO_ADOPTION"
        || value["owner_identity_status"] != "ASSERTED_BY_CALLER_REQUIRES_NATIVE_OWNER_BINDING"
        || value["policy_provenance_status"]
            != "REQUIRES_ORIGINAL_NATIVE_PREDECISION_POLICY_EVIDENCE"
    {
        return Err("actual predecision entropy, chronology or unprivileged scope changed".into());
    }
    if summary["chosen_candidate_id"] != value["chosen_candidate_id"]
        || summary["chosen_public_sha256"] != value["chosen_public_sha256"]
        || summary["sample_sha256"] != value["sample_sha256"]
        || summary["behavior_probability"] != 0.5
        || summary["actual_program_attempts"] != 0
        || summary["effect_authority"] != false
    {
        return Err("prospective terminal summary changed its original draw".into());
    }
    for (role, policy) in &request.policies {
        if value["policy_sha256"][role]
            != Digest32::of_bytes(&canonical_policy(&serde_json::to_value(policy)?)?).to_string()
        {
            return Err(
                "frozen policy digest or exact canonical probability encoding differs".into(),
            );
        }
    }
    let expected: BTreeMap<_, _> = sources
        .iter()
        .filter(|(p, _)| p.parent() == Some(Path::new("experiments/verification_cell_verify1")))
        .map(|(p, d)| {
            Ok((
                p.file_name()
                    .ok_or("source filename")?
                    .to_string_lossy()
                    .into_owned(),
                d.to_string(),
            ))
        })
        .collect::<SemanticPredictionResultV1<_>>()?;
    if value["source_sha256"] != serde_json::to_value(&expected)? {
        return Err("prepared transitive source roster differs".into());
    }
    let mut source = b"hepta.agentd.original-prospective-behavior-source.v1".to_vec();
    for part in [
        &original_request,
        &sample,
        &prepared,
        &terminal,
        &stdout,
        &stderr,
    ] {
        source.extend_from_slice(&(part.len() as u64).to_le_bytes());
        source.extend_from_slice(part);
    }
    Ok(PreparedProspectiveBehaviorV1 {
        directory: path.to_path_buf(),
        request,
        public,
        prepared,
        source,
        chosen,
        started_ms,
        completed_ms,
    })
}
