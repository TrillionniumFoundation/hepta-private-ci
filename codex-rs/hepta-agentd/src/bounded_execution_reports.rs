//! Finite measured readiness for one sealed, pure software workload.
//! This is deliberately not an independent-selection or adoption certificate.

use std::collections::BTreeMap;
use std::path::PathBuf;

use codex_hepta_types::Digest32;

use crate::SemanticEncoderIdentityV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::cell_semantic_wire::public_canonical_bytes;
use crate::cell_semantic_wire::require_digest;

use crate::bounded_execution_measurements as measurements;
use crate::bounded_execution_membership as membership;

#[path = "bounded_execution_selected.rs"]
mod selected;
pub use selected::SelectedSoftwareOriginalReportsV1;
pub use selected::SelectedSoftwareSelectorV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct BoundedExecutionReportPinsV1 {
    pub policy: Digest32,
    pub qualification: Digest32,
    pub workload: Digest32,
    pub membership: Digest32,
    pub checkpoint: Digest32,
    pub source_manifest: Digest32,
}

pub struct BoundedExecutionOriginalReportsV1<'a> {
    pub policy: &'a [u8],
    pub qualification: &'a [u8],
    pub workload: &'a [u8],
    pub membership: &'a [u8],
    pub checkpoint: &'a [u8],
    pub source_manifest: &'a [u8],
}

/// Private construction requires all pinned original reports and independent
/// numerical/membership checks. The evaluator must still sign each current use.
#[derive(Clone, Debug)]
pub struct BoundedExecutionQualificationV1 {
    pins: BoundedExecutionReportPinsV1,
    objective_class: Digest32,
    encoder: SemanticEncoderIdentityV1,
    implementation: Digest32,
    source_pins: BTreeMap<PathBuf, Digest32>,
    tasks: BTreeMap<String, SoftwareInferenceRequestV1>,
    measured_ece_ppm: u32,
    source: Vec<u8>,
    source_digest: Digest32,
    selected_scope: Option<SelectedSoftwareSelectorV1>,
}

impl BoundedExecutionQualificationV1 {
    pub fn from_original_reports(
        pins: BoundedExecutionReportPinsV1,
        originals: BoundedExecutionOriginalReportsV1<'_>,
    ) -> SemanticPredictionResultV1<Self> {
        let entries = [
            (pins.policy, originals.policy),
            (pins.qualification, originals.qualification),
            (pins.workload, originals.workload),
            (pins.membership, originals.membership),
            (pins.checkpoint, originals.checkpoint),
            (pins.source_manifest, originals.source_manifest),
        ];
        let mut source = b"hepta.agentd.bounded-execution-original-reports.v1".to_vec();
        for (pin, bytes) in entries {
            if pin.is_zero()
                || bytes.is_empty()
                || bytes.len() > 1024 * 1024
                || Digest32::of_bytes(bytes) != pin
            {
                return Err("bounded readiness original report changed or missing".into());
            }
            source.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
            source.extend_from_slice(bytes);
        }
        if source.len() > 4 * 1024 * 1024 {
            return Err("bounded readiness aggregate source limit".into());
        }
        let policy: serde_json::Value = serde_json::from_slice(originals.policy)?;
        let qualification: serde_json::Value = serde_json::from_slice(originals.qualification)?;
        let checkpoint: serde_json::Value = serde_json::from_slice(originals.checkpoint)?;
        let measured_ece_ppm = measurements::require_measurements(&policy, &qualification)?;
        if checkpoint["schema"] != "hepta.software-pred-checkpoint.v1"
            || checkpoint["target"] != "goal_error"
            || checkpoint["source_plan_sha256"]
                != qualification["checkpoint_bindings"]["plan_sha256"]
            || qualification["host_replay"]["checkpoint_sha256"].as_str()
                != Some(pins.checkpoint.to_string().as_str())
            || qualification["host_replay"]["source_plan_sha256"]
                != checkpoint["source_plan_sha256"]
            || qualification["host_replay"]["actual_operations_sha256"]
                != qualification["original_operations_sha256"]
        {
            return Err("readiness checkpoint does not share the original sealed plan".into());
        }
        let head_ids = qualification["checkpoint_bindings"]["exported_readout_parameter_sha256"]
            .as_array()
            .ok_or("original exported readout identities absent")?;
        let heads = checkpoint["heads"]
            .as_array()
            .ok_or("actual readout heads absent")?;
        if head_ids.len() != 2
            || heads.len() != 2
            || heads
                .iter()
                .zip(head_ids)
                .any(|(head, digest)| &head["parameters_sha256"] != digest)
            || checkpoint["calibration"]["sha256"]
                != qualification["checkpoint_bindings"]["exported_calibration_mapping_sha256"]
        {
            return Err(
                "exported parameters/calibration differ from their pre-confirmation seal".into(),
            );
        }
        for value in head_ids
            .iter()
            .chain(std::iter::once(&checkpoint["calibration"]["sha256"]))
        {
            require_digest(
                value
                    .as_str()
                    .ok_or("original numerical parameter identity absent")?,
            )?;
        }
        let encoder: SemanticEncoderIdentityV1 =
            serde_json::from_value(checkpoint["encoder_identity"].clone())?;
        encoder.validate()?;
        let qualified_encoder: SemanticEncoderIdentityV1 = serde_json::from_value(
            qualification["checkpoint_bindings"]["encoder_identity"].clone(),
        )?;
        if encoder != qualified_encoder {
            return Err("readiness encoder changed".into());
        }
        Self::finish(pins, originals, encoder, measured_ece_ppm, source, None)
    }

