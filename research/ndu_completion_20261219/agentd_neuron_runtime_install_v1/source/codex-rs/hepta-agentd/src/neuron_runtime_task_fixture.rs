//! Finite signed matrix fixture over the original durable owners.
//! Credentials and weights are test inputs, not deployed models or authority.
//! App Server readiness is advanced through its existing state hook; these are
//! owner-task behavior tests, not a daemon/CLI/encoder end-to-end claim.
use std::collections::BTreeSet;
use std::fs::{self, File, OpenOptions};
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_contracts::{
    AgentId, FinalUseAuthority, FinalUseGrant, FinalUseRevocations, SignedFinalUseGrant,
};
use codex_hepta_fleet::{AgentLifecycle, AgentManifest, FleetRegistry, ResourceBudget, WorkspaceBinding};
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1, NeuronModelRuntimeTupleV1, neuron_feature_request_digest_v1,
};
use codex_hepta_infer_core::durable_control::{
    Assignment, DurableInferenceControl, InferenceRequest, Reservation,
};
use codex_hepta_infer_worker_host::neuron_microbatch::{
    NeuronFeatureBackendV2, NeuronFeatureDispatchV2, NeuronFeatureObservedV2,
    NeuronFeaturePlanV2, NeuronFrozenFeatureV1, NeuronHostResourceSampleV1,
    NeuronMicrobatchErrorV1, NeuronMicrobatchWorkerV1, NeuronSnapshotIdentityV1,
    recover_neuron_feature_v2,
};
use codex_hepta_neuron::{
    AnchorWitnessStore, FileAnchorWitnessStore, JournalAnchor, JournalScope,
    NeuronCalibrationProfileV1, NeuronInferenceControlPort, NeuronMetricsGroupCommitWriterV1,
    NeuronModelError, NeuronResourceEnvelopeV1, NeuronRuntime, NeuronRuntimeConfigV1,
    NeuronRuntimeOutputV1, NeuronTickInputV1, SparseConfig, WitnessStoreError,
    canonical_feature_vector_digest_v1,
};
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::{Digest32, Generation, StableId};
use ed25519_dalek::{Signer, SigningKey};
use tokio_util::sync::CancellationToken;

use crate::{
    AgentdConfig, AgentdIdentity, AgentdNeuronOwner, AgentdNeuronRuntimeBootstrapV1,
    AgentdNeuronRuntimeHandleV1, AgentdState, RuntimeTasks,
};

pub(super) const Q: i64 = 1 << 24;
// Five actual output rows satisfy the original sparse runtime's width>=5.
const WEIGHTS: [i64; 10] = [Q, Q / 2, -Q / 4, Q, 0, 0, 0, 0, 0, 0];
pub(super) fn d(value: &str) -> Digest32 { Digest32::of_bytes(value.as_bytes()) }
fn id(value: &str) -> StableId { StableId::new(value).expect("fixture ID") }
fn generation() -> Generation { Generation::new(1).expect("fixture generation") }
fn file(path: &Path) -> File {
    use std::os::unix::fs::OpenOptionsExt;
    OpenOptions::new().read(true).write(true).create(true).truncate(false)
        .mode(0o600).open(path).expect("private fixture file")
}

pub(super) struct Host {
    pub root: tempfile::TempDir,
    pub config: Option<AgentdConfig>,
    pub identity: AgentdIdentity,
    pub registry: FleetRegistry,
    pub state: Arc<AgentdState>,
