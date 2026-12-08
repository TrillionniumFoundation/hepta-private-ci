//! Exact ordinary count-memory artifacts, distinct from neural StemV1 models.
//! Decoding authenticates content against supplied pins, not a current owner.
use codex_hepta_types::Digest32;

use crate::cell_semantic_wire::SemanticPredictionResultV1 as Result;
use crate::source_memory_raw::RawObject;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SourceMemoryArtifactPinsV1 {
    pub policy: Digest32,
    pub domain: Digest32,
    pub checkpoint: Digest32,
}

/// Complete source bytes remain available for the real artifact/Memory owners.
/// This type grants no execution, training, calibrated-risk or adoption rights.
pub struct SourceMemoryArtifactV1 {
    pins: SourceMemoryArtifactPinsV1,
    mode: String,
    source: Digest32,
    runtime: Digest32,
    training: Digest32,
    calibration: Digest32,
    policy_bytes: Vec<u8>,
    domain_bytes: Vec<u8>,
}

impl SourceMemoryArtifactV1 {
    pub fn from_original_bytes(
        policy: &[u8],
        domain: &[u8],
        checkpoint: &[u8],
        pins: SourceMemoryArtifactPinsV1,
    ) -> Result<Self> {
        for (bytes, expected) in [
            (policy, pins.policy),
            (domain, pins.domain),
            (checkpoint, pins.checkpoint),
        ] {
            if bytes.len() > 4 * 1024 * 1024 || Digest32::of_bytes(bytes) != expected {
                return Err("complete original artifact pin mismatch".into());
            }
        }
        let p = RawObject::parse(policy)?;
        let d = RawObject::parse(domain)?;
        let c = RawObject::parse(checkpoint)?;
        p.fields("adoption_status backend calibration calibration_dataset_sha256 complete_checkpoint_sha256 domain_assessment domain_sidecar_sha256 effect_authority kind learning_provenance memory native_qualification neural_encoder_identity parent_checkpoint_sha256 parent_protocol_sha256 qualified_risk representation retained_original_training_programs risk_estimator_sha256 runtime schema source_sha256 train_dataset_sha256")?;
        d.fields("assessment binding descriptor descriptor_sha256 public_target")?;
        c.fields("actual_original_train_programs adoption_status authority calibration calibration_reused_without_refit memories original_training_sha256 parent_checkpoint_sha256 parent_protocol_sha256 prior schema")?;
        for (key, expected) in [
            ("schema", "hepta.source-memory-policy-artifact.recovery-v2"),
            ("kind", "Policy"),
            ("learning_provenance", "DatasetDerived"),
            ("backend", "ordinary_public_source_count_memory"),
            ("adoption_status", "NO_ADOPTION"),
        ] {
            if p.text(key)? != expected {
                return Err("unregistered memory artifact".into());
            }
        }
        for key in ["native_qualification", "effect_authority"] {
            p.require_literal(key, "false")?;
        }
        for key in ["qualified_risk", "neural_encoder_identity"] {
            p.require_literal(key, "null")?;
        }
        c.require_literal("authority", "false")?;
        c.require_literal("calibration_reused_without_refit", "true")?;
        if c.text("schema")? != "hepta.alpha-memory-development-checkpoint.v1"
            || c.text("adoption_status")? != "NO_ADOPTION"
            || p.digest("complete_checkpoint_sha256")? != pins.checkpoint
            || p.digest("domain_sidecar_sha256")? != pins.domain
        {
            return Err("original development checkpoint required".into());
        }
        let mode = p.text("representation")?;
        if !matches!(mode.as_str(), "identity" | "alpha") {
            return Err("unsupported memory mode".into());
        }
        let memories = c.object("memories")?;
        memories.fields("identity alpha")?;
        if p.raw("memory")? != memories.raw(&mode)?
            || p.raw("calibration")? != c.raw("calibration")?
        {
            return Err("complete restored state or calibration differs".into());
        }
        for key in ["parent_checkpoint_sha256", "parent_protocol_sha256"] {
            if p.digest(key)? != c.digest(key)? {
                return Err("parent lineage differs".into());
            }
        }
        let memory = p.object("memory")?;
        let records: Vec<Box<serde_json::value::RawValue>> =
            serde_json::from_str(memory.raw("training_records")?)?;
        if !(1..=4096).contains(&records.len())
            || memory.text("mode")? != mode
            || memory.count("original_programs")? != records.len() as u64
            || p.count("retained_original_training_programs")? != records.len() as u64
            || c.count("actual_original_train_programs")? != records.len() as u64
        {
            return Err("complete bounded original training state required".into());
        }
        let descriptor = d.object("descriptor")?;
        let binding = d.object("binding")?;
        let assessment = d.object("assessment")?;
        let source = p.hash("source_sha256")?;
        let runtime = p.hash("runtime")?;
        let training = p.digest("train_dataset_sha256")?;
        let calibration = p.digest("calibration_dataset_sha256")?;
        if descriptor.text("schema")? != "hepta.source-memory-estimator.recovery-v2"
            || descriptor.text("mode")? != mode
            || p.object("runtime")?.text("schema")?
                != "hepta.source-memory-runtime-semantics.recovery-v3"
            || d.digest("descriptor_sha256")? != d.hash("descriptor")?
            || p.digest("risk_estimator_sha256")? != d.hash("descriptor")?
            || training != c.digest("original_training_sha256")?
            || calibration != p.object("calibration")?.digest("data_sha256")?
        {
            return Err("acyclic estimator identity differs".into());
        }
        for (key, expected) in [
            ("checkpoint_sha256", pins.checkpoint),
            ("memory_snapshot_canonical_sha256", p.hash("memory")?),
            (
                "calibration_mapping_canonical_sha256",
                p.hash("calibration")?,
            ),
            ("recursive_source_manifest_canonical_sha256", source),
            ("runtime_semantics_canonical_sha256", runtime),
        ] {
            if descriptor.digest(key)? != expected {
                return Err("estimator component differs".into());
            }
        }
        for (key, expected) in [
            ("checkpoint_sha256", pins.checkpoint),
            ("risk_estimator_sha256", d.hash("descriptor")?),
            (
                "calibration_mapping_canonical_sha256",
                p.hash("calibration")?,
            ),
            ("training_dataset_sha256", training),
            ("calibration_dataset_sha256", calibration),
        ] {
            if binding.digest(key)? != expected {
                return Err("domain lineage differs".into());
            }
        }
        for key in [
            "original_train_domain",
            "original_calibration_domain",
            "receipt",
        ] {
            binding.require_literal(key, "null")?;
        }
        for key in ["native_authority", "qualified_risk_scope"] {
            assessment.require_literal(key, "false")?;
        }
        for key in ["qualified_risk", "integrity"] {
            assessment.require_literal(key, "null")?;
        }
        if binding.text("schema")? != "hepta.source-memory-domain-binding.recovery-v2"
            || assessment.text("schema")? != "hepta.source-memory-domain-assessment.recovery-v2"
            || assessment.text("status")? != "UNBOUND"
            || assessment.text("adoption_status")? != "NO_ADOPTION"
            || assessment.digest("binding_sha256")? != d.hash("binding")?
            || assessment.digest("public_target_sha256")? != d.hash("public_target")?
            || p.raw("domain_assessment")? != d.raw("assessment")?
        {
            return Err("unqualified original domain assessment required".into());
        }
        Ok(Self {
            pins,
            mode,
            source,
            runtime,
            training,
            calibration,
            policy_bytes: policy.to_vec(),
            domain_bytes: domain.to_vec(),
        })
    }
    pub fn pins(&self) -> SourceMemoryArtifactPinsV1 {
        self.pins
    }
    pub fn mode(&self) -> &str {
        &self.mode
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source
    }
    pub fn runtime_digest(&self) -> Digest32 {
        self.runtime
    }
    pub fn training_dataset_digest(&self) -> Digest32 {
        self.training
    }
    pub fn calibration_dataset_digest(&self) -> Digest32 {
        self.calibration
    }
    pub fn policy_bytes(&self) -> &[u8] {
        &self.policy_bytes
    }
    pub fn domain_bytes(&self) -> &[u8] {
        &self.domain_bytes
    }
}

#[cfg(test)]
#[path = "source_memory_artifact_tests.rs"]
mod tests;
