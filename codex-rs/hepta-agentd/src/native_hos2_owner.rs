//! Original production owner composed with the actual G2 process-bound device.
//!
//! This explicit native entry seam creates no issuer, lease, consumer journal,
//! Registry generation or replacement writer. The trusted Root launcher must
//! supply its original authenticated five-lane inputs and the descriptor this
//! same native image opened before credential drop. It grants no kernel role.

use codex_hepta_hos2_io::Hos2ProcessFile;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_memory::CognitiveCheckpointReceipt;
use codex_hepta_memory::Hos2CpuPolicyClock;
use codex_hepta_memory::Hos2DeliveryId;
use codex_hepta_memory::Hos2DeliveryObservation;
use codex_hepta_memory::Hos2Device;
use codex_hepta_memory::Hos2InstallBudgetV1;
use codex_hepta_memory::Hos2InstallOutcome;
use codex_hepta_memory::Hos2RetirementObservation;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_memory::ProductionHos2Target;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdHos2Device;
use crate::AgentdHos2Usage;
use crate::AgentdProductionWriterHost;
use crate::AgentdRootProductionAttachment;
use crate::AgentdRootProductionInputs;
use crate::CpuBudgetProposal;
use crate::CpuPolicyConsumer;
use crate::CpuPolicySubmission;

