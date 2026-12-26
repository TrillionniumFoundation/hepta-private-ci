//! Host composition for real SmolLM parameters in the ordinary cognitive read.
//! Uses the existing inference worker, durable control journal and kernel
//! FinalUse issuer. This module issues no authority and selects no artifact.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_agentd::NeuralCognitiveInferencePortV1;
use codex_hepta_agentd::NeuralCognitiveObservationV1;
use codex_hepta_agentd::NeuralCognitivePinV1;
use codex_hepta_agentd::NeuralCognitiveRequestV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_infer_core::durable_control::Assignment;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::InferenceRequest;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_infer_core::durable_control::Reservation;
use codex_hepta_infer_core::durable_control::TerminalObservation;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tokio_util::sync::CancellationToken;

use crate::model_worker::ExecutionStatus;
use crate::model_worker::InferenceWorker;
use crate::model_worker::ModelManifest;
use crate::model_worker::ResourceGrant;
use crate::model_worker::WorkerRequest;
use crate::native_app_server::TurnStartAuthorizer;

#[path = "smollm_neural_driver.rs"]
mod driver;
use driver::Exchange;
use driver::Mailbox;

#[path = "smollm_neural_query.rs"]
mod query;
#[path = "smollm_neural_settled_read.rs"]
mod settled;
pub(crate) use driver::ControlledCellInputsV2;
pub(crate) use driver::RuntimeProfile;
pub(crate) use driver::RuntimeSnapshot;
pub use driver::SmolLmCellStartOwnerV1;
use driver::SmolLmDriver;
pub use driver::SmolLmFirstExchangeFailureV1;
pub use driver::SmolLmFixedInitialBackboneProofV1;
pub use driver::SmolLmMeasuredForwardV1;
pub use driver::SmolLmMeasuredLoadV1;
pub use driver::SmolLmNeuralReadConfigV1;
pub use driver::VerifiedCellMaterialV1;
pub use driver::verify_controlled_cell_material_v1;
pub(crate) use driver::verify_controlled_cell_material_v2;

#[path = "smollm_runtime_identity.rs"]
pub(crate) mod runtime_identity;
use runtime_identity::SmolLmRuntimeIdentityV1;

#[path = "smollm_neural_startup.rs"]
mod startup;
pub(crate) use startup::SmolLmStartupExecutionV1;

#[path = "smollm_neural_control.rs"]
mod control;
use control::Admitted;
use control::ControlContext;

#[path = "smollm_neural_execute.rs"]
mod execute;

/// One qualified parameter consumer's warm model in the original inference
/// owner. Start it before enabling the Agentd read route; cold loading is not
/// hidden inside the normal two-second cognitive request deadline.
pub struct SmolLmNeuralReadPortV1 {
    pin: Option<NeuralCognitivePinV1>,
    model_id: String,
    physical: SmolLmRuntimeIdentityV1,
    scope: Digest32,
    context: ControlContext,
    worker: Mutex<InferenceWorker<SmolLmDriver>>,
    mailbox: Mailbox,
    admission_closed: AtomicBool,
}

impl SmolLmNeuralReadPortV1 {
    /// The embedding owner supplies its existing journal, resource grant and
    /// original FinalUse authorizer. No key or authority is constructed here.
    /// Call on the host's blocking executor, as the ordinary ranker already does.
    #[allow(clippy::too_many_arguments)]
    pub fn start(
        config: SmolLmNeuralReadConfigV1,
        pin: NeuralCognitivePinV1,
        parameter_bytes: Vec<u8>,
        owner_id: AgentId,
        body_generation: u64,
        worker_id: String,
        grant: ResourceGrant,
        control: Arc<Mutex<DurableInferenceControl>>,
        authorizer: Arc<dyn TurnStartAuthorizer>,
        runtime: tokio::runtime::Handle,
    ) -> Result<Self, String> {
        Self::start_cancellable(
            config,
            pin,
            parameter_bytes,
            owner_id,
            body_generation,
            worker_id,
            grant,
            control,
            authorizer,
            runtime,
            CancellationToken::new(),
        )
    }

