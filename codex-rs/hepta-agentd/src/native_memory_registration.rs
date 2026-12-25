//! Explicit enrollment of a live Agentd runtime and its recovered source owner.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;

use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::MemoryCellKeyV1;
use codex_hepta_memory::MemoryCellQueryV1;
use codex_hepta_memory::MemoryCellSourceClaimV1;
use codex_hepta_ndu::NduAuthenticatedOwnerV1;
use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use crate::native_memory_factory_lifecycle::NativeMemoryFactoryLifecycle;
use tokio_util::sync::DropGuard;

use crate::AgentdNativeMemoryCell;
use crate::AgentdNativeMemoryContextHostV1;
use crate::AgentdNativeMemoryCurrentContextV1;
use crate::AgentdNativeMemoryPreparedReadV1;
use crate::AgentdNativeMemoryShadowOwner;
use crate::AgentdProductionWriterHost;
use crate::NativeMemoryError;
use crate::NativeMemoryModelConfigV1;
use crate::NativeMemoryShadowFilesV1;
use crate::NativeMemoryShadowProfileV1;
use crate::NativeMemoryTickClockV1;
use crate::native_memory_shadow_namespace::reject;
use crate::native_memory_tick_owner::NativeMemoryShadowFormat;
use crate::state::AgentdState;

/// External owners to install once in one Agentd runtime. Construction grants
/// no reads: the runtime must attach its actual Objective and recovered writer.
pub struct AgentdNativeMemoryRegistrationV1 {
    ndu: Arc<Mutex<NduAuthenticatedOwnerV1>>,
    clock: Arc<dyn NativeMemoryTickClockV1>,
    host: OnceLock<Arc<AgentdNativeMemoryHostV1>>,
    process_profile: crate::native_memory_process::NativeMemoryProcessProfile,
}

/// Installed factory bound to one live runtime. A later ObjectiveStart can be
/// selected explicitly; enrollment never invents or admits a run.
pub struct AgentdNativeMemoryHostV1 {
    context: Arc<AgentdNativeMemoryContextHostV1>,
    writer: Arc<AgentdProductionWriterHost>,
    pub(crate) lifecycle: Arc<NativeMemoryFactoryLifecycle>,
    process_profile: crate::native_memory_process::NativeMemoryProcessProfile,
}

/// One source and pinned decoder supplied by the embedding host. The factory
/// checks its typed key, durable source authority and retained model ancestry.
pub struct NativeMemorySourceConfigV1 {
    pub access: CognitiveAccess,
    pub key: MemoryCellKeyV1,
    pub claim: MemoryCellSourceClaimV1,
    pub model: NativeMemoryModelConfigV1,
}

impl AgentdNativeMemoryRegistrationV1 {
    pub fn new(
        ndu: Arc<Mutex<NduAuthenticatedOwnerV1>>,
        clock: Arc<dyn NativeMemoryTickClockV1>,
    ) -> Self {
        Self {
            ndu,
            clock,
            host: OnceLock::new(),
            process_profile: crate::native_memory_process::NativeMemoryProcessProfile::Current,
        }
    }

    /// Explicit original process policy: a private receipt directory, an allowlisted
    /// worker environment, and owned Unix group cleanup. This grants no admission,
    /// read, model result or delivery authority. Unsupported platforms refuse before
    /// process I/O; the ordinary constructor retains the current platform behavior.
    pub fn new_source16d_process_v1(
        ndu: Arc<Mutex<NduAuthenticatedOwnerV1>>,
        clock: Arc<dyn NativeMemoryTickClockV1>,
    ) -> Self {
        let mut registration = Self::new(ndu, clock);
        registration.process_profile =
            crate::native_memory_process::NativeMemoryProcessProfile::Source16d;
        registration
    }

    pub fn host(&self) -> Result<Arc<AgentdNativeMemoryHostV1>, NativeMemoryError> {
        let host = self
            .host
            .get()
            .ok_or_else(|| reject("native memory runtime is not installed"))?;
        if host.context.cancellation.is_cancelled() {
            return Err(reject("native memory runtime is closed"));
        }
        Ok(Arc::clone(host))
    }

    // Internal lifecycle access remains available after cancellation so the
    // daemon can require a real owner acknowledgement after RuntimeTasks exits.
    pub(crate) fn lifecycle(&self) -> Result<Arc<NativeMemoryFactoryLifecycle>, NativeMemoryError> {
        self.host
            .get()
            .map(|host| Arc::clone(&host.lifecycle))
            .ok_or_else(|| reject("native memory runtime is not installed"))
    }

    /// The returned guard belongs to the daemon's run future, not to an external
    /// handle. Dropping or cancelling that runtime closes every factory child.
    pub(crate) fn attach(
        &self,
        state: &Arc<AgentdState>,
        writer: Arc<AgentdProductionWriterHost>,
        runtime_cancellation: &CancellationToken,
    ) -> Result<DropGuard, NativeMemoryError> {
        if self.host.get().is_some() {
            return Err(reject("native memory registration was already installed"));
        }
        let source = writer.writer();
        if writer.recovered_source_anchor().is_none()
            || source.owner_agent_id() != &state.identity().agent_id
            || writer.spawn_generation() != state.identity().spawn_generation
        {
            return Err(reject(
                "native memory requires this runtime's recovered source owner",
            ));
        }
        let cancellation = runtime_cancellation.child_token();
        let lifetime = cancellation.clone().drop_guard();
        let context = AgentdNativeMemoryContextHostV1::attach_with_cancellation(
            state,
            Arc::clone(&self.ndu),
            Arc::clone(&self.clock),
            cancellation,
        )?;
        let lifecycle = NativeMemoryFactoryLifecycle::new(context.cancellation.clone());
        self.host
            .set(Arc::new(AgentdNativeMemoryHostV1 {
                context,
                writer,
                lifecycle,
                process_profile: self.process_profile,
            }))
            .map_err(|_| reject("native memory registration was already installed"))?;
        Ok(lifetime)
    }
}

