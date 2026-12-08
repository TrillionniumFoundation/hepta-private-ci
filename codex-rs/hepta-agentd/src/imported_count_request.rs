//! Complete child request assembled exclusively from an admitted live Dataset.
//! The request bytes are data, not ModelUpdate or child-execution permission.
use super::*;
use crate::source_memory_raw::RawObject;
use serde::Serialize;
use serde_json::Value;

#[derive(Clone, Copy, Serialize)]
#[serde(rename_all = "snake_case")]
pub(crate) enum ImportedCountModeV1 {
    Identity,
    Alpha,
}

pub(crate) struct ImportedCountRequestV1 {
    bytes: Vec<u8>,
    dataset: Digest32,
    parameter_scope: String,
}
impl ImportedCountRequestV1 {
    pub(crate) fn bytes(&self) -> &[u8] {
        &self.bytes
    }
    pub(crate) fn digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.bytes)
    }
    pub(crate) fn dataset_digest(&self) -> Digest32 {
        self.dataset
    }
    pub(crate) fn parameter_scope(&self) -> &str {
        &self.parameter_scope
    }

    // Only the two restored-count callbacks use this pure byte composition.
    // Their enclosing combined Dataset/Artifact/Memory scope checks current
    // before and after the callback. The effectful callback also requires its
    // separate fresh current/ModelUpdate check after composition and before
    // dispatch; serialization itself performs no I/O, await, spawn or effect.
    pub(super) fn with_prior_in_checked_scope(
        mut self,
        prior: &dataset::prior::ImportedCountPriorEntryV1<'_>,
    ) -> ImportResult<Self> {
        if prior.dataset_digest() != self.dataset {
            return Err("actual prior Dataset differs from current request".into());
        }
        let mut request: Value = serde_json::from_slice(&self.bytes)?;
        request["prior_checkpoint"] = serde_json::json!({"utf8":std::str::from_utf8(prior.payload())?,"sha256":Digest32::of_bytes(prior.payload()).to_string()});
        self.bytes = serde_json::to_vec(&request)?;
        if self.bytes.len() > 4 * 1024 * 1024 {
            return Err("actual restored request exceeds native process byte bound".into());
        }
        Ok(self)
    }
}

/// This scope binds the exact new counter implementation/runtime and mode.
/// It never grants access to or unbinds the older 53d model's unknown sources.
pub(crate) fn imported_count_parameter_scope_v1(
    identity: &Value,
    mode: ImportedCountModeV1,
) -> ImportResult<String> {
    let raw = serde_json::to_vec(identity)?;
    let object = RawObject::parse(&raw)?;
    object.fields("sources runtime")?;
    object.object("sources")?;
    object.object("runtime")?;
    Ok(format!(
        "imported-count:{}",
        Digest32::of_bytes(&serde_json::to_vec(&serde_json::json!([
            "hepta.event-memory-live-import.counter-scope.v1",
            identity,
            mode
        ]))?)
    ))
}

impl ImportedObservationDatasetEntryV1<'_> {
    /// Initial zero-count state only. Prior checkpoints require a separate
    /// owner-pinned Artifact entry; arbitrary caller checkpoint bytes are not
    /// accepted here. Every selected source is read in the current live scope.
    pub(crate) fn initial_count_request(
        &self,
        transaction_id: StableId,
        identity: &Value,
        mode: ImportedCountModeV1,
        ordered_source_ids: &[String],
    ) -> ImportResult<ImportedCountRequestV1> {
        self.check_current()?;
        let request = self.assemble_initial_count_request(
            transaction_id,
            identity,
            mode,
            ordered_source_ids,
        )?;
        self.check_current()?;
        Ok(request)
    }

    // Pure, bounded serialization inside an already live entry. This grants no
    // read permission, ModelUpdate or dispatch, and is not exported from the
    // imported observation module. Current guards remain around each caller.
    pub(super) fn assemble_initial_count_request(
        &self,
        transaction_id: StableId,
        identity: &Value,
        mode: ImportedCountModeV1,
        ordered_source_ids: &[String],
    ) -> ImportResult<ImportedCountRequestV1> {
        if ordered_source_ids.len() != self.sources.len() {
            return Err("complete initial imported source set required".into());
        }
        let mut selected = std::collections::BTreeSet::new();
        let mut observed = std::collections::BTreeSet::new();
        let mut operations = Vec::new();
        let mut legacy = None;
        for id in ordered_source_ids {
            if !selected.insert(id) {
                return Err("duplicate planned Memory source".into());
            }
            let (index, source) = self
                .sources
                .iter()
                .enumerate()
                .find(|(_, s)| &s.id == id)
                .ok_or("planned source absent from actual live Dataset")?;
            if source.original.kind() == "observe" {
                observed.insert(source.original.operation);
                let body = RawObject::parse(source.original.body.as_bytes())?;
                let plan = body.text("original_plan")?;
                let pointer = RawObject::parse(plan.as_bytes())?
                    .object("protocol")?
                    .digest("legacy_checkpoint_sha256")?;
                if legacy.is_some_and(|previous| previous != pointer) {
                    return Err("imported source legacy pointers differ".into());
                }
                legacy = Some(pointer);
            } else if !observed.contains(&source.original.operation) {
                return Err("external state retraction precedes its original observation".into());
            }
            operations
                .push(serde_json::json!({"kind":source.original.kind(),"source_index":index}));
        }
        let parameter_scope = imported_count_parameter_scope_v1(identity, mode)?;
        if parameter_scope != self.parameter_scope {
            return Err(
                "actual Replay scope does not authorize this counter implementation and mode"
                    .into(),
            );
        }
        let bytes = serde_json::to_vec(
            &serde_json::json!({"schema":"hepta.event-memory-live-import-request.v1","transaction_id":transaction_id.as_str(),"mode":mode,
            "legacy_checkpoint_sha256":legacy.ok_or("initial Dataset has no original observation")?.to_string(),"expected_source_identity":identity,
            "prior_checkpoint":null,"sources":self.sources.iter().map(|s|serde_json::json!({"source_id":s.id,"body_utf8":s.body,
                "body_sha256":Digest32::of_bytes(s.body.as_bytes()).to_string()})).collect::<Vec<_>>(),"operations":operations}),
        )?;
        if bytes.len() > 16 * 1024 * 1024 {
            return Err("actual request exceeds child byte bound".into());
        }
        Ok(ImportedCountRequestV1 {
            bytes,
            dataset: self.dataset_digest(),
            parameter_scope,
        })
    }
}
