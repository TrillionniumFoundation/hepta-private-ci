//! Typed external source material; neither native historical custody nor a grant.
use crate::ExternalFiniteObservationPinsV1;
use crate::ExternalFiniteObservationV1;
use crate::SemanticPredictionResultV1 as Result;
use crate::source_memory_raw::RawObject;
use codex_hepta_types::Digest32;

pub(crate) struct ImportedExternalSourceV1 {
    pub(super) body: String,
    pub(super) operation: Digest32,
    pub(super) protocol: Digest32,
    retraction: bool,
}

impl ImportedExternalSourceV1 {
    pub(crate) fn observation(original: &ExternalFiniteObservationV1) -> Result<Self> {
        let body = original.memory_body()?;
        let raw = RawObject::parse(body.as_bytes())?;
        let plan = raw.text("original_plan")?;
        let protocol = RawObject::parse(plan.as_bytes())?.digest("protocol_sha256")?;
        Ok(Self {
            body,
            operation: original.pins().attempt,
            protocol,
            retraction: false,
        })
    }

    /// This is an external count-state management record. It cannot revoke a
    /// native Replay grant, erase exposure, or certify parameter unlearning.
    pub(crate) fn retraction(original: &[u8], expected: Digest32) -> Result<Self> {
        if original.is_empty() || original.len() > 16384 || Digest32::of_bytes(original) != expected
        {
            return Err("exact bounded external retraction bytes required".into());
        }
        let row = RawObject::parse(original)?;
        row.fields("operation_id prior_snapshot_sha256 protocol_sha256 reason")?;
        let operation = row.digest("operation_id")?;
        if operation.is_zero()
            || row.digest("prior_snapshot_sha256")?.is_zero()
            || row.digest("protocol_sha256")?.is_zero()
            || row.text("reason")?.is_empty()
            || row.text("reason")?.len() > 4096
        {
            return Err("complete external state retraction required".into());
        }
        let body = serde_json::to_string(
            &serde_json::json!({"schema":"hepta.external-event-memory-retraction.import-source.v1",
            "origin":"content-bound-external-unanchored","original_withdrawal":std::str::from_utf8(original)?}),
        )?;
        Ok(Self {
            body,
            operation,
            protocol: row.digest("protocol_sha256")?,
            retraction: true,
        })
    }
    pub(crate) fn kind(&self) -> &'static str {
        if self.retraction {
            "retract"
        } else {
            "observe"
        }
    }

    pub(super) fn read_body(body: &str) -> Result<Self> {
        if body.len() > 65536 {
            return Err("external source body exceeds Memory limit".into());
        }
        let row = RawObject::parse(body.as_bytes())?;
        let source = match row.text("schema")?.as_str() {
            "hepta.external-event-memory-retraction.import-source.v1" => {
                let original = row.text("original_withdrawal")?;
                Self::retraction(original.as_bytes(), Digest32::of_bytes(original.as_bytes()))?
            }
            "hepta.external-finite-observation.import-source.v1" => {
                let p = row.text("original_plan")?;
                let a = row.text("original_attempt")?;
                let e = row.text("original_execution")?;
                let o = row.text("original_observation")?;
                let pins = ExternalFiniteObservationPinsV1 {
                    plan: Digest32::of_bytes(p.as_bytes()),
                    attempt: Digest32::of_bytes(a.as_bytes()),
                    execution: Digest32::of_bytes(e.as_bytes()),
                    observation: Digest32::of_bytes(o.as_bytes()),
                };
                Self::observation(&ExternalFiniteObservationV1::from_original_bytes(
                    p.as_bytes(),
                    a.as_bytes(),
                    e.as_bytes(),
                    o.as_bytes(),
                    pins,
                )?)?
            }
            _ => return Err("unsupported external import source profile".into()),
        };
        if source.body != body {
            return Err("source wrapper changed complete original semantics".into());
        }
        Ok(source)
    }
}