    /// Startup cancellation never claims terminal inference completion. The
    /// original driver session retains its observed child until cleanup.
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn start_cancellable(
        config: SmolLmNeuralReadConfigV1,
        pin: NeuralCognitivePinV1,
        parameter_bytes: Vec<u8>,
        owner_id: AgentId,
        body_generation: u64,
        worker_id: String,
        grant: ResourceGrant,
        control: Arc<Mutex<DurableInferenceControl>>,
        authorizer: Arc<dyn TurnStartAuthorizer>,
        runtime: tokio::runtime::Handle,
        cancellation: CancellationToken,
    ) -> Result<Self, String> {
        Self::start_with_execution(
            config,
            pin,
            parameter_bytes,
            owner_id,
            body_generation,
            worker_id,
            grant,
            control,
            authorizer,
            runtime,
            SmolLmStartupExecutionV1::new(cancellation),
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn start_with_execution(
        config: SmolLmNeuralReadConfigV1,
        pin: NeuralCognitivePinV1,
        parameter_bytes: Vec<u8>,
        owner_id: AgentId,
        body_generation: u64,
        worker_id: String,
        grant: ResourceGrant,
        control: Arc<Mutex<DurableInferenceControl>>,
        authorizer: Arc<dyn TurnStartAuthorizer>,
        runtime: tokio::runtime::Handle,
        startup: SmolLmStartupExecutionV1,
    ) -> Result<Self, String> {
        let identity = SmolLmRuntimeIdentityV1::from(&pin);
        let scope = pin.compatibility_digest();
        Self::start_physical(
            config,
            Some(pin),
            identity,
            scope,
            parameter_bytes,
            owner_id,
            body_generation,
            worker_id,
            grant,
            control,
            authorizer,
            runtime,
            startup,
            RuntimeSnapshot::OriginalV1,
        )
    }

    pub(crate) fn start_runtime_bound_with_execution(
        config: SmolLmNeuralReadConfigV1,
        pin: NeuralCognitivePinV1,
        parameter_bytes: Vec<u8>,
        owner: SmolLmCellStartOwnerV1,
        runtime_snapshot: RuntimeSnapshot,
        startup: SmolLmStartupExecutionV1,
    ) -> Result<Self, String> {
        let identity = SmolLmRuntimeIdentityV1::from(&pin);
        let scope = pin.compatibility_digest();
        Self::start_physical(
            config,
            Some(pin),
            identity,
            scope,
            parameter_bytes,
            owner.owner_id,
            owner.body_generation,
            owner.worker_id,
            owner.grant,
            owner.control,
            owner.authorizer,
            owner.runtime,
            startup,
            runtime_snapshot,
        )
    }

    // Initial loading has no evaluated pin, even at this internal boundary.
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn start_initial_cancellable(
        config: SmolLmNeuralReadConfigV1,
        identity: SmolLmRuntimeIdentityV1,
        scope: Digest32,
        parameter_bytes: Vec<u8>,
        owner_id: AgentId,
        body_generation: u64,
        worker_id: String,
        grant: ResourceGrant,
        control: Arc<Mutex<DurableInferenceControl>>,
        authorizer: Arc<dyn TurnStartAuthorizer>,
        runtime: tokio::runtime::Handle,
        cancellation: CancellationToken,
    ) -> Result<Self, String> {
        Self::start_physical(
            config,
            /*pin*/ None,
            identity,
            scope,
            parameter_bytes,
            owner_id,
            body_generation,
            worker_id,
            grant,
            control,
            authorizer,
            runtime,
            SmolLmStartupExecutionV1::new(cancellation),
            RuntimeSnapshot::OriginalV1,
        )
    }

    // Shared private lifecycle; only the old constructor can supply a full pin.
    #[allow(clippy::too_many_arguments)]
    fn start_physical(
        config: SmolLmNeuralReadConfigV1,
        pin: Option<NeuralCognitivePinV1>,
        identity: SmolLmRuntimeIdentityV1,
        scope: Digest32,
        parameter_bytes: Vec<u8>,
        owner_id: AgentId,
        body_generation: u64,
        worker_id: String,
        grant: ResourceGrant,
        control: Arc<Mutex<DurableInferenceControl>>,
        authorizer: Arc<dyn TurnStartAuthorizer>,
        runtime: tokio::runtime::Handle,
        startup: SmolLmStartupExecutionV1,
        runtime_snapshot: RuntimeSnapshot,
    ) -> Result<Self, String> {
        let SmolLmStartupExecutionV1 {
            execution: load_execution,
            cancellation,
        } = startup;
        load_execution.check()?;
        let now = now_ms()?;
        if body_generation == 0
            || grant.maximum_models != 1
            || grant.maximum_active_requests != 1
            || grant.maximum_memory_bytes != 8 * 1024 * 1024 * 1024
            || grant.expires_at_ms < now.saturating_add(720_000)
            || RuntimeProfile::new(&config, &runtime_snapshot).execution_profile_digest()?
                != identity.execution_profile_digest
            || Digest32::of_bytes(&parameter_bytes) != identity.payload_digest
        {
            return Err(
                "neural worker requires its exact bounded resource and parameter profile"
                    .to_owned(),
            );
        }
        let model_id = format!("smollm-read-{}", identity.payload_digest);
        let model_domain: &[u8] = if pin.is_some() {
            b"hepta.smollm-read-model.v1\0"
        } else {
            b"hepta.smollm.selected-initial-runtime-model.v1\0"
        };
        let load_domain: &[u8] = if pin.is_some() {
            b"hepta.smollm-load.v1\0"
        } else {
            b"hepta.smollm.selected-initial-runtime-load.v1\0"
        };
        let model_digest = Digest32::of_parts(&[
            model_domain,
            identity.payload_digest.as_array(),
            identity.family_digest.as_array(),
            identity.execution_profile_digest.as_array(),
        ])
        .to_string();
        let manifest = ModelManifest {
            model_id: model_id.clone(),
            model_digest: model_digest.clone(),
            weights_digest: identity.payload_digest.to_string(),
            tokenizer_digest: config.tokenizer_digest.to_string(),
            preprocessor_digest: identity.execution_profile_digest.to_string(),
            quantization_digest: Digest32::of_bytes(b"float32-unquantized").to_string(),
            runtime_digest: identity.execution_profile_digest.to_string(),
            device_digest: Digest32::of_bytes(b"cpu-eager-float32-threads-4").to_string(),
            maximum_tokens: 1,
        };
        let context = ControlContext {
            control,
            authorizer,
            runtime,
            owner_id,
            body_generation,
            worker_id: worker_id.clone(),
            grant: grant.clone(),
            model_digest,
        };
        let mailbox = Arc::new(Mutex::new(Default::default()));
        let mut driver = SmolLmDriver::new(
            config,
            identity.clone(),
            parameter_bytes,
            mailbox.clone(),
            context.runtime.clone(),
            cancellation,
            load_execution.deadline(),
        );
        driver.runtime_snapshot = runtime_snapshot;
        let mut worker = InferenceWorker::new(now, worker_id, grant.generation, grant, driver)
            .map_err(|error| error.to_string())?;
        let remaining_ms = u64::try_from(load_execution.remaining()?.as_millis())
            .map_err(|error| error.to_string())?;
        if remaining_ms == 0 {
            return Err(
                "neural startup has no complete admission millisecond remaining".to_owned(),
            );
        }
        let admitted = context.admit(
            Digest32::of_parts(&[
                load_domain,
                context.owner_id.as_str().as_bytes(),
                &context.body_generation.to_be_bytes(),
                identity.payload_digest.as_array(),
                identity.execution_profile_digest.as_array(),
            ]),
            remaining_ms,
        )?;
        let entered = match context.enter(&admitted, scope, &load_execution) {
            Ok(token) => token,
            Err(error) => {
                context.settle(&admitted, None, true, 0)?;
                return Err(error);
            }
        };
        let loaded = worker.load_model(now_ms()?, manifest);
        drop(entered);
        let loaded = match loaded {
            Ok(value) => value,
            Err(error) => {
                context.settle(&admitted, None, false, 0)?;
                return Err(error.to_string());
            }
        };
        if let Err(error) = load_execution.check() {
            context.settle(&admitted, None, false, 0)?;
            return Err(error);
        }
        let observed = Digest32::of_parts(&[
            b"hepta.smollm-loaded.v1\0",
            loaded.handle_id.as_bytes(),
            &loaded.observed_memory_bytes.to_be_bytes(),
        ]);
        context.settle_load(&admitted, observed, &load_execution)?;
        mailbox
            .lock()
            .map_err(|_| "neural exchange poisoned")?
            .measurements
            .settle_load_output(&admitted, observed)?;
        Ok(Self {
            pin,
            model_id,
            physical: identity,
            scope,
            context,
            worker: Mutex::new(worker),
            mailbox,
            admission_closed: AtomicBool::new(false),
        })
    }

    /// Observe one original settled load and the last settled forward only.
    /// These borrowed historical receipts grant no current execution authority.
    /// The bounded read-only closure must not reenter this port or dispatch effects.
    pub fn with_measurements<T>(
        &self,
        consume: impl FnOnce(&SmolLmMeasuredLoadV1, Option<&SmolLmMeasuredForwardV1>) -> T,
    ) -> Result<T, String> {
        // Match execute/shutdown lock order; an observer never queues a read
        // behind an arbitrary callback after that read has been admitted.
        let _worker = self
            .worker
            .try_lock()
            .map_err(|_| "original neural worker is active or poisoned")?;
        if self.admission_closed.load(Ordering::SeqCst) {
            return Err("neural session has unresolved physical execution".to_owned());
        }
        self.mailbox
            .lock()
            .map_err(|_| "neural exchange poisoned")?
            .measurements
            .observe(consume)
    }

    /// Read the sticky original failure only, including after admission closes.
    /// This passive snapshot cannot restore Ready, model or effect authority.
    pub fn first_exchange_failure(&self) -> Result<Option<SmolLmFirstExchangeFailureV1>, String> {
        let _worker = self
            .worker
            .try_lock()
            .map_err(|_| "original neural worker is active or poisoned")?;
        Ok(self
            .mailbox
            .try_lock()
            .map_err(|_| "original neural mailbox is active or poisoned")?
            .first_failure)
    }

    /// Explicit original-owner unload. Success requires the Python supervisor's
    /// exact terminal wait4/RSS receipt. A poisoned worker or invalid grant can
    /// reject before driver unload; dropping the port retains the original
    /// custodian but does not report terminal completion. Call from the same
    /// blocking host executor used by start.
    pub fn shutdown(&self) -> Result<(), String> {
        let mut worker = self
            .worker
            .try_lock()
            .map_err(|_| "original neural worker is active or poisoned")?;
        self.mailbox
            .lock()
            .map_err(|_| "neural exchange poisoned")?
            .measurements
            .suspend();
        let observed = worker
            .unload_model(now_ms()?, &self.model_id)
            .map_err(|error| error.to_string())?;
        if !observed.terminal_observed {
            return Err("neural unload terminal observation missing".to_owned());
        }
        Ok(())
    }
}

fn now_ms() -> Result<u64, String> {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|error| error.to_string())?
            .as_millis(),
    )
    .map_err(|error| error.to_string())
}

#[cfg(test)]
#[path = "smollm_neural_test_process.rs"]
pub(crate) mod test_process;

#[cfg(test)]
#[path = "smollm_neural_read_tests.rs"]
mod tests;
