//! Bind one prepared worker to its original runtime owner before any endpoint
//! escapes. Weak registration avoids a cycle; native work upgrades it once.

use std::sync::Arc;
use std::sync::OnceLock;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;

use codex_hepta_neuron::CellBackendManifestV2;
use codex_hepta_neuron::CellGenerationErrorV2;
use codex_hepta_neuron::CellGenerationProposalV2;
use codex_hepta_neuron::CellGenerationRequestV2;
use codex_hepta_neuron::CellGenerationWorkerV2;
use codex_hepta_neuron::V13GenerationProcessWorkerV1;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::NeuronGenerationRuntimeBootstrapV2;

struct RuntimeLifetime {
    owner: Weak<dyn Send + Sync>,
    // The control actor holds this slot through worker join and File teardown.
    // It contains the same original Arc<File>, without retaining the runtime.
    _process_writer: Arc<dyn Send + Sync>,
}

pub(crate) struct V13RuntimeCustody {
    binding: Arc<OnceLock<RuntimeLifetime>>,
}

struct BoundWorker {
    worker: Arc<V13GenerationProcessWorkerV1>,
    binding: Arc<OnceLock<RuntimeLifetime>>,
}

impl V13RuntimeCustody {
    pub(crate) fn new(
        worker: Arc<V13GenerationProcessWorkerV1>,
    ) -> (Arc<dyn CellGenerationWorkerV2>, Self) {
        let binding = Arc::new(OnceLock::new());
        let worker = Arc::new(BoundWorker {
            worker,
            binding: Arc::clone(&binding),
        });
        (worker, Self { binding })
    }

    pub(crate) fn retained_resource(&self) -> Arc<dyn Send + Sync> {
        let binding = Arc::clone(&self.binding);
        binding
    }

    pub(crate) fn bind(
        &self,
        bootstrap: &NeuronGenerationRuntimeBootstrapV2,
    ) -> Result<(), AgentdError> {
        let (owner, process_writer) = bootstrap.native_lifetime_resources();
        self.binding
            .set(RuntimeLifetime {
                owner,
                _process_writer: process_writer,
            })
            .map_err(|_| {
                AgentdError::GenerationFenced("V13 runtime owner was already bound".into())
            })
    }

    pub(crate) fn bind_config(self, mut config: AgentdConfig) -> Result<AgentdConfig, AgentdError> {
        let bootstrap = config
            .take_neuron_generation_bootstrap()
            .ok_or_else(|| AgentdError::GenerationFenced("V13 runtime owner is absent".into()))?;
        self.bind(&bootstrap)?;
        // Reinsert the exact owner through the existing identity/profile/File
        // binding checks; no file is opened and no admission is repeated.
        config.with_neuron_generation_bootstrap(bootstrap)
    }
}

impl CellGenerationWorkerV2 for BoundWorker {
    fn execute(
        &self,
        manifest: &CellBackendManifestV2,
        request: &CellGenerationRequestV2,
        cancellation: &AtomicBool,
    ) -> Result<CellGenerationProposalV2, CellGenerationErrorV2> {
        let owner = self
            .binding
            .get()
            .and_then(|binding| binding.owner.upgrade())
            .ok_or(CellGenerationErrorV2::Unavailable)?;
        self.worker
            .execute_with_owner_lifetime(manifest, request, cancellation, owner)
    }
}
