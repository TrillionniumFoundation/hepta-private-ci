//! Exact microbatch grant acquisition from a separately operated issuer.
//! This client owns no signing key and never claims a nonce before dispatch.

use std::sync::Arc;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_contracts::FinalUseIssuerTrustKey;
use codex_hepta_neuron::NeuronMetricsGroupCommitWriterV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::*;
use crate::neuron_microbatch::NeuronMicrobatchErrorV1;
use crate::neuron_microbatch::NeuronMicrobatchWorkerV1;

/// Public verification key and authority-epoch window; never a signing seed.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronFinalUseIssuerKeyV1 {
    pub key_id: String,
    pub verifying_key: [u8; 32],
    pub not_before_authority_epoch: u64,
    pub not_after_authority_epoch: u64,
}

/// Explicit Linux microbatch issuer configuration. The process pin is required;
/// protected clock and external frontier are live host inputs, not JSON facts.
/// This does not configure an issuer service or install a daemon model port.
#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronFinalUseAuthorizerConfigV1 {
    pub schema_version: u32,
    pub issuer_socket: PathBuf,
    pub issuer_uid: u32,
    pub issuer_timeout_ms: u64,
    pub issuer_process_identity: IssuerProcessIdentityConfig,
    pub authority_state_dir: PathBuf,
    pub signer_id: String,
    pub issuer_keys: Vec<NeuronFinalUseIssuerKeyV1>,
    pub revocations: FinalUseRevocations,
}

/// Typed verifier-only client for `neuron.microbatch.worker.v1`. The endpoint
/// must independently authorize that operation; there is no turn/start fallback.
/// Returned proposals acquire effect authority only inside the original worker.
pub struct UnixNeuronFinalUseAuthorizerV1 {
    endpoint: UnixAuthorityEndpointV1,
    authority: FinalUseAuthority,
}

impl UnixNeuronFinalUseAuthorizerV1 {
    /// Read protected configuration and bind the original strong trust owner.
    /// The host must retain the actual clock/frontier custody across restarts.
    pub fn open(
        config_path: &Path,
        clock: Arc<dyn AuthorityClock>,
        frontier: Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>,
    ) -> Result<Self> {
        let config = serde_json::from_slice(&read_private_config(config_path)?)?;
        Self::from_config(config, clock, frontier)
    }

    pub fn from_config(
        config: NeuronFinalUseAuthorizerConfigV1,
        clock: Arc<dyn AuthorityClock>,
        frontier: Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>,
    ) -> Result<Self> {
        if config.schema_version != 1 || !config.authority_state_dir.is_absolute() {
            return Err("invalid neuron final-use authority configuration".into());
        }
        let endpoint = UnixAuthorityEndpointV1::new(
            config.issuer_socket,
            config.issuer_uid,
            config.issuer_timeout_ms,
            Some(config.issuer_process_identity),
        )?;
        let keys = config
            .issuer_keys
            .into_iter()
            .map(|key| FinalUseIssuerTrustKey {
                key_id: key.key_id,
                verifying_key: key.verifying_key,
                not_before_authority_epoch: key.not_before_authority_epoch,
                not_after_authority_epoch: key.not_after_authority_epoch,
            })
            .collect();
        let authority = FinalUseAuthority::open_state_dir_with_issuer_keys(
            &config.authority_state_dir,
            config.signer_id,
            keys,
            config.revocations,
            clock,
            frontier,
        )?;
        Ok(Self {
            endpoint,
            authority,
        })
    }

    /// Use the same authority instance for issuer-head synchronization and the
    /// worker's final claim/effect fence. This creates no grant or second ledger.
    pub fn new_worker(
        &self,
        worker_id: StableId,
        generation: Generation,
        scope_digest: Digest32,
        metrics: NeuronMetricsGroupCommitWriterV1,
    ) -> std::result::Result<NeuronMicrobatchWorkerV1, NeuronMicrobatchErrorV1> {
        NeuronMicrobatchWorkerV1::new_authorized(
            worker_id,
            generation,
            scope_digest,
            metrics,
            self.authority.clone(),
        )
    }

    /// Transport a proposal matching the complete original plan binding and
    /// synchronize its trusted endpoint's revocation head. No nonce is claimed.
    /// Signature, live time/epoch and replay remain the original worker's checks
    /// immediately before effect entry; this return value is not a use token.
    /// A failed exchange does not establish whether the external issuer issued
    /// a proposal. This client does not retry or switch operations implicitly.
    pub async fn request_grant(
        &self,
        plan: &NeuronMicrobatchPlanV1,
    ) -> Result<SignedFinalUseGrant> {
        let binding = plan.final_use_binding();
        let response = self
            .endpoint
            .request(AuthorityOperationV1::NeuronMicrobatch, &binding)
            .await?;
        if response.schema_version != AUTHORITY_PORT_SCHEMA_VERSION {
            return Err("unsupported neuron final-use authority response schema".into());
        }
        sync_revocations(&self.authority, response.revocations)?;
        match (response.grant, response.denial_reason) {
            (Some(grant), None) if grant.grant.binding == binding => Ok(grant),
            (Some(_), None) => Err("neuron authority grant does not bind the exact plan".into()),
            (None, Some(reason)) => {
                if reason.is_empty() || reason.len() > MAX_DENIAL_REASON_BYTES {
                    return Err("invalid neuron final-use authority denial reason".into());
                }
                Err(format!("final-use authority denied neuron microbatch: {reason}").into())
            }
            _ => Err("neuron authority response must contain exactly one outcome".into()),
        }
    }
}

#[cfg(all(test, target_os = "linux"))]
#[path = "neuron_authorizer_tests.rs"]
mod tests;
