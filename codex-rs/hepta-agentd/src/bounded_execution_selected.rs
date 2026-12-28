//! Explicit selected-policy evidence; V1 candidate characterization stays V1.
//! Frozen full tensors, both independent populations and host replay are read
//! before the signed finite readiness owner can bind a new invocation.

use super::*;

#[path = "bounded_selected_measurements.rs"]
mod measurements;

pub struct SelectedSoftwareOriginalReportsV1<'a> {
    /// `policy` is the frozen selected-policy protocol; `qualification` is the
    /// actual HOST_SELECTED_QUALIFICATION, `checkpoint` the selected export.
    pub execution: BoundedExecutionOriginalReportsV1<'a>,
    pub origin_checkpoint: &'a [u8],
    pub original_qualification: &'a [u8],
    pub host_observations: &'a [u8],
}

#[derive(Clone, Debug)]
pub struct SelectedSoftwareSelectorV1 {
    selector_digest: Digest32,
    origin_checkpoint: Digest32,
    selected_checkpoint: Digest32,
    protocol_digest: Digest32,
    host_qualification: Digest32,
}

impl SelectedSoftwareSelectorV1 {
    pub fn selector_digest(&self) -> Digest32 {
        self.selector_digest
    }
    pub fn origin_checkpoint_digest(&self) -> Digest32 {
        self.origin_checkpoint
    }
    pub fn checkpoint_digest(&self) -> Digest32 {
        self.selected_checkpoint
    }
    /// A different policy or adopted head cannot keep this fixed raw policy ID.
    pub fn policy_digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.raw-pair-selected-software-policy-only.v1",
            self.selector_digest.as_array(),
            self.protocol_digest.as_array(),
            self.selected_checkpoint.as_array(),
            self.host_qualification.as_array(),
        ])
    }
}