    fn finish(
        pins: BoundedExecutionReportPinsV1,
        originals: BoundedExecutionOriginalReportsV1<'_>,
        encoder: SemanticEncoderIdentityV1,
        measured_ece_ppm: u32,
        source: Vec<u8>,
        selected_scope: Option<SelectedSoftwareSelectorV1>,
    ) -> SemanticPredictionResultV1<Self> {
        let manifest: BTreeMap<String, String> = serde_json::from_slice(originals.source_manifest)?;
        if !(10..=64).contains(&manifest.len()) {
            return Err("complete bounded Python implementation manifest required".into());
        }
        let mut source_pins = BTreeMap::new();
        for (name, digest) in &manifest {
            let path = PathBuf::from(name);
            if path.is_absolute()
                || path
                    .components()
                    .any(|p| !matches!(p, std::path::Component::Normal(_)))
            {
                return Err("relative original Python source path required".into());
            }
            source_pins.insert(path, require_digest(digest)?);
        }
        for name in [
            "__init__.py",
            "software_service.py",
            "software_backend.py",
            "torch_backend.py",
            "software_readouts.py",
            "model_heads.py",
            "model_protocol.py",
            "model_backend.py",
            "software_tasks.py",
            "software_action.py",
            "software_membership.py",
        ] {
            if !source_pins
                .contains_key(&PathBuf::from("experiments/verification_cell_verify1").join(name))
            {
                return Err(
                    "readiness source manifest omits an actual transitive implementation".into(),
                );
            }
        }
        let implementation =
            Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(&manifest)?)?);
        let tasks = membership::require_membership(
            originals.workload,
            originals.membership,
            pins.workload,
            &manifest,
        )?;
        let objective_class = Digest32::of_parts(&[
            b"hepta.agentd.pure-registered-software-execution-only.v1",
            pins.policy.as_array(),
            pins.workload.as_array(),
            pins.checkpoint.as_array(),
            implementation.as_array(),
        ]);
        let source_digest = Digest32::of_bytes(&source);
        Ok(Self {
            pins,
            objective_class,
            encoder,
            implementation,
            source_pins,
            tasks,
            measured_ece_ppm,
            source,
            source_digest,
            selected_scope,
        })
    }

    pub fn objective_class_digest(&self) -> Digest32 {
        self.objective_class
    }
    pub fn source_digest(&self) -> Digest32 {
        self.source_digest
    }
    pub fn source_bytes(&self) -> &[u8] {
        &self.source
    }
    pub fn pins(&self) -> &BoundedExecutionReportPinsV1 {
        &self.pins
    }
    pub fn encoder(&self) -> &SemanticEncoderIdentityV1 {
        &self.encoder
    }
    pub fn implementation_digest(&self) -> Digest32 {
        self.implementation
    }
    pub fn source_pins(&self) -> &BTreeMap<PathBuf, Digest32> {
        &self.source_pins
    }
    pub fn measured_ece_ppm(&self) -> u32 {
        self.measured_ece_ppm
    }

    /// V1 measured the original 4:1 candidate mixture, not the selected member
    /// of a 1:1 pair or a selector changed by policy adoption. Passing that
    /// empirical gate does not establish selected-policy calibration.
    #[cfg(unix)]
    pub(crate) fn require_selected_policy_calibration(&self) -> SemanticPredictionResultV1<()> {
        self.selected_scope.as_ref().map(|_| ()).ok_or_else(||
            "candidate-mixture characterization is not selected-policy calibration; a separately frozen selector-bound qualification is required".into())
    }

    pub fn selected_policy_scope(&self) -> Option<&SelectedSoftwareSelectorV1> {
        self.selected_scope.as_ref()
    }

    /// Resolve this exact pair to its pre-registered action episode. Replacing a
    /// program, its specification, context, candidate slot or pair is refused.
    pub fn registered_episode(
        &self,
        request: &SoftwareInferenceRequestV1,
    ) -> SemanticPredictionResultV1<&str> {
        request.canonical_bytes()?;
        let matches: Vec<_> = self
            .tasks
            .iter()
            .filter(|(_, task)| task.candidates == request.candidates)
            .collect();
        if matches.len() != 1 {
            return Err("live task is outside the exact registered execution support".into());
        }
        Ok(matches[0].0)
    }
}