impl AgentdNativeMemoryHostV1 {
    pub fn prepare_read(
        &self,
        run_id: &str,
        query: MemoryCellQueryV1,
    ) -> Result<AgentdNativeMemoryPreparedReadV1, NativeMemoryError> {
        self.context.prepare_read(run_id, query)
    }

    /// Enroll a shadow owner only after the external issuer signed this exact
    /// runtime/query binding. The source and model still undergo live checks.
    pub async fn open_shadow(
        &self,
        prepared: AgentdNativeMemoryPreparedReadV1,
        signed_grant: &SignedFinalUseGrant,
        source: NativeMemorySourceConfigV1,
        files: NativeMemoryShadowFilesV1,
        profile: NativeMemoryShadowProfileV1,
    ) -> Result<
        Arc<AgentdNativeMemoryShadowOwner<AgentdNativeMemoryCurrentContextV1>>,
        NativeMemoryError,
    > {
        self.open_shadow_profile(
            prepared,
            signed_grant,
            source,
            files,
            profile,
            NativeMemoryShadowFormat::TypedInference,
        )
        .await
    }

    /// Explicitly enroll or recover the original native-shadow V1/V2 namespace.
    /// This keeps original native receipt identifiers. It does not convert a
    /// typed-inference journal or bypass the factory's live authorization checks.
    pub async fn open_legacy_shadow(
        &self,
        prepared: AgentdNativeMemoryPreparedReadV1,
        signed_grant: &SignedFinalUseGrant,
        source: NativeMemorySourceConfigV1,
        files: NativeMemoryShadowFilesV1,
        profile: NativeMemoryShadowProfileV1,
    ) -> Result<
        Arc<AgentdNativeMemoryShadowOwner<AgentdNativeMemoryCurrentContextV1>>,
        NativeMemoryError,
    > {
        self.open_shadow_profile(
            prepared,
            signed_grant,
            source,
            files,
            profile,
            NativeMemoryShadowFormat::LegacyNativeV1,
        )
        .await
    }

    async fn open_shadow_profile(
        &self,
        prepared: AgentdNativeMemoryPreparedReadV1,
        signed_grant: &SignedFinalUseGrant,
        source: NativeMemorySourceConfigV1,
        files: NativeMemoryShadowFilesV1,
        profile: NativeMemoryShadowProfileV1,
        format: NativeMemoryShadowFormat,
    ) -> Result<
        Arc<AgentdNativeMemoryShadowOwner<AgentdNativeMemoryCurrentContextV1>>,
        NativeMemoryError,
    > {
        if self.context.cancellation.is_cancelled()
            || !prepared.belongs_to(&self.context)
            || prepared.query().key != source.key
        {
            return Err(reject(
                "prepared read or source key differs from the live factory",
            ));
        }
        let mut permit = self.lifecycle.acquire_enrollment()?;
        let query = prepared.query().clone();
        let host_context = Arc::clone(&self.context);
        let writer = Arc::clone(&self.writer);
        let lifecycle = Arc::clone(&self.lifecycle);
        let signed_grant = signed_grant.clone();
        let process_profile = self.process_profile;
        let (sender, receiver) = oneshot::channel();
        permit.begin_admission();
        self.lifecycle.submit_enrollment(permit, async move {
            let result = async {
                let context = prepared.authorize(&signed_grant)?;
                let cancellation = host_context.cancellation.child_token();
                let pending = cancellation.clone().drop_guard();
                let cell = AgentdNativeMemoryCell::from_registered_source_with_process_profile(
                    writer.writer(),
                    source,
                    &query,
                    cancellation,
                    process_profile,
                )
                .await?;
                let owner = match format {
                    NativeMemoryShadowFormat::TypedInference => {
                        cell.open_shadow(files, profile, context, &query).await?
                    }
                    NativeMemoryShadowFormat::LegacyNativeV1 => {
                        cell.open_legacy_shadow(files, profile, context, &query)
                            .await?
                    }
                };
                if host_context.cancellation.is_cancelled() {
                    return Err(reject("native memory runtime closed during enrollment"));
                }
                lifecycle.register_owner(owner.clone())?;
                pending.disarm();
                Ok(owner)
            }
            .await;
            let unknown = matches!(
                &result,
                Err(NativeMemoryError::Indeterminate(_))
                    | Err(NativeMemoryError::Model(
                        codex_hepta_neuron::NeuronModelError::Indeterminate
                    ))
            );
            let _ = sender.send(result);
            if unknown {
                Err(crate::AgentdError::Protocol(
                    "native Memory enrollment did not reach a confirmed terminal outcome"
                        .to_string(),
                ))
            } else {
                Ok(())
            }
        })?;
        receiver.await.map_err(|error| {
            NativeMemoryError::Indeterminate(format!(
                "native Memory enrollment result was not delivered: {error}"
            ))
        })?
    }
}

#[cfg(test)]
#[path = "native_memory_registration_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "native_memory_registration_current_tests.rs"]
mod current_tests;

#[cfg(all(test, unix))]
#[path = "native_memory_registration_pretrained_tests.rs"]
mod pretrained_tests;

#[cfg(all(test, unix))]
#[path = "native_memory_registration_startup_tests.rs"]
mod startup_tests;

#[cfg(all(test, unix))]
#[path = "native_memory_legacy_registration_tests.rs"]
mod legacy_tests;
