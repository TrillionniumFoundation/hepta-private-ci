const CHECKPOINT_SCHEMA_VERSION: u32 = 1;

const MAX_CHECKPOINT_BYTES: u64 = super::MAX_JOURNAL_BYTES;

const COMPACTION_HEADROOM_BYTES: u64 = 2 * super::MAX_JOURNAL_LINE_BYTES as u64;

/// Exact plan digests persisted before any provider effect.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeExecutionBinding {
    pub authority_epoch: u64,
    pub bundle_digest: String,
    pub manifest_digest: String,
    pub quota_lease_digest: String,
    pub resource_lease_digest: String,
    pub output_policy_digest: String,
    pub execution_binding_digest: String,
    pub provider_id: String,
    pub model_id: String,
    pub model_revision: String,
    pub model_digest: String,
    pub tokenizer_digest: String,
    pub template_digest: String,
    pub runtime_digest: String,
    pub adapter_digest: String,
    pub worker_id: String,
    pub worker_generation: u64,
    pub maximum_input_tokens: u64,
    pub maximum_output_tokens: u64,
    pub maximum_cost_microunits: u64,
    pub valid_until_unix_ms: u64,
}

/// Audit metadata for a signed provider reconciliation.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeReconciliationAudit {
    pub receipt_digest: String,
    pub authenticated_key_id: String,
    pub terminal_sequence: u64,
    pub usage_microunits: Option<u64>,
    pub output_digest: Option<String>,
    pub encrypted_output_reference: Option<String>,
}

/// Audit metadata for a dual-control retirement.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRetirementAudit {
    pub retirement_digest: String,
    pub operator_ids: [String; 2],
    pub key_ids: [String; 2],
    pub reason_code: String,
    pub reason: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct NativeCheckpoint {
    schema_version: u32,
    generation: u64,
    maximum_in_flight: Option<usize>,
    records: BTreeMap<String, NativeRunRecord>,
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    started_revisions: BTreeMap<String, u64>,
    archive_segment_digest: String,
    archive_chain_digest: String,
    created_at_unix_ms: u64,
}

/// Deterministic maintenance boundary for crash/fault tests.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeMaintenanceStage {
    BeforeArchiveWrite,
    AfterArchiveSync,
    BeforeCheckpointWrite,
    AfterCheckpointSync,
    BeforeGenerationWrite,
    AfterGenerationSync,
    AfterGenerationRename,
    AfterParentSync,
}

/// Deterministic failpoint used by tests and target-host qualification.
pub trait NativeMaintenanceFailpoint {
    fn hit(&mut self, stage: NativeMaintenanceStage) -> Result<(), Error>;
}

impl<F> NativeMaintenanceFailpoint for F
where
    F: FnMut(NativeMaintenanceStage) -> Result<(), Error>,
{
    fn hit(&mut self, stage: NativeMaintenanceStage) -> Result<(), Error> {
        self(stage)
    }
}

struct NoMaintenanceFailpoint;

impl NativeMaintenanceFailpoint for NoMaintenanceFailpoint {
    fn hit(&mut self, _stage: NativeMaintenanceStage) -> Result<(), Error> {
        Ok(())
    }
}

/// Durable maintenance evidence emitted after a successful atomic generation.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeMaintenanceReceipt {
    pub generation: u64,
    pub archive_segment_digest: String,
    pub archive_chain_digest: String,
    pub checkpoint_digest: String,
    pub active_journal_bytes: u64,
    pub record_count: usize,
    pub expired_encrypted_references: Vec<String>,
}

/// Bounded operational metrics, suitable for a scrape adapter.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeControlMetrics {
    pub journal_bytes: u64,
    pub checkpoint_generation: u64,
    pub reserved: usize,
    pub dispatching: usize,
    pub running: usize,
    pub cancelling: usize,
    pub indeterminate: usize,
    pub released: usize,
    pub protected_outputs: usize,
    pub expired_output_references: usize,
}