impl BoundedExecutionQualificationV1 {
    pub fn from_selected_reports(
        pins: BoundedExecutionReportPinsV1,
        originals: SelectedSoftwareOriginalReportsV1<'_>,
    ) -> SemanticPredictionResultV1<Self> {
        let execution = originals.execution;
        let mut source = b"hepta.agentd.selected-software-host-original-reports.v1".to_vec();
        for (pin, bytes) in [
            (pins.policy, execution.policy),
            (pins.qualification, execution.qualification),
            (pins.workload, execution.workload),
            (pins.membership, execution.membership),
            (pins.checkpoint, execution.checkpoint),
            (pins.source_manifest, execution.source_manifest),
        ] {
            if bytes.is_empty()
                || bytes.len() > 1024 * 1024
                || pin.is_zero()
                || Digest32::of_bytes(bytes) != pin
            {
                return Err("selected execution pinned original report changed".into());
            }
            source.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
            source.extend_from_slice(bytes);
        }
        for (bytes, maximum) in [
            (originals.origin_checkpoint, 1024 * 1024),
            (originals.original_qualification, 1024 * 1024),
            (originals.host_observations, 16 * 1024 * 1024),
        ] {
            if bytes.is_empty() || bytes.len() > maximum {
                return Err("bounded actual selected evidence required".into());
            }
            source.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
            source.extend_from_slice(bytes);
        }
        if source.len() > 24 * 1024 * 1024 {
            return Err("selected execution complete source budget exceeded".into());
        }
        let protocol: serde_json::Value = serde_json::from_slice(execution.policy)?;
        let report: serde_json::Value = serde_json::from_slice(execution.qualification)?;
        let original: serde_json::Value = serde_json::from_slice(originals.original_qualification)?;
        let checkpoint: serde_json::Value = serde_json::from_slice(execution.checkpoint)?;
        let origin: serde_json::Value = serde_json::from_slice(originals.origin_checkpoint)?;
        if original["measurement_status"] != "MEASUREMENTS_PASS"
            || report["measurement_status"] != "MEASUREMENTS_PASS"
        {
            return Err("frozen selected-policy empirical qualification is HOLD; host replay cannot rescue a failed original".into());
        }
        let selector = &protocol["selector"];
        let replay = &report["host_replay"];
        if protocol["schema"] != "hepta.selected-software-calibration-protocol.v1"
            || report["schema"] != "hepta.selected-software-finite-qualification.v1"
            || original["schema"] != report["schema"]
            || report["selector"] != *selector
            || original["selector"] != *selector
            || selector["schema"] != "hepta.fixed-software-pair-selector.v1"
            || !selector["adopted_meta_policy_head_sha256"].is_null()
            || selector["score"]
                != "arithmetic mean of two frozen goal_error logistic heads, before calibration"
            || selector["tie_break"] != "lexicographic SHA256 of canonical public observation"
            || protocol["selector_sha256"] != report["selector_sha256"]
            || original["selector_sha256"] != report["selector_sha256"]
            || protocol["checkpoint_sha256"] != selector["checkpoint_sha256"]
            || original["origin_checkpoint_sha256"] != selector["checkpoint_sha256"]
            || report["origin_checkpoint_sha256"] != selector["checkpoint_sha256"]
            || replay["origin_checkpoint_sha256"] != selector["checkpoint_sha256"]
            || checkpoint["schema"] != "hepta.software-pred-checkpoint.v1"
            || origin["schema"] != checkpoint["schema"]
            || checkpoint["target"] != "goal_error"
            || origin["target"] != "goal_error"
            || checkpoint["heads"] != origin["heads"]
            || checkpoint["base_sha256"] != origin["base_sha256"]
            || checkpoint["encoder_identity"] != origin["encoder_identity"]
            || checkpoint["encoder_identity"] != selector["encoder_identity"]
            || checkpoint["encoder_identity"] != report["encoder_identity"]
            || checkpoint["source_plan_sha256"] != origin["source_plan_sha256"]
            || checkpoint["source_plan_sha256"] != selector["source_plan_sha256"]
            || checkpoint["source_plan_sha256"] != report["source_plan_sha256"]
            || checkpoint["calibration"] != protocol["calibration"]["selected_pair"]
            || checkpoint["calibration"]["sha256"] != report["exported_calibration_mapping_sha256"]
            || checkpoint["calibration"]["sha256"]
                != original["exported_calibration_mapping_sha256"]
        {
            return Err(
                "frozen raw selector, selected mapping or original parameter identity changed"
                    .into(),
            );
        }
        for value in [
            &report["protocol_sha256"],
            &original["protocol_sha256"],
            &replay["protocol_sha256"],
        ] {
            if require_digest(value.as_str().ok_or("frozen selected protocol absent")?)?
                != pins.policy
            {
                return Err(
                    "actual selected protocol differs from the pre-confirmation seal".into(),
                );
            }
        }
        for value in [
            &report["exported_checkpoint_sha256"],
            &original["exported_checkpoint_sha256"],
        ] {
            if require_digest(value.as_str().ok_or("actual selected checkpoint absent")?)?
                != pins.checkpoint
            {
                return Err("selected numerical checkpoint bytes changed".into());
            }
        }
        let origin_digest = require_digest(
            selector["checkpoint_sha256"]
                .as_str()
                .ok_or("origin checkpoint missing")?,
        )?;
        if origin_digest != Digest32::of_bytes(originals.origin_checkpoint)
            || require_digest(
                replay["original_qualification_sha256"]
                    .as_str()
                    .ok_or("original qualification missing")?,
            )? != Digest32::of_bytes(originals.original_qualification)
            || replay["original_observations_sha256"] != original["observations_sha256"]
        {
            return Err("host replay did not bind the actual original cloud source".into());
        }
        let ids = selector["raw_readout_parameter_sha256"]
            .as_array()
            .ok_or("original raw readouts absent")?;
        let heads = checkpoint["heads"]
            .as_array()
            .ok_or("actual two readouts absent")?;
        if ids.len() != 2
            || heads.len() != 2
            || heads
                .iter()
                .zip(ids)
                .any(|(head, id)| head["parameters_sha256"] != *id)
        {
            return Err("original frozen raw head identities changed".into());
        }
        let manifest: BTreeMap<String, String> = serde_json::from_slice(execution.source_manifest)?;
        if report["source_sha256"] != original["source_sha256"] {
            return Err(
                "actual host execution sources changed from the original frozen evaluator".into(),
            );
        }
        for (path, expected) in &manifest {
            let filename = std::path::Path::new(path)
                .file_name()
                .and_then(|name| name.to_str())
                .ok_or("actual live source name missing")?;
            if report["source_sha256"][filename].as_str() != Some(expected.as_str()) {
                return Err(
                    "actual live implementation differs from the measured host source".into(),
                );
            }
        }
        for (name, expected) in protocol["source_sha256"]
            .as_object()
            .ok_or("frozen source manifest absent")?
        {
            if report["source_sha256"][name] != *expected {
                return Err("original pre-confirmation source changed during execution".into());
            }
        }
        require_digest(
            report["host_replay_source_sha256"]
                .as_str()
                .ok_or("actual host replay implementation missing")?,
        )?;
        let encoder: SemanticEncoderIdentityV1 =
            serde_json::from_value(checkpoint["encoder_identity"].clone())?;
        encoder.validate()?;
        let ece = measurements::require_measurements(
            &protocol,
            &report,
            &checkpoint,
            originals.host_observations,
        )?;
        let scope = SelectedSoftwareSelectorV1 {
            selector_digest: require_digest(
                protocol["selector_sha256"]
                    .as_str()
                    .ok_or("frozen selector digest absent")?,
            )?,
            origin_checkpoint: origin_digest,
            selected_checkpoint: pins.checkpoint,
            protocol_digest: pins.policy,
            host_qualification: pins.qualification,
        };
        Self::finish(pins, execution, encoder, ece, source, Some(scope))
    }
}
