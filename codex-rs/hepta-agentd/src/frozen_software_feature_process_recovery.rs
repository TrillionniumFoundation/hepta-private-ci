//! Read-only reconciliation of the exact owned feature transaction.
use super::*;
use crate::cell_semantic_wire::require_digest;
use crate::frozen_software_feature_source::FrozenFeatureProcessSourceV1;
use std::io::Read;

impl FrozenSoftwareFeatureProcessV1 {
    /// No current development checkout is read and no Python child is started.
    /// A partial or failed original attempt stays refused without a retry path.
    pub fn recover_completed(&self, request: SoftwareInferenceRequestV1, attempt: &Path) -> Result<FrozenSoftwareFeaturesV1> {
        for (relative,digest) in &self.config.source_pins {
            read_pinned(&attempt.join("package").join(relative),*digest,512*1024)?;
        }
        if !self.config.source_pins.contains_key(Path::new("experiments/__init__.py"))
            && read_bounded(&attempt.join("package/experiments/__init__.py"),256)? != NAMESPACE {
            return Err("original feature namespace changed".into());
        }
        read_pinned(&attempt.join("assets.json"),self.config.assets_digest,1024*1024)?;
        read_pinned(&attempt.join("basis.json"),self.config.basis_digest,64*1024)?;
        read_pinned(&attempt.join("source-manifest.json"),Digest32::of_bytes(&self.source_manifest),64*1024)?;
        if read_bounded(&attempt.join("bootstrap.py"),1024)? != BOOTSTRAP.as_bytes() { return Err("original isolated feature bootstrap changed".into()); }
        let terminal: Terminal = serde_json::from_slice(&read_bounded(&attempt.join("terminal.json"),8192)?)?;
        let mut input = request.canonical_bytes()?;
        let digest = Digest32::of_bytes(&input); input.push(b'\n');
        if terminal.schema != "hepta.agentd.frozen-feature-process-terminal.v1"
            || terminal.pid == 0 || terminal.exit_code != Some(0) || terminal.signal.is_some() || terminal.refusal.is_some()
            || terminal.process_elapsed_nanos == 0 || terminal.preparation_elapsed_nanos == 0
            || terminal.process_elapsed_nanos >= self.config.maximum_elapsed.as_nanos()
            || terminal.maximum_elapsed_nanos != self.config.maximum_elapsed.as_nanos() || terminal.device != self.config.device.argument()
            || require_digest(&terminal.request_sha256)? != digest || require_digest(&terminal.basis_sha256)? != self.basis.digest()
            || require_digest(&terminal.assets_sha256)? != self.config.assets_digest
            || require_digest(&terminal.implementation_manifest_sha256)? != Digest32::of_bytes(&self.source_manifest)
            || require_digest(&terminal.bootstrap_sha256)? != Digest32::of_bytes(BOOTSTRAP.as_bytes())
            || read_bounded(&attempt.join("request.json"),65536)? != input {
            return Err("original feature process is incomplete, failed, over budget, or differently bound".into());
        }
        let response = read_pinned(&attempt.join("stdout.json"),require_digest(&terminal.stdout_sha256)?,256*1024)?;
        read_pinned(&attempt.join("stderr.log"),require_digest(&terminal.stderr_sha256)?,64*1024)?;
        let operations = read_bounded(&attempt.join("source-journal/operations.jsonl"),512*1024)?;
        let plan = read_bounded(&attempt.join("source-journal/plan.json"),64*1024)?;
        FrozenSoftwareFeaturesV1::from_completed_process(request,self.basis.clone(),FrozenFeatureProcessSourceV1 {
            response:&response,operations:&operations,plan:&plan,implementation_manifest:&self.source_manifest,
            assets_digest:self.config.assets_digest,process_elapsed_nanos:terminal.process_elapsed_nanos,
        })
    }
}

pub(super) fn file_digest(path: &Path) -> Result<Digest32> {
    use sha2::Digest;
    let mut file=File::open(path)?;
    let mut hash=sha2::Sha256::new();
    let mut buffer=[0_u8;8192];
    loop {
        let count=file.read(&mut buffer)?;
        if count==0 { break; }
        hash.update(&buffer[..count]);
    }
    Ok(Digest32::from_array(hash.finalize().into()))
}