/// Select the exact sealed page supplied by the kernel for this actual image.
/// A successor requires the kernel's version-4 image/generation binding; an
/// initial version-3 page cannot be used to adopt or renew an image grant.
pub enum AgentdG2NativeImage<'a> {
    InitialV3(&'a [u8]),
    SuccessorV4(&'a [u8]),
}

/// Retains the same Root feed, protected checkpoint, original writer and native
/// target for their entire shared lifetime. Dropping this attachment closes
/// those original inputs; it never falls back to an ordinary writable store.
pub struct AgentdG2NativeOperationHost {
    root: AgentdRootProductionAttachment,
    host: Arc<AgentdProductionWriterHost>,
    native: Arc<AgentdHos2Device>,
    target: Arc<ProductionHos2Target>,
    device: FinalUseAuthority,
    notes: FinalUseAuthority,
    policy_admission: Option<Arc<CpuPolicyConsumer>>,
}

impl AgentdG2NativeOperationHost {
    /// Read only retained native history for an original immutable request.
    /// No grant is issued, no dispatch is entered, and no source event changes.
    pub async fn observe_retained_native_delivery(
        &self,
        request: &Hos2InstallBudgetV1,
    ) -> Result<Hos2DeliveryObservation, AgentdError> {
        self.host.writer().verify_current_authority().await?;
        let observed = self
            .native
            .observe(request)
            .map_err(AgentdError::Protocol)?;
        self.host.writer().verify_current_authority().await?;
        match observed {
            Hos2InstallOutcome::Observed(observation) => Ok(observation),
            Hos2InstallOutcome::Contradiction(_) => Err(AgentdError::Protocol(
                "retained native delivery contradicts the original request".into(),
            )),
        }
    }
    /// Read both already activated original consumers. These clones share the
    /// exact original owners; no new local journal or nonce ledger is opened.
    pub async fn consumer_frontiers(
        &self,
    ) -> Result<(FinalUseFrontier, FinalUseFrontier), AgentdError> {
        self.host.writer().verify_current_authority().await?;
        let device = self
            .device
            .frontier()
            .map_err(|error| AgentdError::Protocol(error.to_string()))?;
        let notes = self
            .notes
            .frontier()
            .map_err(|error| AgentdError::Protocol(error.to_string()))?;
        self.host.writer().verify_current_authority().await?;
        Ok((device, notes))
    }

    /// The retained authenticated Root feed/checkpoint and original consumers.
    pub fn root(&self) -> &AgentdRootProductionAttachment {
        &self.root
    }

    /// The actual host installed atomically in the original Agentd config.
    pub fn host(&self) -> Arc<AgentdProductionWriterHost> {
        Arc::clone(&self.host)
    }

    /// The original durable writer; no raw database or new lease is opened.
    pub fn writer(&self) -> Arc<ProductionDurableWriter> {
        self.host.writer()
    }

    /// Publish through the original owner barrier, then independently read the
    /// actual authenticated Current receipt. No token or head is reconstructed.
    /// Concurrent authorized work may invalidate Current; this is an actual
    /// observed cut, not a promise that Current remains exclusive afterwards.
    /// Neither publication nor readback clears an existing permanent fence.
    pub async fn acknowledge_current_receipt(
        &self,
    ) -> Result<CognitiveCheckpointReceipt, AgentdError> {
        self.host
            .writer()
            .acknowledge_current()
            .await
            .map_err(|error| AgentdError::Protocol(format!("original owner Current: {error}")))?;
        self.root
            .checkpoint
            .observed_current_receipt()
            .await
            .map_err(|error| AgentdError::Protocol(format!("original Current readback: {error}")))
    }

    /// Query the actual observer slot in this process's kernel image.
    pub fn read_usage(&self, request_id: u64) -> Result<AgentdHos2Usage, AgentdError> {
        self.native
            .read_usage(request_id)
            .map_err(AgentdError::Protocol)
    }

    /// Form original request bytes before the operation owner persists K/D.
    /// `sequence` must come from that original owner, never a local counter.
    /// Constructing a request does not dispatch it or obtain a FinalUse grant.
    pub fn install_request(
        &self,
        sequence: u64,
        expected_revision: u64,
        cap_ns: u64,
    ) -> Result<Hos2InstallBudgetV1, AgentdError> {
        self.native
            .install_request(sequence, expected_revision, cap_ns)
            .map_err(AgentdError::Invalid)
    }

    /// Retain one proposal on the explicitly policy-enabled original host.
    /// The caller obtains `sequence` from this host's original writer and uses
    /// the returned request in its normal prepare/grant-provider dispatch path.
    pub fn prepare_cpu_policy(
        &self,
        proposal: CpuBudgetProposal,
        sequence: u64,
    ) -> Result<CpuPolicySubmission, AgentdError> {
        self.policy_admission
            .as_ref()
            .ok_or_else(|| AgentdError::Invalid("CPU policy consumer is not attached".into()))?
            .prepare(proposal, sequence)
            .map_err(|error| AgentdError::Invalid(error.to_string()))
    }

    /// Retire only through the original writer's independently acknowledged
    /// durable prefix and its retained native history target. This delegates
    /// permit construction, live authority checks and Current barriers to the
    /// original owner. No caller-supplied retirement proof is accepted here.
    pub async fn retire_through(
        &self,
        through: &Hos2DeliveryId,
    ) -> Result<Hos2RetirementObservation, AgentdError> {
        self.host
            .writer()
            .retire_hos2_through(&self.target, through)
            .await
            .map_err(|error| AgentdError::Protocol(format!("original HOS2 retirement: {error}")))
    }
}

/// Attach the actual G2 device to the original protected production composition.
///
/// The trusted native boundary supplies an already typed HOS2 process file.
/// Its unsafe ABI acquisition is not inferred from discovery or QueryAbi.
/// Device discovery validates the actual PID/parent/image/bootstrap and QueryAbi
/// before opening any writer. The original Root composition retains its live
/// verifier, Current/material recovery and original Device/Notes frontier owners.
/// It publishes both host handles only after every check succeeds. No Notes
/// application channel is installed by this CPU-control-only entry seam.
pub async fn attach_g2_native_operation_host(
    config: &mut AgentdConfig,
    inputs: AgentdRootProductionInputs,
    descriptor: Hos2ProcessFile,
    image: AgentdG2NativeImage<'_>,
) -> Result<AgentdG2NativeOperationHost, AgentdError> {
    attach_native_host(config, inputs, descriptor, image, Admission::Native).await
}

/// Explicit CPU-policy composition on the same Root/writer/device chain.
/// Every install requires a retained original proposal and a fresh native
/// read at synchronous FinalUse entry. This enables no collector or model arm.
pub async fn attach_g2_native_cpu_policy_host(
    config: &mut AgentdConfig,
    inputs: AgentdRootProductionInputs,
    descriptor: Hos2ProcessFile,
    image: AgentdG2NativeImage<'_>,
) -> Result<AgentdG2NativeOperationHost, AgentdError> {
    attach_native_host(config, inputs, descriptor, image, Admission::CpuPolicy).await
}

enum Admission {
    Native,
    CpuPolicy,
}

async fn attach_native_host(
    config: &mut AgentdConfig,
    inputs: AgentdRootProductionInputs,
    descriptor: Hos2ProcessFile,
    image: AgentdG2NativeImage<'_>,
    admission: Admission,
) -> Result<AgentdG2NativeOperationHost, AgentdError> {
    config.require_unconfigured_production_hosts()?;
    let native = Arc::new(
        match image {
            AgentdG2NativeImage::InitialV3(page) => {
                AgentdHos2Device::from_g2_initial_bootstrap(descriptor, page)
            }
            AgentdG2NativeImage::SuccessorV4(page) => {
                AgentdHos2Device::from_g2_successor_bootstrap(descriptor, page)
            }
        }
        .map_err(AgentdError::Protocol)?,
    );
    let policy_admission = match admission {
        Admission::Native => None,
        Admission::CpuPolicy => Some(Arc::new(
            CpuPolicyConsumer::new(native.clone(), Hos2CpuPolicyClock::boottime())
                .map_err(AgentdError::Protocol)?,
        )),
    };
    let target = Arc::new(match &policy_admission {
        Some(consumer) => {
            ProductionHos2Target::with_cpu_policy(native.clone(), consumer.admission())
        }
        None => ProductionHos2Target::new(native.clone()),
    });
    let device = inputs.device.clone();
    let notes = inputs.notes.clone();
    let root = crate::attach_root_production_operation_host(
        config,
        inputs,
        target.clone(),
        /*notes_bootstrap*/ None,
        Duration::from_millis(100),
    )
    .await?;
    let host = config
        .production_writer_host()
        .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?;
    Ok(AgentdG2NativeOperationHost {
        root,
        host,
        native,
        target,
        device,
        notes,
        policy_admission,
    })
}
